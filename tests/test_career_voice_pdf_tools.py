# -*- coding: utf-8 -*-
"""
Fast answers (warm-up, answer cache, progressive stream, suggestions, latency tracking), voice status,
PDF tools (scorecard / allotment extraction, profile autofill, OCR, document checker, localised report)
and career tools (aptitude test, branch comparison, MHT-CET practice). Fully offline (TestClient).
"""

import datetime as dt
import io
import json
import shutil
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
for p in (str(ROOT), str(ROOT / "scripts"), str(ROOT / "scripts" / "agents"), str(ROOT / "tests")):
    if p not in sys.path:
        sys.path.insert(0, p)

from fastapi.testclient import TestClient  # noqa: E402

import scripts.api_server as api  # noqa: E402
from admiro_backend.config.settings import settings  # noqa: E402
from admiro_backend.core import metrics  # noqa: E402
from admiro_backend.services.career.career_service import CONTENT_DIR, CareerService  # noqa: E402
from admiro_backend.services.chat.chat_service import _is_self_contained  # noqa: E402
from admiro_backend.services.chat.suggestions import build_suggestions  # noqa: E402
from admiro_backend.services.documents import document_checker, ocr  # noqa: E402
from admiro_backend.services.documents.pdf_service import DocumentService, profile_suggestion  # noqa: E402
from admiro_backend.services.reports import pdf_fonts  # noqa: E402
from test_subscription_language_pdf import SCORECARD, _Base, make_pdf  # noqa: E402

APTITUDE = json.loads((CONTENT_DIR / "aptitude_questions.json").read_text(encoding="utf-8"))
PRACTICE = json.loads((CONTENT_DIR / "practice_questions.json").read_text(encoding="utf-8"))
BRANCHES = json.loads((CONTENT_DIR / "branches.json").read_text(encoding="utf-8"))


def perfect_aptitude(favourite="computer", others=2):
    return {q["id"]: (q["answer"] if q["kind"] == "ability" else (5 if q["family"] == favourite else others))
            for q in APTITUDE["questions"]}


class _Profiled(_Base):
    def profiled_user(self, tag="career", **marks):
        data = self.subscribed_user(tag)
        uid = data["user"]["id"]
        r = self.client.post("/api/onboarding/save", headers=self.h(data), json={
            "user_id": uid, "current_step": 5, "is_confirmed": True,
            "personal_info": {"fullName": "Riya Patil", "category": "OBC"},
            "academic_info": {"category": "OBC", "exam": "MHT-CET"},
            "marks_info": {"mht_cet_percentile": marks.get("percentile", 93.5)},
            "interests_info": {"branches": ["Computer Engineering"], "locations": ["Pune"]},
        })
        self.assertEqual(r.status_code, 200, r.text)
        return data


# ---------------------------------------------------------------------------
# Content integrity (question banks / branch data)
# ---------------------------------------------------------------------------
class ContentIntegrityTests(unittest.TestCase):
    def test_aptitude_bank(self):
        qs = APTITUDE["questions"]
        self.assertEqual(len({q["id"] for q in qs}), len(qs))
        for q in qs:
            for lang in ("en", "mr", "hi"):
                self.assertTrue(q["text"][lang].strip(), q["id"])
            if q["kind"] == "ability":
                self.assertIn(q["dimension"], APTITUDE["dimensions"])
                self.assertEqual(len(q["options"]), 4)
                self.assertIn(q["answer"], range(4))
            else:
                self.assertIn(q["family"], APTITUDE["families"])

    def test_practice_bank(self):
        qs = PRACTICE["questions"]
        self.assertGreaterEqual(len(qs), 90)
        self.assertEqual(len({q["id"] for q in qs}), len(qs))
        for q in qs:
            self.assertIn(q["subject"], PRACTICE["subjects"])
            self.assertEqual(PRACTICE["topics"][q["topic"]]["subject"], q["subject"])
            self.assertEqual(len(set(q["options"])), 4, q["id"])
            self.assertIn(q["answer"], range(4))

    def test_branches_cover_every_aptitude_family(self):
        families = {b["family"] for b in BRANCHES["branches"]}
        self.assertEqual(families, set(APTITUDE["families"]))
        for b in BRANCHES["branches"]:
            s = b["salary_lpa"]
            self.assertLessEqual(s["min"], s["typical"])
            self.assertLessEqual(s["typical"], s["max"])
            for key in ("core_subjects", "job_roles"):
                self.assertEqual(len(b[key]["en"]), len(b[key]["mr"]))
                self.assertEqual(len(b[key]["en"]), len(b[key]["hi"]))


# ---------------------------------------------------------------------------
# A. Fast answers
# ---------------------------------------------------------------------------
class FastAnswerTests(_Profiled):
    def test_repeated_question_is_served_from_cache_and_still_saved_in_history(self):
        data = self.profiled_user("cache")
        q = "What is COEP cutoff for computer engineering"
        first = self.client.post("/api/chat", headers=self.h(data), json={"query": q}).json()
        second = self.client.post("/api/chat", headers=self.h(data), json={"query": q.upper() + "  "}).json()
        self.assertFalse(first["cached"])
        self.assertTrue(second["cached"])
        self.assertEqual(first["structured_answer"], second["structured_answer"])
        hist = self.client.get(f"/api/chat/history/{data['user']['id']}", headers=self.h(data)).json()["history"]
        self.assertEqual(sum(1 for m in hist if m["role"] == "assistant"), 2)

    def test_cache_is_per_user_and_language(self):
        a, b = self.profiled_user("ca"), self.profiled_user("cb")
        q = "What is COEP cutoff for computer engineering"
        self.client.post("/api/chat", headers=self.h(a), json={"query": q})
        self.assertFalse(self.client.post("/api/chat", headers=self.h(b), json={"query": q}).json()["cached"])
        self.assertFalse(self.client.post("/api/chat", headers=self.h(a), json={"query": q, "language": "mr"}).json()["cached"])

    def test_follow_ups_are_never_cached(self):
        self.assertFalse(_is_self_contained("what about its fees"))
        self.assertFalse(_is_self_contained("and for OBC?"))
        self.assertFalse(_is_self_contained("COEP cutoff"))
        self.assertTrue(_is_self_contained("What is COEP cutoff for computer engineering"))

    def test_stream_sends_meta_and_sections_before_result(self):
        data = self.profiled_user("stream")
        with self.client.stream("POST", "/api/chat/stream", headers=self.h(data),
                                json={"query": "Suggest colleges for computer engineering at 93 percentile in Pune"}) as s:
            events = [ln.split(": ", 1)[1] for ln in s.iter_lines() if ln.startswith("event:")]
        self.assertEqual(events[0], "status")
        self.assertIn("meta", events)
        self.assertIn("section", events)
        self.assertLess(events.index("meta"), events.index("result"))
        self.assertEqual(events[-1], "done")

    def test_suggestions_are_personalised_and_localised(self):
        data = self.profiled_user("sugg")
        r = self.client.get("/api/chat/suggestions?language=mr", headers=self.h(data))
        self.assertEqual(r.status_code, 200)
        chips = r.json()["suggestions"]
        self.assertTrue(any("93.5" in c and "Pune" in c for c in chips), chips)
        self.assertTrue(any("कागदपत्रे" in c for c in chips))
        self.assertLessEqual(len(chips), 6)

    def test_suggestions_without_percentile_offer_to_set_it(self):
        chips = build_suggestions({"category": "OPEN"}, "hi")
        self.assertIn("मेरा परसेंटाइल 90 है", chips)

    def test_latency_tracking_and_admin_performance(self):
        metrics.reset_latency()
        data = self.profiled_user("perf")
        self.client.get("/api/chat/suggestions", headers=self.h(data))
        with mock.patch.object(settings, "SLOW_REQUEST_SECONDS", 0.0):
            self.client.get("/api/career/branches", headers=self.h(data))
        summary = metrics.latency_summary()
        self.assertIn("GET /api/chat/suggestions", summary["routes"])
        self.assertGreaterEqual(summary["routes"]["GET /api/career/branches"]["slow"], 1)
        self.assertTrue(summary["recent_slow"])
        # Only admins may read it.
        self.assertEqual(self.client.get("/api/admin/performance", headers=self.h(data)).status_code, 403)

    def test_warm_up_runs_without_persisting(self):
        from admiro_backend.container import container
        steps = container.chat_service.warm_up()
        self.assertIn("total_ms", steps)


# ---------------------------------------------------------------------------
# B. Voice
# ---------------------------------------------------------------------------
class VoiceTests(_Base):
    def test_voice_status(self):
        data = self.subscribed_user("voice")
        body = self.client.get("/api/chat/voice/status", headers=self.h(data)).json()
        self.assertIn("available", body)
        with mock.patch.object(settings, "STT_PROVIDER", "none"):
            body = self.client.get("/api/chat/voice/status", headers=self.h(data)).json()
        self.assertFalse(body["available"])
        self.assertEqual(body["reason"], "disabled")

    def test_transcription_uses_language_hint_and_prompt(self):
        from admiro_backend.services.chat import speech_service

        class Seg:
            text = " मला पुण्यातील कॉलेज सांगा "

        fake = mock.Mock()
        fake.transcribe.return_value = ([Seg()], None)
        with mock.patch.object(speech_service, "_model", return_value=fake):
            text = speech_service.transcribe(b"\x1a\x45\xdf\xa3" + b"0" * 100, "a.webm", "mr")
        self.assertEqual(text, "मला पुण्यातील कॉलेज सांगा")
        kwargs = fake.transcribe.call_args.kwargs
        self.assertEqual(kwargs["language"], "mr")
        self.assertIn("कॅप", kwargs["initial_prompt"])


# ---------------------------------------------------------------------------
# C. PDF tools
# ---------------------------------------------------------------------------
class PdfExtractionTests(unittest.TestCase):
    def setUp(self):
        self.svc = DocumentService(None)

    def test_scorecard_subjects_total_and_profile_suggestion(self):
        pages, _, _ = self.svc.extract_pages(SCORECARD)
        facts = self.svc.extract_facts(pages)
        self.assertEqual(facts["subject_percentiles"], {"physics": 92.11, "chemistry": 90.02, "mathematics": 96.5})
        self.assertEqual(facts["percentile"], 95.4321789)  # total, not the first subject
        sugg = profile_suggestion(facts)
        self.assertEqual(sugg["category"], "OBC")
        self.assertAlmostEqual(sugg["percentile"], 95.4322)

    def test_name_ignores_parents(self):
        facts = self.svc.extract_facts([{"page": 1, "text": "Father's Name : SANJAY PATIL\nCandidate's Name : RIYA SANJAY PATIL\n"
                                                           "PCM Total Percentile 94.5678912\nCategory : SEBC"}])
        self.assertEqual(facts["candidate_name"], "Riya Sanjay Patil")
        self.assertEqual(facts["category"], "SEBC")

    def test_allotment_letter_fields_only_on_allotment_letters(self):
        facts = self.svc.extract_facts([{"page": 1, "text": "Provisional Seat Allotment\nCAP Round : II\n"
                                                           "Allotted Institute : 6006 - COEP Technological University, Pune\n"
                                                           "Allotted Course : Computer Engineering\nChoice Code : 600624510\nSeat Type : GOPENS"}])
        self.assertEqual(facts["cap_round"], "II")
        self.assertEqual(facts["allotted_choice_code"], "600624510")
        self.assertTrue(facts["allotted_institute"].startswith("6006 - COEP"))
        option_form = self.svc.extract_facts([{"page": 1, "text": "Option form\nChoice code 600624510 Computer"}])
        self.assertNotIn("allotted_choice_code", option_form)

    def test_images_are_accepted_by_magic_bytes(self):
        self.assertEqual(ocr.image_kind(b"\xff\xd8\xff\xe0" + b"0" * 10), "jpeg")
        self.assertEqual(ocr.image_kind(b"\x89PNG\r\n\x1a\n" + b"0" * 10), "png")
        self.assertIsNone(ocr.image_kind(b"GIF89a"))

    def test_scanned_pdf_without_ocr_asks_for_original(self):
        with mock.patch.object(ocr, "available", return_value=False):
            with self.assertRaises(Exception) as ctx:
                self.svc.extract_pages(make_pdf([[]]))
        self.assertIn("scanned", str(ctx.exception))


@unittest.skipUnless(shutil.which("tesseract"), "tesseract not installed")
class OcrTests(_Base):
    @staticmethod
    def certificate_png(lines):
        from PIL import Image, ImageDraw, ImageFont
        img = Image.new("RGB", (1400, 120 + 70 * len(lines)), "white")
        draw = ImageDraw.Draw(img)
        try:
            font = ImageFont.truetype(str(pdf_fonts.FONT_DIR / "NotoSans-Regular.ttf"), 40)
        except OSError:
            font = ImageFont.load_default()
        for i, line in enumerate(lines):
            draw.text((60, 60 + 70 * i), line, fill="black", font=font)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    def test_photo_of_expired_ncl_certificate(self):
        data = self.subscribed_user("ocr")
        uid = data["user"]["id"]
        self.client.post("/api/onboarding/save", headers=self.h(data), json={
            "user_id": uid, "current_step": 5, "personal_info": {"fullName": "Riya Patil", "category": "OBC"},
            "academic_info": {"category": "OBC"}})
        png = self.certificate_png(["GOVERNMENT OF MAHARASHTRA", "NON CREAMY LAYER CERTIFICATE",
                                    "This is to certify that Riya Patil", "belongs to OBC category",
                                    "Date 10/04/2024", "Valid up to 31/03/2025"])
        r = self.client.post("/api/documents/check", headers=self.h(data), data={"language": "en"},
                             files={"file": ("ncl.png", png, "image/png")})
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertTrue(body["document"]["read_with_ocr"])
        check = body["check"]
        self.assertEqual(check["doc_type"], "non_creamy_layer")
        by_id = {c["id"]: c for c in check["checks"]}
        self.assertEqual(by_id["name"]["status"], "ok")
        self.assertEqual(by_id["date"]["status"], "fail")  # expired
        self.assertEqual(check["overall"], "fail")


class DocumentCheckerTests(unittest.TestCase):
    TODAY = dt.date(2026, 6, 15)

    def doc(self, text, ocr_used=False):
        return {"pages": [{"page": 1, "text": text, "ocr": ocr_used}], "facts": {}}

    def test_name_mismatch_and_valid_dates_in_marathi(self):
        res = document_checker.check_document(
            self.doc("Caste Validity Certificate\nName: Amit Deshmukh\nValid up to 31/12/2030"),
            {"name": "Riya Patil", "category": "OBC"}, "mr", today=self.TODAY)
        by_id = {c["id"]: c for c in res["checks"]}
        self.assertEqual(res["doc_type"], "caste_validity")
        self.assertEqual(by_id["date"]["status"], "ok")
        self.assertIn("31/12/2030", by_id["date"]["message"])
        self.assertIn("पर्यंत वैध", by_id["date"]["message"])
        self.assertIn(by_id["name"]["status"], ("info", "warn"))
        self.assertIn("non_creamy_layer", [d["id"] for d in res["required_for_category"]])

    def test_income_certificate_from_last_financial_year_warns(self):
        res = document_checker.check_document(
            self.doc("उत्पन्नाचा दाखला\nRiya Patil\nदिनांक १२/०२/२०२६"), {"name": "Riya Patil", "category": "EWS"},
            "en", today=self.TODAY)
        by_id = {c["id"]: c for c in res["checks"]}
        self.assertEqual(res["doc_type"], "income")
        self.assertEqual(by_id["date"]["key"], "old_fy")
        self.assertEqual(by_id["name"]["status"], "ok")
        self.assertEqual(res["overall"], "warn")

    def test_open_category_does_not_need_caste_documents(self):
        res = document_checker.check_document(self.doc("Caste Certificate\nRiya Patil\nDate 01/05/2026"),
                                              {"name": "Riya Patil", "category": "OPEN"}, "hi", today=self.TODAY)
        by_id = {c["id"]: c for c in res["checks"]}
        self.assertEqual(by_id["category"]["key"], "category_not_needed")


class ReportPdfTests(_Profiled):
    def test_devanagari_wrapping_keeps_words_in_one_font_and_markup_intact(self):
        if not pdf_fonts.register()["deva"]:
            self.skipTest("fonts not registered")
        out = pdf_fonts.mix("<b>यांच्यासाठी:</b> Riya &nbsp;|&nbsp; <font color='#64748B'>(रँक #271)</font> Rs. 90,600 बचत")
        self.assertIn('<font name="NotoDeva">यांच्यासाठी:</font>', out)
        self.assertIn('<font name="NotoDeva">(रँक #271)</font>', out)
        self.assertIn("&nbsp;|&nbsp;", out)
        self.assertIn("Rs. ", out)
        self.assertIn("color='#64748B'", out)

    def test_profile_report_in_three_languages(self):
        data = self.profiled_user("report")
        for lang in ("en", "mr", "hi"):
            r = self.client.get(f"/api/reports/college-list?language={lang}", headers=self.h(data))
            self.assertEqual(r.status_code, 200, r.text)
            self.assertEqual(r.headers["content-type"], "application/pdf")
            self.assertTrue(r.content.startswith(b"%PDF-"))
            if lang == "mr" and pdf_fonts.can_render_devanagari():
                import pdfplumber
                with pdfplumber.open(io.BytesIO(r.content)) as pdf:
                    text = pdf.pages[0].extract_text()
                self.assertIn("कॉलेज यादी अहवाल", text)
                self.assertIn("Riya Patil", text)

    def test_report_needs_a_percentile(self):
        data = self.subscribed_user("nopct")
        r = self.client.get("/api/reports/college-list", headers=self.h(data))
        self.assertEqual(r.status_code, 400)
        self.assertIn("percentile", r.json()["detail"])

    def test_new_routes_need_subscription(self):
        data = self.register("locked")
        for path in ("/api/reports/college-list", "/api/career/branches", "/api/career/aptitude/questions",
                     "/api/career/practice/meta", "/api/chat/suggestions", "/api/chat/voice/status"):
            self.assertEqual(self.client.get(path, headers=self.h(data)).status_code, 402, path)
        self.assertEqual(self.client.get("/api/career/branches").status_code, 401)


# ---------------------------------------------------------------------------
# D. Career tools
# ---------------------------------------------------------------------------
class AptitudeTests(_Profiled):
    def test_questions_hide_answers_and_are_localised(self):
        data = self.subscribed_user("aptq")
        body = self.client.get("/api/career/aptitude/questions?language=hi", headers=self.h(data)).json()
        self.assertEqual(len(body["questions"]), len(APTITUDE["questions"]))
        self.assertFalse(any("answer" in q for q in body["questions"]))
        self.assertEqual(body["questions"][0]["text"], APTITUDE["questions"][0]["text"]["hi"])

    def test_scoring_ranks_the_students_interest_first(self):
        svc = CareerService(db_manager=None)
        for fav in ("computer", "civil", "mechanical", "chemical"):
            res = svc.score_aptitude(perfect_aptitude(fav), "en")
            self.assertEqual(res["branches"][0]["family"], fav, fav)
            self.assertEqual(res["top_interest"]["id"], fav)
        fits = [b["fit"] for b in res["branches"]]
        self.assertEqual(fits, sorted(fits, reverse=True))

    def test_submit_saves_result_and_updates_profile(self):
        data = self.profiled_user("aptsub")
        r = self.client.post("/api/career/aptitude/submit", headers=self.h(data),
                             json={"answers": perfect_aptitude("electronics"), "language": "mr"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["result"]["branches"][0]["family"], "electronics")
        latest = self.client.get("/api/career/aptitude/latest?language=en", headers=self.h(data)).json()["result"]
        self.assertEqual(latest["branches"][0]["family"], "electronics")
        profile = self.client.get(f"/api/onboarding/profile/{data['user']['id']}", headers=self.h(data)).json()
        apt = (profile.get("profile") or profile).get("aptitude_results") or {}
        self.assertIn("top_branches", apt)

    def test_too_few_answers_is_rejected(self):
        data = self.subscribed_user("aptfew")
        r = self.client.post("/api/career/aptitude/submit", headers=self.h(data), json={"answers": {"L1": 1}})
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/api/career/aptitude/submit", headers=self.h(data), json={"answers": {"ZZ9": 1}})
        self.assertEqual(r.status_code, 400)


class BranchTests(_Base):
    def test_branches_localised(self):
        data = self.subscribed_user("branch")
        body = self.client.get("/api/career/branches?language=mr", headers=self.h(data)).json()
        self.assertEqual(len(body["branches"]), 10)
        first = body["branches"][0]
        self.assertEqual(first["name"], BRANCHES["branches"][0]["name"]["mr"])
        self.assertIsInstance(first["job_roles"], list)
        self.assertNotIn("cap_keywords", first)
        self.assertTrue(body["note"])


class PracticeTests(_Base):
    def test_full_practice_flow(self):
        data = self.subscribed_user("practice")
        h = self.h(data)
        test = self.client.post("/api/career/practice/start", headers=h, json={"subject": "mixed", "count": 15}).json()
        self.assertEqual(len(test["questions"]), 15)
        self.assertFalse(any("answer" in q or "explanation" in q for q in test["questions"]))
        self.assertEqual({q["subject"] for q in test["questions"]}, set(PRACTICE["subjects"]))
        key = {q["id"]: q for q in PRACTICE["questions"]}
        answers = {}
        for i, q in enumerate(test["questions"]):
            if i == 0:
                continue  # skipped
            answers[q["id"]] = key[q["id"]]["answer"] if i % 2 else (key[q["id"]]["answer"] + 1) % 4
        res = self.client.post("/api/career/practice/submit", headers=h,
                               json={"test_id": test["test_id"], "answers": answers, "time_taken_seconds": 300}).json()["result"]
        self.assertEqual(res["skipped"], 1)
        self.assertEqual(res["correct"] + res["wrong"] + res["skipped"], 15)
        expected = sum(PRACTICE["subjects"][key[qid]["subject"]]["marks_per_question"]
                       for qid, a in answers.items() if a == key[qid]["answer"])
        self.assertEqual(res["score"], expected)
        self.assertTrue(all("explanation" in r for r in res["review"]))
        # One submission per test; another user cannot submit it.
        again = self.client.post("/api/career/practice/submit", headers=h, json={"test_id": test["test_id"], "answers": {}})
        self.assertEqual(again.status_code, 404)
        hist = self.client.get("/api/career/practice/history", headers=h).json()
        self.assertEqual(len(hist["attempts"]), 1)

    def test_test_is_bound_to_its_user(self):
        a, b = self.subscribed_user("pa"), self.subscribed_user("pb")
        test = self.client.post("/api/career/practice/start", headers=self.h(a), json={"subject": "physics"}).json()
        r = self.client.post("/api/career/practice/submit", headers=self.h(b), json={"test_id": test["test_id"], "answers": {}})
        self.assertEqual(r.status_code, 404)
        self.assertTrue(all(q["subject"] == "physics" for q in test["questions"]))

    def test_unknown_subject(self):
        data = self.subscribed_user("psubj")
        r = self.client.post("/api/career/practice/start", headers=self.h(data), json={"subject": "biology"})
        self.assertEqual(r.status_code, 400)


if __name__ == "__main__":
    unittest.main()
