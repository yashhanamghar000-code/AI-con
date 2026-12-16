# -*- coding: utf-8 -*-
"""
Marathi / Hindi answers are localised line by line, not just title/summary.

Real pipeline (orchestrator + cutoff data), called through ``/api/chat`` with a subscribed user:
for mr and hi, no section heading or item may contain an English word of 4+ letters except proper
nouns (college/branch names from the answer's own data), codes and an allow-list of acronyms and
source names. English answers for the same questions keep their English wording.
"""

import re
import string
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
for p in (str(ROOT), str(ROOT / "scripts"), str(ROOT / "scripts" / "agents")):
    if p not in sys.path:
        sys.path.insert(0, p)

from fastapi.testclient import TestClient  # noqa: E402

import scripts.api_server as api  # noqa: E402
from admiro_backend.config.settings import settings  # noqa: E402
from admiro_backend.services.chat import i18n  # noqa: E402
from admiro_backend.services.chat.i18n_answers import LINES  # noqa: E402

# Acronyms, programme names and citation source words that may stay in Latin script.
ALLOWED = {
    "CAP", "MHT-CET", "PDF", "NIRF", "NAAC", "TFWS", "EWS", "OBC", "OPEN", "DTE", "FRA", "ROI", "CTC", "LPA",
    "JEE", "Main", "SDO", "Admiro", "MahaDBT",
}
# Branch names as stored in the cutoff data (they are never translated, like college names).
BRANCH_WORDS = {
    "Computer", "Science", "Engineering", "Information", "Technology", "Civil", "Mechanical", "Electrical",
    "Electronics", "Telecommunication", "Data", "Artificial", "Intelligence", "Machine", "Learning", "Design",
    "Business", "Systems", "Cyber", "Security", "Instrumentation", "Chemical", "Automation", "Robotics",
}
_KEEP = re.compile(r"`[^`]*`?|\[[^\]]*\]?|https?://\S+|\S*[\d_:/\\]\S*|\S+\.(?:pdf|py|json)\b")
_WORD = re.compile(r"[A-Za-z][A-Za-z'’]{3,}")
_DEVANAGARI = re.compile(r"[ऀ-ॿ]")


def english_words(line: str, allowed: set) -> list:
    """English words of 4+ letters that are not proper nouns / codes / allowed acronyms."""
    text = _KEEP.sub(" ", line or "")
    return [w for w in _WORD.findall(text)
            if not w.isupper() and w.strip(string.punctuation + "’") not in allowed and w not in allowed]


def data_words(out: dict) -> set:
    """College / branch / place names that the answer is entitled to keep (taken from its own data)."""
    words = set()
    texts = [out.get("matched_college") or ""] + [str(c) for c in out.get("candidates") or []]
    for c in out.get("shortlist") or []:
        texts += [c.get("institute_name") or "", c.get("branch") or "", c.get("city") or ""]
        texts += list(c.get("matching_branches") or [])
    for t in texts:
        for w in re.findall(r"[A-Za-z][A-Za-z'’]*", t):
            words.add(w)
            words.add(w.strip("’'"))
    return words


class _ChatBase(unittest.TestCase):
    user = None

    @classmethod
    def setUpClass(cls):
        cls._patches = [mock.patch.object(settings, "RATE_LIMIT_ENABLED", False),
                        mock.patch.object(settings, "CHAT_CACHE_TTL_SECONDS", 0)]
        for p in cls._patches:
            p.start()
        cls.client = TestClient(api.app)

    @classmethod
    def tearDownClass(cls):
        for p in cls._patches:
            p.stop()

    def new_user(self, tag):
        r = self.client.post("/api/auth/register", json={"name": "Asha", "email": f"{tag}_{time.time_ns()}@example.com",
                                                         "password": "Passw0rd123"})
        self.assertEqual(r.status_code, 200, r.text)
        data = r.json()
        h = {"Authorization": f"Bearer {data['token']}"}
        co = self.client.post("/api/subscription/checkout", json={"plan_id": "cap_season"}, headers=h)
        self.assertEqual(co.status_code, 200, co.text)
        act = self.client.post("/api/subscription/activate", json={"order_id": co.json()["checkout"]["order_id"]},
                               headers=h)
        self.assertEqual(act.status_code, 200, act.text)
        return h

    def ask(self, h, query, language):
        r = self.client.post("/api/chat", json={"query": query, "language": language}, headers=h)
        self.assertEqual(r.status_code, 200, r.text)
        out = r.json()
        self.assertEqual(out["structured_answer"]["format_version"], "2.0")
        return out

    def assert_localised(self, out, lang, query):
        sa = out["structured_answer"]
        self.assertEqual(sa["language"], lang)
        self.assertTrue(sa["sections"], f"no sections for {query!r}")
        allowed = ALLOWED | BRANCH_WORDS | data_words(out)
        problems = []
        for sec in sa["sections"]:
            for line in [sec["heading"], *sec["items"]]:
                bad = english_words(line, allowed)
                if bad:
                    problems.append(f"{bad} in {line[:140]!r}")
            self.assertTrue(_DEVANAGARI.search(sec["heading"]) or not english_words(sec["heading"], allowed),
                            sec["heading"])
        self.assertFalse(problems, f"[{lang}] {query!r}: English left in the answer:\n" + "\n".join(problems[:10]))
        self.assertNotIn("translation_note", sa, "everything was translated, so no translation note is shown")


QUERIES = {
    "shortlist": {
        "en": "Pune computer engineering colleges for 93 percentile",
        "mr": "Pune madhe computer engineering sathi 93 percentile la colleges",
        "hi": "पुणे में कंप्यूटर इंजीनियरिंग के लिए 93 पर्सेंटाइल पर कॉलेज बताइए",
    },
    "cutoff": {
        "en": "What is COEP cutoff for Computer Engineering",
        "mr": "COEP चा कॉम्प्युटर कटऑफ किती आहे?",
        "hi": "COEP का कंप्यूटर कटऑफ कितना है?",
    },
    "fees": {
        "en": "What is PICT fees",
        "mr": "PICT ची फी किती आहे?",
        "hi": "PICT की फीस कितनी है?",
    },
    "cap_process": {
        "en": "Explain the CAP round process",
        "mr": "CAP फेरी प्रक्रिया समजावून सांगा",
        "hi": "CAP राउंड प्रक्रिया समझाइए",
    },
    "documents": {
        "en": "Which documents do I need for CAP?",
        "mr": "CAP साठी कोणती कागदपत्रे लागतात?",
        "hi": "CAP के लिए कौन-से दस्तावेज़ चाहिए?",
    },
    "trend": {
        "en": "COEP computer engineering cutoff trend",
        "mr": "COEP computer engineering cutoff trend",
        "hi": "COEP computer engineering cutoff trend",
    },
}


class TestLocalisedAnswersThroughApi(_ChatBase):
    def _run(self, lang):
        h = self.new_user(f"tr_{lang}")
        outs = {}
        for kind, qs in QUERIES.items():
            out = self.ask(h, qs[lang], lang)
            outs[kind] = out
            with self.subTest(lang=lang, kind=kind):
                self.assert_localised(out, lang, qs[lang])
        return outs

    def test_marathi_answers_fully_localised(self):
        outs = self._run("mr")
        sl = outs["shortlist"]
        self.assertEqual(sl["intent"], "multi_college_discovery")
        items = [i for s in sl["structured_answer"]["sections"] for i in s["items"]]
        self.assertTrue(any(i.startswith("पसंती #1: ") for i in items), items[:5])
        self.assertTrue(any("नवीनतम कटऑफ:" in i for i in items))
        self.assertTrue(any("वार्षिक शुल्क: ₹" in i and "/वर्ष" in i for i in items))
        self.assertTrue(any("अंदाजित 2026-27 कटऑफ:" in i for i in items))
        # proper nouns and codes are untouched
        first = sl["shortlist"][0]
        self.assertTrue(any(first["institute_name"] in i and f"`{first['institute_code']}`" in i for i in items))
        cut_items = outs["cutoff"]["structured_answer"]["sections"][0]["items"]
        self.assertTrue(any("अंतिम रँक" in i and "पर्सेंटाइल" in i and "फेरी" in i for i in cut_items), cut_items[:2])
        docs = outs["documents"]["structured_answer"]
        self.assertEqual(docs["sections"][0]["heading"], "सामान्यतः लागणारी कागदपत्रे")
        self.assertTrue(outs["cap_process"]["structured_answer"]["sections"][0]["heading"].startswith("केंद्रीभूत प्रवेश"))

    def test_hindi_answers_fully_localised(self):
        outs = self._run("hi")
        items = [i for s in outs["shortlist"]["structured_answer"]["sections"] for i in s["items"]]
        self.assertTrue(any(i.startswith("पसंद #1: ") for i in items), items[:5])
        self.assertTrue(any("नवीनतम कटऑफ़:" in i for i in items))
        self.assertTrue(any("वार्षिक फ़ीस: ₹" in i for i in items))
        self.assertTrue(any("अनुमानित 2026-27 कटऑफ़:" in i for i in items))
        fee_items = [i for s in outs["fees"]["structured_answer"]["sections"] for i in s["items"]]
        self.assertTrue(any("FRA फ़ीस: ₹" in i for i in fee_items), fee_items)
        self.assertEqual(outs["documents"]["structured_answer"]["sections"][0]["heading"], "आम तौर पर ज़रूरी दस्तावेज़")

    def test_localised_follow_up_chips_route_like_english(self):
        for lang in ("mr", "hi"):
            h = self.new_user(f"chip_{lang}")
            first = self.ask(h, QUERIES["shortlist"][lang], lang)
            chips = first["structured_answer"]["follow_ups"]
            trend = self.ask(h, chips[0], lang)  # "Show 6-year cutoff trends"
            self.assertEqual(trend["intent"], "cutoff_analysis", chips[0])
            self.assert_localised(trend, lang, chips[0])
            roi = self.ask(h, chips[1], lang)  # "Rank these by ROI"
            self.assertEqual(roi["intent"], "reputation_roi_ranking", chips[1])
            self.assert_localised(roi, lang, chips[1])

    def test_english_answers_keep_english_wording(self):
        h = self.new_user("tr_en")
        sl = self.ask(h, QUERIES["shortlist"]["en"], "en")
        sa = sl["structured_answer"]
        self.assertNotIn("translation_note", sa)
        headings = [s["heading"] for s in sa["sections"]]
        self.assertTrue(headings[0].startswith("🎯 Verified College Shortlist for 93"), headings)
        self.assertIn("1. 🚀 Reach Choices (Aspirational Top Preferences)", headings)
        items = [i for s in sa["sections"] for i in s["items"]]
        self.assertTrue(any(i.startswith("Preference #1: ") and "(Code: `" in i for i in items))
        self.assertTrue(any(i.startswith("Branch & Cutoff: ") and "Latest Cutoff:" in i for i in items))
        self.assertTrue(any(i.startswith("Finances & Quality: Annual Fee: ₹") and "/yr" in i for i in items))
        self.assertIn("Show 6-year cutoff trends", sa["follow_ups"])

        me = self.client.get("/api/auth/me", headers=h).json()
        uid = (me.get("user") or me)["id"]
        saved = self.client.post("/api/onboarding/save", headers=h, json={
            "user_id": uid, "current_step": 5, "is_confirmed": True,
            "personal_info": {"fullName": "Asha", "category": "OPEN"},
            "academic_info": {"category": "OPEN", "exam": "MHT-CET"},
            "marks_info": {"mht_cet_percentile": 93},
            "interests_info": {"branches": ["Computer Engineering"], "locations": ["Pune"]}})
        self.assertEqual(saved.status_code, 200, saved.text)
        cut = self.ask(h, QUERIES["cutoff"]["en"], "en")["structured_answer"]
        heads = [s["heading"] for s in cut["sections"]]
        self.assertEqual(heads[-1], "Your Applied Profile")
        # rows are grouped: "branch — category (meaning)" is the heading, each line is year · round · numbers
        self.assertRegex(heads[0], r"^.+ — GOPENS \(.+\)$")  # the student's own category comes first
        self.assertRegex(cut["sections"][0]["items"][0], r"^\d{4}-\d{2} Round \d+: [\d.]+ percentile, rank #[\d,]+$")
        self.assertRegex(cut["summary"], r"^Latest GOPENS cutoff: [\d.]+ percentile \(\d{4}-\d{2}, Round \d+\)\. Your ")
        for sec in cut["sections"]:
            for item in sec["items"]:
                self.assertNotIn("**", item)
                self.assertNotRegex(item, r"\[\d{4}-\d{2}:")  # no raw evidence ids
        docs = self.ask(h, QUERIES["documents"]["en"], "en")["structured_answer"]
        self.assertEqual(docs["sections"][0]["heading"], "Documents commonly required")
        self.assertEqual(docs["sections"][0]["items"][0], "1. MHT-CET / JEE Main scorecard and admit card")
        cap = self.ask(h, QUERIES["cap_process"]["en"], "en")["structured_answer"]
        self.assertEqual(cap["sections"][0]["heading"], "Centralised Admission Process (CAP) — overview")
        self.assertTrue(cap["sections"][0]["items"][-1].startswith(
            "Dates, fees and seat matrices change every year; I don't state them here."))
        for out in (sa, cut, docs, cap):
            for sec in out["sections"]:
                for line in [sec["heading"], *sec["items"]]:
                    self.assertIsNone(_DEVANAGARI.search(line), line)


class TestOrchestratorLocalisedLines(unittest.TestCase):
    """Answer kinds that need specific data: placements, admission chance, clarification."""

    @classmethod
    def setUpClass(cls):
        from cutoff_agent import CutoffAgent
        from orchestrator import Orchestrator
        cls.orch = Orchestrator(cutoff_agent=CutoffAgent(str(ROOT / "cutoffs" / "phase3_final_staging")),
                                college_info_agent=None)

    def ask(self, q, lang, sid):
        return self.orch.answer(q, session_id=f"{sid}-{lang}", student_context={"response_language": lang})

    def test_placement_and_chance_lines(self):
        # college name, recruiter names and the placement source name are proper nouns
        allowed = ALLOWED | BRANCH_WORDS | {"Pune", "Institute", "Dhankavdi", "PhonePe", "Amazon", "Rakuten",
                                             "Arcesium", "Deutsche", "Bank", "Mastercard", "Official", "Audited",
                                             "Placement", "Statistics"}
        for lang, placed, reach in (("mr", "विद्यार्थ्यांचे प्लेसमेंट", "**रीच**"), ("hi", "छात्रों का प्लेसमेंट", "**रीच**")):
            plc = self.ask("What are the placements at PICT?", lang, "plc")["message"]
            self.assertIn(placed, plc)
            self.assertIn("PICT T&P Official Audited Placement Statistics", plc, "source names stay as-is")
            self.assertFalse(english_words(plc, allowed), plc)
            chance = self.ask("Can I get computer engineering at PICT with 94 percentile GOPENS", lang, "ch")["message"]
            self.assertIn(reach, chance)
            self.assertIn("Admiro", chance)
            self.assertFalse(english_words(chance, allowed), chance)
            ask_pct = self.ask("Can I get computer engineering at PICT", lang, "ask")
            self.assertEqual(ask_pct["status"], "needs_clarification")
            self.assertFalse(english_words(ask_pct["message"], allowed), ask_pct["message"])
        en = self.ask("What are the placements at PICT?", "en", "plc")["message"]
        self.assertIn("students placed. (Placement year:", en)

    def test_language_does_not_leak_between_requests(self):
        self.ask("Can I get computer engineering at PICT", "mr", "leak")
        en = self.orch.answer("Can I get computer engineering at PICT", session_id="leak-en2")
        self.assertTrue(en["message"].startswith("What percentile should I use"), en["message"])


class TestTemplateTables(unittest.TestCase):
    def test_every_line_has_mr_and_hi_with_same_fields(self):
        fields = string.Formatter()
        for key, row in LINES.items():
            self.assertTrue({"en", "mr", "hi"} <= set(row), key)
            want = {f for _, f, _, _ in fields.parse(row["en"]) if f}
            for lang in ("mr", "hi"):
                got = {f for _, f, _, _ in fields.parse(row[lang]) if f}
                self.assertEqual(want, got, f"{key}/{lang}")
                literal = re.sub(r"\{[^}]*\}", " ", row[lang])
                self.assertFalse(english_words(literal, ALLOWED | BRANCH_WORDS), f"{key}/{lang} is not translated")

    def test_english_is_identity(self):
        row = ("2024-25 COEP Technological University - Computer Engineering - GOPENS (General (male), Open, State Level): "
               "round 1 stage 1, closing rank #96, percentile 99.9666%, list type maharashtra_minority "
               "(source: 2024ENGG_CAP1_CutOff.pdf, page 1580)")
        self.assertEqual(i18n.localize_evidence_line(row, "en"), row)
        self.assertEqual(i18n.localize_fee("₹90,600/yr", "en"), "₹90,600/yr")
        self.assertEqual(i18n.localize_roi("2.90x (Median Pkg / 4-Yr Tuition)", "en"), "2.90x (Median Pkg / 4-Yr Tuition)")
        self.assertEqual(i18n.term("Pune", "en"), "Pune")
        self.assertEqual(i18n.localize_label("Shortlist Colleges (5 institutes)", "en"), "Shortlist Colleges (5 institutes)")

    def test_evidence_rows(self):
        row = ("2024-25 COEP Technological University - Computer Science and Engineering - DEFOBCS "
               "(Defense quota, Other Backward Class, State Level): round 1 stage 1, closing rank #1,112, "
               "percentile 99.5593%, list type maharashtra_minority (source: 2024ENGG_CAP1_CutOff.pdf, page 1580)")
        self.assertEqual(
            i18n.localize_evidence_line(row, "mr"),
            "2024-25 COEP Technological University - Computer Science and Engineering - DEFOBCS "
            "(संरक्षण कोटा, इतर मागास वर्ग, राज्यस्तर): फेरी 1 टप्पा 1, अंतिम रँक #1,112, पर्सेंटाइल 99.5593%, "
            "यादी प्रकार महाराष्ट्र/अल्पसंख्याक (स्रोत: 2024ENGG_CAP1_CutOff.pdf, पान 1580)")
        hi = i18n.localize_evidence_line(row, "hi")
        self.assertIn("क्लोज़िंग रैंक #1,112", hi)
        self.assertIn("(रक्षा कोटा, अन्य पिछड़ा वर्ग, राज्य स्तर)", hi)
        self.assertEqual(i18n.localize_evidence_line("2025-26: Closing Rank = 243, Closing Percentile = 99.89", "hi"),
                         "2025-26: क्लोज़िंग रैंक = 243, क्लोज़िंग पर्सेंटाइल = 99.89")
        self.assertIsNone(i18n.localize_evidence_line("The campus has a library and hostel.", "mr"),
                          "free text is not guessed at")
        self.assertEqual(i18n.localize_fee("₹90,600/yr (40% MahaDBT waiver)", "mr"), "₹90,600/वर्ष (40% MahaDBT सवलत)")
        self.assertEqual(i18n.localize_roi("2.90x (Median Pkg / 4-Yr Tuition)", "hi"),
                         "2.90x (मीडियन पैकेज / 4 साल की ट्यूशन फ़ीस)")
        self.assertEqual(i18n.localize_pdf_summary("MHT-CET / JEE scorecard · 2 pages · MHT-CET 2026 · percentile 95.4 · "
                                                   "category OBC", "mr"),
                         "MHT-CET / JEE गुणपत्रक · 2 पाने · MHT-CET 2026 · पर्सेंटाइल 95.4 · प्रवर्ग OBC")

    def test_translation_note_only_for_untranslated_text(self):
        done = [{"heading": "आढावा", "items": ["पसंती #1: COEP Technological University (कोड: `06006`)"]}]
        self.assertFalse(i18n.needs_translation_note(done))
        quoted = done + [{"heading": "PDF मधील संबंधित ओळी",
                          "items": ["The college has a large campus with hostel facilities [Uploaded PDF: a.pdf, p.1]"]}]
        self.assertTrue(i18n.needs_translation_note(quoted))

    def test_follow_up_chips_map_to_english(self):
        self.assertEqual(i18n.normalize_query("6 वर्षांचा कटऑफ ट्रेंड दाखवा"), "Show 6-year cutoff trends")
        self.assertEqual(i18n.normalize_query("CAP के लिए कौन-से दस्तावेज़ चाहिए?"), "Which documents do I need for CAP?")
        self.assertEqual(i18n.normalize_query("Show 6-year cutoff trends"), "Show 6-year cutoff trends")


if __name__ == "__main__":
    unittest.main()
