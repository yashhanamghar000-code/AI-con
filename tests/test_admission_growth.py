# -*- coding: utf-8 -*-
"""
Admission tools (chance meter, option-form builder/checker, allotment advice, CAP alerts, college extras)
and growth features (parent view, referrals, counsellor dashboard, WhatsApp bot). Fully offline.
"""
import hashlib
import hmac
import json
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
for p in (str(ROOT), str(ROOT / "scripts"), str(ROOT / "scripts" / "agents"), str(ROOT / "tests")):
    if p not in sys.path:
        sys.path.insert(0, p)

from admiro_backend.config.settings import settings  # noqa: E402
from admiro_backend.container import container  # noqa: E402
from admiro_backend.services.admission import districts  # noqa: E402
from admiro_backend.services.admission.chance import chance_band, chance_percent  # noqa: E402
from admiro_backend.services.alerts.push_service import PushService  # noqa: E402
from admiro_backend.services.growth.whatsapp_service import WhatsAppService, format_answer  # noqa: E402
from admiro_backend.services.journey.journey_service import JourneyService  # noqa: E402
from test_subscription_language_pdf import _Base  # noqa: E402

DB = container.db_manager

# Fake model: code -> predicted cutoff (interval +-1.5)
PRED = {"01001": 99.0, "02002": 97.0, "03003": 95.0, "04004": 92.0, "05005": 88.0, "06006": 80.0}


def fake_predict(code, branch, category):
    c = PRED.get(code)
    if c is None:
        return {"status": "unavailable", "predicted_cutoff": None}
    return {"status": "ok", "predicted_cutoff": c, "interval": [c - 1.5, c + 1.5], "history": [{"year": 2025, "cutoff": c}]}


def choice(code, branch="Computer Engineering", cc=None, name=None):
    return {"institute_code": code, "branch": branch, "institute_name": name or f"College {code}",
            "choice_code": cc or f"{code}2410", "category": "GOPENS"}


class ChanceAndDistanceTests(unittest.TestCase):
    def test_chance_math(self):
        pred = {"status": "ok", "predicted_cutoff": 92.0, "interval": [90.5, 93.5]}
        self.assertGreater(chance_percent(93, pred), 75)
        self.assertLess(chance_percent(89, pred), 25)
        self.assertEqual(chance_percent(92, pred), 50)
        self.assertIsNone(chance_percent(None, pred))
        self.assertIsNone(chance_percent(90, {"predicted_cutoff": None}))
        self.assertLessEqual(chance_percent(100, pred), 97)
        self.assertGreaterEqual(chance_percent(10, pred), 3)
        self.assertEqual(chance_band(85), "safe")
        self.assertEqual(chance_band(50), "target")
        self.assertEqual(chance_band(10), "dream")
        self.assertEqual(chance_band(None), "unknown")

    def test_district_distance(self):
        self.assertEqual(districts.distance_km("Pune", "pune"), 0)
        self.assertTrue(100 < districts.distance_km("Pune", "Mumbai City") < 140)
        self.assertEqual(districts.resolve("Pimpri Chinchwad"), districts.resolve("Pune"))
        self.assertIsNone(districts.distance_km("Atlantis", "Pune"))


class _Student(_Base):
    def student(self, tag="adm", percentile=93.0, district="Pune"):
        data = self.subscribed_user(tag)
        uid = data["user"]["id"]
        r = self.client.post("/api/onboarding/save", headers=self.h(data), json={
            "user_id": uid, "current_step": 5, "is_confirmed": True,
            "personal_info": {"fullName": "Riya Patil", "category": "OPEN", "district": district},
            "academic_info": {"category": "OPEN", "exam": "MHT-CET"},
            "marks_info": {"mht_cet_percentile": percentile},
            "interests_info": {"branches": ["Computer Engineering"], "locations": ["Pune"]},
        })
        self.assertEqual(r.status_code, 200, r.text)
        return data

    def login(self, email):
        r = self.client.post("/api/auth/login", json={"email": email, "password": "Passw0rd123"})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()


class OptionFormTests(_Student):
    def setUp(self):
        self._p = mock.patch.object(container.admission_service, "_predict", side_effect=fake_predict)
        self._p.start()

    def tearDown(self):
        self._p.stop()

    def test_requires_subscription(self):
        self.assertEqual(self.client.get("/api/admission/option-form").status_code, 401)
        d = self.register("nosubof")
        self.assertEqual(self.client.get("/api/admission/option-form", headers=self.h(d)).status_code, 402)

    def test_check_flags_mistakes(self):
        d = self.student("ofcheck")
        # safe college first, then harder ones, a duplicate and no real safety below
        bad = [choice("05005"), choice("01001"), choice("02002"), choice("01001")]
        r = self.client.post("/api/admission/option-form/check", headers=self.h(d), json={"choices": bad})
        self.assertEqual(r.status_code, 200, r.text)
        a = r.json()["audit"]
        ids = {c["id"] for c in a["checks"]}
        self.assertEqual(a["overall"], "fail")
        self.assertIn("first", ids)
        self.assertTrue(any(i.startswith("order_") for i in ids))
        self.assertTrue(any(i.startswith("dup_") for i in ids))
        self.assertIn("few", ids)
        self.assertEqual([c["preference_no"] for c in a["choices"]], [1, 2, 3, 4])
        self.assertGreaterEqual(a["choices"][0]["chance"], 80)
        self.assertEqual(a["choices"][0]["band"], "safe")

    def test_good_order_and_marathi(self):
        d = self.student("ofgood")
        good = [choice(c) for c in ("01001", "02002", "03003", "04004", "05005", "06006")]
        r = self.client.post("/api/admission/option-form/check", headers=self.h(d), json={"choices": good, "language": "mr"})
        a = r.json()["audit"]
        ids = {c["id"]: c for c in a["checks"]}
        self.assertEqual(ids["order"]["status"], "ok")
        self.assertEqual(ids["safe"]["status"], "ok")
        self.assertFalse(any(i.startswith("order_") for i in ids))
        self.assertRegex(a["disclaimer"], r"[ऀ-ॿ]")

    def test_save_get_export_and_validation(self):
        d = self.student("ofsave")
        r = self.client.put("/api/admission/option-form", headers=self.h(d),
                            json={"choices": [choice("01001"), choice("05005", cc="050052410T")]})
        self.assertEqual(r.status_code, 200, r.text)
        g = self.client.get("/api/admission/option-form", headers=self.h(d)).json()
        self.assertEqual(len(g["choices"]), 2)
        self.assertEqual(g["choices"][1]["choice_code"], "050052410T")
        csv = self.client.get("/api/admission/option-form/export.csv", headers=self.h(d))
        self.assertEqual(csv.status_code, 200)
        self.assertIn("text/csv", csv.headers["content-type"])
        self.assertIn("050052410T", csv.text)
        bad = self.client.put("/api/admission/option-form", headers=self.h(d), json={"choices": [{"institute_code": "1"}]})
        self.assertEqual(bad.status_code, 400)
        r = self.client.put("/api/admission/option-form", headers=self.h(d), json={"choices": []})
        self.assertEqual(r.status_code, 200)

    def test_build_uses_real_cutoffs(self):
        self._p.stop()  # real forecaster
        try:
            d = self.student("ofbuild", percentile=95.0)
            r = self.client.post("/api/admission/option-form/build", headers=self.h(d))
            if r.status_code == 400:
                self.skipTest("cutoff data/model not available in this checkout")
            self.assertEqual(r.status_code, 200, r.text)
            body = r.json()
            self.assertFalse(body["saved"])
            ch = body["choices"]
            self.assertTrue(ch)
            preds = [c["predicted_cutoff"] or 0 for c in ch]
            self.assertEqual(preds, sorted(preds, reverse=True))
            self.assertTrue(all(c["chance"] is not None for c in ch))
        finally:
            self._p.start()

    def test_build_needs_percentile(self):
        d = self.subscribed_user("ofnopct")
        r = self.client.post("/api/admission/option-form/build", headers=self.h(d))
        self.assertEqual(r.status_code, 400)


class AllotmentTests(_Student):
    def setUp(self):
        self._p = mock.patch.object(container.admission_service, "_predict", side_effect=fake_predict)
        self._p.start()

    def tearDown(self):
        self._p.stop()

    def _form(self, d, codes):
        r = self.client.put("/api/admission/option-form", headers=self.h(d), json={"choices": [choice(c) for c in codes]})
        self.assertEqual(r.status_code, 200, r.text)

    def post(self, d, **body):
        r = self.client.post("/api/admission/allotment", headers=self.h(d), json=body)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["advice"]

    def test_decisions(self):
        d = self.student("alot", percentile=93.0)
        self._form(d, ["03003", "04004", "05005", "06006"])  # 95 (chance ~10), 92 (~70), 88, 80
        self.assertEqual(self.post(d, cap_round=1, institute_code="03003", branch="Computer Engineering")["decision"], "AUTO_FREEZE")
        fl = self.post(d, cap_round=1, institute_code="05005", branch="Computer Engineering")
        self.assertEqual(fl["decision"], "FLOAT")
        self.assertEqual(fl["preference_no"], 3)
        self.assertTrue(fl["higher_choices"])
        self.assertEqual(self.post(d, cap_round=3, institute_code="05005", last_round=True)["decision"], "FREEZE")
        self.assertEqual(self.post(d, cap_round=2, allotted=False)["decision"], "NOT_ALLOTTED")
        hist = self.client.get("/api/admission/allotment", headers=self.h(d)).json()
        self.assertEqual(len(hist["history"]), 4)

    def test_freeze_when_higher_choices_hopeless(self):
        d = self.student("alot2", percentile=90.0)
        self._form(d, ["01001", "02002", "05005"])  # 99 and 97 are out of reach at 90
        self.assertEqual(self.post(d, cap_round=1, institute_code="05005")["decision"], "FREEZE")

    def test_slide_when_only_same_institute_is_hopeful(self):
        d = self.student("alot3", percentile=93.0)
        self.client.put("/api/admission/option-form", headers=self.h(d), json={"choices": [
            choice("04004", "Computer Engineering"), choice("04004", "Information Technology"), choice("06006")]})
        with mock.patch.object(container.admission_service, "_predict",
                               side_effect=lambda c, b, cat: fake_predict(c, b, cat) if c != "04004" or "Computer" in b
                               else {"status": "ok", "predicted_cutoff": 91.0, "interval": [89.5, 92.5]}):
            a = self.post(d, cap_round=1, institute_code="04004", institute_name="College 04004",
                          branch="Information Technology", preference_no=2)
        self.assertEqual(a["decision"], "SLIDE")

    def test_validation(self):
        d = self.student("alot4")
        r = self.client.post("/api/admission/allotment", headers=self.h(d), json={"cap_round": 9})
        self.assertEqual(r.status_code, 422)
        r = self.client.post("/api/admission/allotment", headers=self.h(d), json={"cap_round": 1, "allotted": True})
        self.assertEqual(r.status_code, 400)


class CollegeExtrasTests(_Student):
    def test_extras_never_invent(self):
        d = self.student("extras", district="Nagpur")
        r = self.client.get("/api/admission/colleges/06271/extras?district=Pune", headers=self.h(d))
        self.assertEqual(r.status_code, 200, r.text)
        e = r.json()["extras"]
        self.assertIn("hostel_documents", e)
        for doc in e["hostel_documents"]:
            self.assertTrue(doc["url"].startswith("https://"))
        if e.get("distance_km") is not None:
            self.assertGreater(e["distance_km"], 500)
        r = self.client.get("/api/admission/colleges/99999/extras", headers=self.h(d))
        e = r.json()["extras"]
        self.assertFalse(e.get("website"))
        self.assertEqual(e["hostel_documents"], [])


class AlertsTests(_Student):
    def test_push_token_register_and_validation(self):
        d = self.register("push")
        bad = self.client.post("/api/admission/push-tokens", headers=self.h(d), json={"token": "abc"})
        self.assertEqual(bad.status_code, 400)
        ok = self.client.post("/api/admission/push-tokens", headers=self.h(d),
                              json={"token": "ExponentPushToken[abcDEF123ghiJKL456]", "platform": "android", "language": "mr"})
        self.assertEqual(ok.status_code, 200, ok.text)
        self.assertIn("ExponentPushToken[abcDEF123ghiJKL456]", container.push_service.tokens_for([d["user"]["id"]]))
        self.client.delete("/api/admission/push-tokens", headers=self.h(d), params={"token": "ExponentPushToken[abcDEF123ghiJKL456]"})
        self.assertEqual(container.push_service.tokens_for([d["user"]["id"]]), [])

    def test_push_delivery_and_pruning(self):
        sent = []

        def sender(batch):
            sent.append(batch)
            return [{"status": "ok"} if i == 0 else {"status": "error", "details": {"error": "DeviceNotRegistered"}}
                    for i, _ in enumerate(batch)]

        push = PushService(DB, sender=sender)
        uid = self.register("push2")["user"]["id"]
        push.register(uid, "ExponentPushToken[one_aaaaaaaaaaaa]", "android")
        push.register(uid, "ExponentPushToken[two_bbbbbbbbbbbb]", "ios")
        with mock.patch.object(settings, "PUSH_ENABLED", True):
            push._deliver([{"to": t, "title": "T", "body": "B"} for t in push.tokens_for([uid])])
        self.assertEqual(len(sent[0]), 2)
        self.assertEqual(len(push.tokens_for([uid])), 1)
        with mock.patch.object(settings, "PUSH_ENABLED", False):
            self.assertEqual(push.send([uid], "T", "B"), 0)

    def test_deadline_reminders_dedupe(self):
        push = mock.Mock()
        push.send.return_value = 1
        js = JourneyService(DB, push=push)
        uid = self.student("remind")["user"]["id"]
        title = f"Option form filling closes {time.time_ns()}"
        ev = js.upsert_event(cycle_year="2031", title=title, source_url="https://cetcell.mahacet.org/notice",
                             scheduled_start="2031-05-01", scheduled_end="2031-05-11")
        event_id = ev.get("event_id") or ev.get("event", {}).get("event_id")
        self.assertGreaterEqual(js.send_deadline_reminders(today="2031-05-10", days_ahead=2), 1)
        js.send_deadline_reminders(today="2031-05-10", days_ahead=2)  # again: nothing new for this user
        js.send_deadline_reminders(today="2031-06-10", days_ahead=2)  # outside the window
        mine = [n for n in js.notifications(uid) if n["kind"] == "deadline" and (not event_id or n["event_id"] == event_id)]
        self.assertEqual(len(mine), 1, "one reminder per event and date")
        self.assertTrue(mine[0]["message"].startswith("Closes 2031-05-11") and title in mine[0]["message"])


class FamilyTests(_Student):
    def test_parent_links_and_sees_progress(self):
        stu = self.student("famstu")
        par = self.register("famparent")
        inv = self.client.post("/api/family/invite", headers=self.h(stu)).json()
        self.assertEqual(len(inv["code"]), 8)
        self.assertIn("/family?code=", inv["link"])
        # parent cannot see before linking
        sid = stu["user"]["id"]
        self.assertEqual(self.client.get(f"/api/family/children/{sid}", headers=self.h(par)).status_code, 403)
        r = self.client.post("/api/family/link", headers=self.h(par), json={"code": inv["code"].lower()})
        self.assertEqual(r.status_code, 200, r.text)
        # code is single use
        self.assertEqual(self.client.post("/api/family/link", headers=self.h(self.register("fam3")), json={"code": inv["code"]}).status_code, 400)
        kids = self.client.get("/api/family/children", headers=self.h(par)).json()["children"]
        self.assertEqual([k["student_id"] for k in kids], [sid])
        s = self.client.get(f"/api/family/children/{sid}", headers=self.h(par)).json()["student"]
        self.assertEqual(s["profile"]["percentile"], 93.0)
        self.assertNotIn("password_hash", json.dumps(s))
        rep = self.client.get(f"/api/family/children/{sid}/report?language=hi", headers=self.h(par))
        self.assertEqual(rep.status_code, 200)
        self.assertTrue(rep.content.startswith(b"%PDF"))
        parents = self.client.get("/api/family/parents", headers=self.h(stu)).json()["parents"]
        self.assertEqual(len(parents), 1)
        self.client.delete(f"/api/family/parents/{par['user']['id']}", headers=self.h(stu))
        self.assertEqual(self.client.get(f"/api/family/children/{sid}", headers=self.h(par)).status_code, 403)

    def test_cannot_link_self_or_bad_code(self):
        stu = self.subscribed_user("famself")
        code = self.client.post("/api/family/invite", headers=self.h(stu)).json()["code"]
        self.assertEqual(self.client.post("/api/family/link", headers=self.h(stu), json={"code": code}).status_code, 400)
        self.assertEqual(self.client.post("/api/family/link", headers=self.h(stu), json={"code": "ZZZZZZZZ"}).status_code, 400)


class ReferralTests(_Base):
    def test_both_get_reward_once(self):
        a = self.register("refa")
        s = self.client.get("/api/referrals/me", headers=self.h(a)).json()
        self.assertTrue(s["code"].startswith("ADMIRO"))
        self.assertIn("/signup?ref=", s["link"])
        r = self.client.post("/api/auth/register", json={"name": "Refb", "email": f"refb_{time.time_ns()}@example.com",
                                                          "password": "Passw0rd123", "referral_code": s["code"].lower()})
        self.assertEqual(r.status_code, 200, r.text)
        b = r.json()
        self.assertEqual(self.client.get("/api/referrals/me", headers=self.h(a)).json()["invited"], 1)
        self.subscribe(b)
        s2 = self.client.get("/api/referrals/me", headers=self.h(a)).json()
        self.assertEqual(s2["rewarded"], 1)
        # A got a reward even without buying; B's plan got extra days
        self.assertTrue(container.subscription_service.is_active(a["user"]["id"]))
        self.subscribe(b, plan="monthly")  # second purchase: no second reward
        self.assertEqual(self.client.get("/api/referrals/me", headers=self.h(a)).json()["rewarded"], 1)

    def test_bad_or_self_code_is_ignored(self):
        r = self.client.post("/api/auth/register", json={"name": "Refc", "email": f"refc_{time.time_ns()}@example.com",
                                                          "password": "Passw0rd123", "referral_code": "ADMIROXXXXX"})
        self.assertEqual(r.status_code, 200)


class CounsellorTests(_Student):
    def staff(self, role="counselor"):
        d = self.register(f"staff{role}")
        DB._execute(f"UPDATE users SET role = {DB.ph} WHERE id = {DB.ph}", (role, d["user"]["id"]))
        return self.login(d["user"]["email"])

    def test_role_guard(self):
        stu = self.subscribed_user("cstu")
        self.assertEqual(self.client.get("/api/counsellor/students", headers=self.h(stu)).status_code, 403)
        self.assertEqual(self.client.get("/api/counsellor/insights").status_code, 401)

    def test_dashboard_notes_and_insights(self):
        stu = self.student("cstu2")
        sid = stu["user"]["id"]
        c = self.staff("counselor")
        self.assertTrue(c["subscription"]["active"], "counsellors work in the product without a plan")
        lst = self.client.get("/api/counsellor/students", headers=self.h(c), params={"q": stu["user"]["email"]})
        self.assertEqual(lst.status_code, 200, lst.text)
        self.assertEqual([s["student_id"] for s in lst.json()["students"]], [sid])
        r = self.client.post(f"/api/counsellor/students/{sid}/notes", headers=self.h(c),
                             json={"note": "Add two more safe colleges in Pune.", "shared": True})
        self.assertEqual(r.status_code, 200, r.text)
        self.client.post(f"/api/counsellor/students/{sid}/notes", headers=self.h(c), json={"note": "Private: call parent", "shared": False})
        detail = self.client.get(f"/api/counsellor/students/{sid}", headers=self.h(c)).json()["student"]
        self.assertEqual(len(detail["notes"]), 2)
        notes = self.client.get("/api/journey/notifications", headers=self.h(stu)).json()
        self.assertIn("safe colleges", json.dumps(notes))
        self.assertNotIn("call parent", json.dumps(notes))
        ins = self.client.get("/api/counsellor/insights", headers=self.h(c)).json()
        self.assertIn("popular_questions", ins)
        self.assertNotIn("payments", ins)
        from tests.admin_login import admin_headers
        self.assertIn("payments", self.client.get("/api/counsellor/insights", headers=admin_headers(self, self.client)).json())


class WhatsAppTests(_Base):
    SECRET = "test-app-secret"

    def setUp(self):
        self.out = []
        self.chat = mock.Mock()
        self.chat.answer_query.return_value = {"title": "Top colleges", "summary": "Here are colleges for you.",
                                               "shortlist": [{"institute_name": "COEP", "branch": "Computer", "chance_percent": 70}]}
        self.svc = WhatsAppService(DB, self.chat, container.subscription_service, sender=lambda to, text: self.out.append((to, text)))

    def msg(self, phone, text, mid=None):
        return {"entry": [{"changes": [{"value": {"messages": [{"from": phone, "id": mid or f"wamid.{time.time_ns()}",
                                                                 "type": "text", "text": {"body": text}}]}}]}]}

    def test_signature(self):
        body = b'{"x":1}'
        sig = "sha256=" + hmac.new(self.SECRET.encode(), body, hashlib.sha256).hexdigest()
        with mock.patch.object(settings, "WHATSAPP_APP_SECRET", self.SECRET):
            self.assertTrue(WhatsAppService.verify_signature(body, sig))
            self.assertFalse(WhatsAppService.verify_signature(body, "sha256=00"))
            self.assertFalse(WhatsAppService.verify_signature(body, None))
            r = self.client.post("/api/whatsapp/webhook", content=body, headers={"X-Hub-Signature-256": "sha256=bad"})
            self.assertEqual(r.status_code, 401)
            r = self.client.post("/api/whatsapp/webhook", content=body, headers={"X-Hub-Signature-256": sig})
            self.assertEqual(r.status_code, 200)

    def test_verify_handshake(self):
        with mock.patch.object(settings, "WHATSAPP_VERIFY_TOKEN", "vt"):
            r = self.client.get("/api/whatsapp/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "vt", "hub.challenge": "42"})
            self.assertEqual((r.status_code, r.text), (200, "42"))
            r = self.client.get("/api/whatsapp/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "no", "hub.challenge": "42"})
            self.assertEqual(r.status_code, 401)

    def test_link_and_answer(self):
        d = self.subscribed_user("wa")
        phone = f"91{time.time_ns() % 10**10:010d}"
        self.svc.handle_payload(self.msg(phone, "hello"), background=False)
        self.assertIn("LINK", self.out[-1][1])
        self.chat.answer_query.assert_not_called()
        code = self.client.post("/api/whatsapp/link-code", headers=self.h(d)).json()["code"]
        self.svc.handle_payload(self.msg(phone, f"LINK {code}"), background=False)
        st = self.client.get("/api/whatsapp/status", headers=self.h(d)).json()
        self.assertTrue(st["linked"])
        self.assertNotIn(phone, json.dumps(st))  # masked
        mid = f"wamid.dup{time.time_ns()}"
        self.svc.handle_payload(self.msg(phone, "best colleges for 93 percentile", mid), background=False)
        self.svc.handle_payload(self.msg(phone, "best colleges for 93 percentile", mid), background=False)  # retry -> ignored
        self.assertEqual(self.chat.answer_query.call_count, 1)
        self.assertIn("COEP", self.out[-1][1])
        self.client.delete("/api/whatsapp/link", headers=self.h(d))
        self.assertFalse(self.client.get("/api/whatsapp/status", headers=self.h(d)).json()["linked"])

    def test_format_answer_limit(self):
        text = format_answer({"title": "T", "summary": "x" * 9000}, "en")
        self.assertLessEqual(len(text), 3500)


class PrivacyTests(_Student):
    def test_export_and_delete_cover_new_tables(self):
        with mock.patch.object(container.admission_service, "_predict", side_effect=fake_predict):
            d = self.student("priv")
            self.client.put("/api/admission/option-form", headers=self.h(d), json={"choices": [choice("01001")]})
            self.client.post("/api/admission/allotment", headers=self.h(d), json={"cap_round": 1, "institute_code": "01001"})
        uid = d["user"]["id"]
        exported = DB.export_user_data(uid)
        self.assertEqual(len(exported["option_form"]), 1)
        self.assertEqual(len(exported["cap_allotments"]), 1)
        DB.delete_user(uid)
        self.assertIsNone(DB._fetchone(f"SELECT user_id FROM option_forms WHERE user_id = {DB.ph}", (uid,)))
        self.assertIsNone(DB._fetchone(f"SELECT id FROM cap_allotments WHERE user_id = {DB.ph}", (uid,)))


if __name__ == "__main__":
    unittest.main()
