# -*- coding: utf-8 -*-
"""
Cross-user isolation (IDOR / broken access control) regression tests.

Two subscribed students A and B: A creates data on every per-user surface, then B tries to read or
change it. Staff exceptions (admin: everything; counsellor: students via /api/counsellor/*; linked
parent: /api/family/children/{id}*) are checked too. Fully offline (TestClient, mocked chat pipeline).
"""

import json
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
from admiro_backend.container import container  # noqa: E402
from admiro_backend.services.growth.whatsapp_service import LINK_MAX_FAILURES, WhatsAppService  # noqa: E402
from tests.test_subscription_language_pdf import FAKE_SHORTLIST, SCORECARD  # noqa: E402

DB = container.db_manager
TOKEN_A = "ExponentPushToken[isoA_aaaaaaaaaaaa]"


class _Iso(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._rl = mock.patch.object(settings, "RATE_LIMIT_ENABLED", False)
        cls._rl.start()
        cls.client = TestClient(api.app)

    @classmethod
    def tearDownClass(cls):
        cls._rl.stop()

    @staticmethod
    def h(d):
        return {"Authorization": f"Bearer {d['token']}"}

    def register(self, tag):
        r = self.client.post("/api/auth/register", json={"name": tag.title(), "email": f"{tag}_{time.time_ns()}@example.com",
                                                         "password": "Passw0rd123"})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def subscribed(self, tag, percentile=None):
        d = self.register(tag)
        co = self.client.post("/api/subscription/checkout", json={"plan_id": "cap_season"}, headers=self.h(d))
        act = self.client.post("/api/subscription/activate", json={"order_id": co.json()["checkout"]["order_id"]}, headers=self.h(d))
        self.assertEqual(act.status_code, 200, act.text)
        if percentile is not None:
            r = self.client.post("/api/onboarding/save", headers=self.h(d), json={
                "user_id": d["user"]["id"], "current_step": 5, "is_confirmed": True,
                "personal_info": {"fullName": tag.title(), "category": "OPEN", "district": "Pune"},
                "academic_info": {"category": "OPEN", "exam": "MHT-CET"},
                "marks_info": {"mht_cet_percentile": percentile},
                "interests_info": {"branches": ["Computer Engineering"], "locations": ["Pune"]},
            })
            self.assertEqual(r.status_code, 200, r.text)
        return d

    def staff(self, role):
        d = self.register(f"iso{role}")
        DB._execute(f"UPDATE users SET role = {DB.ph} WHERE id = {DB.ph}", (role, d["user"]["id"]))
        r = self.client.post("/api/auth/login", json={"email": d["user"]["email"], "password": "Passw0rd123"})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()


class ProfileHistoryIsolation(_Iso):
    def test_profile_and_history_are_owner_only(self):
        a, b = self.subscribed("isoa", 91.5), self.subscribed("isob", 70.0)
        aid, bid = a["user"]["id"], b["user"]["id"]
        self.assertEqual(self.client.get(f"/api/onboarding/profile/{aid}", headers=self.h(b)).status_code, 403)
        self.assertEqual(self.client.get(f"/api/chat/history/{aid}", headers=self.h(b)).status_code, 403)
        self.assertEqual(self.client.get(f"/api/v1/onboarding/profile/{aid}", headers=self.h(b)).status_code, 403)
        # A user_id in the body never redirects the write.
        r = self.client.post("/api/onboarding/save", headers=self.h(b), json={"user_id": aid, "marks_info": {"mht_cet_percentile": 1.0}})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["user_id"], bid)
        own = self.client.get(f"/api/onboarding/profile/{aid}", headers=self.h(a)).json()
        self.assertEqual(json.dumps(own).count("91.5"), 1)
        # A student account with an old "admin" role is just a student: it cannot read other tenants.
        old_admin = self.staff("admin")
        self.assertIn(self.client.get(f"/api/onboarding/profile/{aid}", headers=self.h(old_admin)).status_code, (402, 403))
        self.assertIn(self.client.get(f"/api/chat/history/{aid}", headers=self.h(old_admin)).status_code, (402, 403))

    def test_export_contains_only_own_data(self):
        a, b = self.subscribed("isoexa", 88.8), self.subscribed("isoexb")
        exp = self.client.get("/api/auth/me/export", headers=self.h(b)).json()["data"]
        self.assertEqual(exp["user"]["id"], b["user"]["id"])
        self.assertNotIn(a["user"]["email"], json.dumps(exp))
        self.assertNotIn("88.8", json.dumps(exp["profile"]))


class ChatIsolation(_Iso):
    def setUp(self):
        svc = container.chat_service
        self._p1 = mock.patch.object(svc, "_orchestrator", object())
        self._p2 = mock.patch.object(svc, "_run_orchestrator", side_effect=lambda q, ctx, sid, uid, **_kw: {
            **FAKE_SHORTLIST, "offer_pdf": True, "message": f"for {(ctx or {}).get('percentile')}"})
        self._p1.start()
        self.run = self._p2.start()

    def tearDown(self):
        self._p2.stop()
        self._p1.stop()

    def ask(self, d, **body):
        r = self.client.post("/api/chat", json={"query": "best Pune computer engineering colleges", **body}, headers=self.h(d))
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_memory_cache_and_history_are_per_user(self):
        a, b = self.subscribed("isoca", 93.3), self.subscribed("isocb", 61.1)
        aid, bid = a["user"]["id"], b["user"]["id"]
        self.ask(a)
        self.assertEqual(self.run.call_args[0][2], aid)
        # B sends A's id as session_id / user_id: memory and history stay keyed by B's token.
        out = self.ask(b, session_id=aid, user_id=aid)
        self.assertEqual(self.run.call_args[0][2], bid)
        self.assertEqual(self.run.call_args[0][3], bid)
        self.assertFalse(out["cached"], "an answer cached for A must never be served to B")
        self.assertNotIn("93.3", json.dumps(out))
        again = self.ask(a)
        self.assertTrue(again["cached"])
        self.assertNotIn("61.1", json.dumps(again))
        hist_b = self.client.get(f"/api/chat/history/{bid}", headers=self.h(b)).json()["history"]
        self.assertEqual(len([m for m in hist_b if m["role"] == "user"]), 1)

    def test_report_pdf_token_is_bound_to_owner(self):
        a, b = self.subscribed("isopa", 90.0), self.subscribed("isopb")
        url = self.ask(a)["pdf_url"]
        self.assertTrue(url)
        with mock.patch("scripts.pdf_generator.generate_college_list_pdf", return_value=b"%PDF-1.4 iso"):
            self.assertEqual(self.client.get(url, headers=self.h(b)).status_code, 404)
            self.assertEqual(self.client.get(url, headers=self.h(a)).status_code, 200)
            self.assertIn(self.client.get(url, headers=self.h(self.staff("admin"))).status_code, (402, 404),
                          "an old admin user role grants nothing")

    def test_uploaded_documents_are_owner_only(self):
        a, b = self.subscribed("isoda"), self.subscribed("isodb")
        up = self.client.post("/api/chat/upload-pdf", headers=self.h(a), files={"file": ("s.pdf", SCORECARD, "application/pdf")})
        self.assertEqual(up.status_code, 200, up.text)
        doc_id = up.json()["document"]["doc_id"]
        self.assertEqual(self.client.get("/api/chat/documents", headers=self.h(b)).json()["documents"], [])
        self.assertEqual(self.client.post("/api/chat", headers=self.h(b),
                                          json={"query": "my percentile?", "uploaded_doc_id": doc_id}).status_code, 403)
        self.assertEqual(self.client.post("/api/chat/stream", headers=self.h(b),
                                          json={"query": "my percentile?", "uploaded_doc_id": doc_id}).status_code, 403)
        self.assertEqual(self.client.delete(f"/api/chat/documents/{doc_id}", headers=self.h(b)).status_code, 404)
        self.assertEqual(len(self.client.get("/api/chat/documents", headers=self.h(a)).json()["documents"]), 1)


class ToolsIsolation(_Iso):
    def test_option_form_allotment_assessments(self):
        a, b = self.subscribed("isooa", 92.0), self.subscribed("isoob", 80.0)
        with mock.patch.object(container.admission_service, "_predict",
                               return_value={"predicted_cutoff": 90.0, "confidence": "medium"}):
            r = self.client.put("/api/admission/option-form", headers=self.h(a),
                                json={"choices": [{"institute_code": "06006", "institute_name": "ISO-A College", "branch": "Computer Engineering"}]})
            self.assertEqual(r.status_code, 200, r.text)
            self.client.post("/api/admission/allotment", headers=self.h(a),
                             json={"cap_round": 1, "institute_code": "06006", "institute_name": "ISO-A College"})
            self.assertNotIn("ISO-A", json.dumps(self.client.get("/api/admission/option-form", headers=self.h(b)).json()))
            self.assertNotIn("ISO-A", self.client.get("/api/admission/option-form/export.csv", headers=self.h(b)).text)
            self.assertEqual(self.client.get("/api/admission/allotment", headers=self.h(b)).json()["history"], [])
        test = self.client.post("/api/career/practice/start", headers=self.h(a), json={"subject": "mixed", "count": 5}).json()
        r = self.client.post("/api/career/practice/submit", headers=self.h(b), json={"test_id": test["test_id"], "answers": {}})
        self.assertEqual(r.status_code, 404)
        r = self.client.post("/api/career/practice/submit", headers=self.h(a), json={"test_id": test["test_id"], "answers": {}})
        self.assertEqual(r.status_code, 200, "B's attempt must not consume A's test")
        self.assertEqual(self.client.get("/api/career/practice/history", headers=self.h(b)).json().get("attempts", []), [])
        self.assertIsNone(self.client.get("/api/career/aptitude/latest", headers=self.h(b)).json()["result"])

    def test_journey_checklist_and_notifications(self):
        a, b = self.subscribed("isoja"), self.subscribed("isojb")
        aid = a["user"]["id"]
        keys = list(self.client.get("/api/journey/checklist", headers=self.h(a)).json()["items"]) or ["documents_ready"]
        r = self.client.put(f"/api/journey/checklist/{keys[0]}", headers=self.h(a), json={"done": True})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertFalse(self.client.get("/api/journey/checklist", headers=self.h(b)).json()["items"].get(keys[0]))
        container.journey_service_factory().notify(aid, "iso", "test", "ISO private notice", f"{aid}:iso", push=False)
        self.assertNotIn("ISO private", json.dumps(self.client.get("/api/journey/notifications", headers=self.h(b)).json()))
        nid = self.client.get("/api/journey/notifications", headers=self.h(a)).json()["notifications"][0]["id"]
        self.client.post(f"/api/journey/notifications/{nid}/read", headers=self.h(b))
        unread = self.client.get("/api/journey/notifications?unread=true", headers=self.h(a)).json()["notifications"]
        self.assertIn(nid, [n["id"] for n in unread], "B must not be able to mark A's notification read")

    def test_subscription_order_and_push_token(self):
        a, b = self.register("isosa"), self.register("isosb")
        order = self.client.post("/api/subscription/checkout", json={"plan_id": "cap_season"}, headers=self.h(a)).json()["checkout"]["order_id"]
        self.assertEqual(self.client.post("/api/subscription/activate", json={"order_id": order}, headers=self.h(b)).status_code, 403)
        self.assertFalse(self.client.get("/api/subscription/status", headers=self.h(b)).json()["active"])
        self.client.post("/api/admission/push-tokens", headers=self.h(a), json={"token": TOKEN_A})
        self.client.delete("/api/admission/push-tokens", headers=self.h(b), params={"token": TOKEN_A})
        self.assertIn(TOKEN_A, container.push_service.tokens_for([a["user"]["id"]]))


class StaffAndFamilyIsolation(_Iso):
    def test_family_routes_need_a_link(self):
        a, stranger = self.subscribed("isofa", 90.0), self.register("isofstranger")
        aid = a["user"]["id"]
        self.assertEqual(self.client.get(f"/api/family/children/{aid}", headers=self.h(stranger)).status_code, 403)
        self.assertEqual(self.client.get(f"/api/family/children/{aid}/report", headers=self.h(stranger)).status_code, 403)
        parent = self.register("isofparent")
        code = self.client.post("/api/family/invite", headers=self.h(a)).json()["code"]
        self.assertEqual(self.client.post("/api/family/link", headers=self.h(parent), json={"code": code}).status_code, 200)
        self.assertEqual(self.client.get(f"/api/family/children/{aid}", headers=self.h(parent)).status_code, 200)
        # Another student cannot remove A's parent link.
        b = self.subscribed("isofb")
        self.assertEqual(self.client.delete(f"/api/family/parents/{parent['user']['id']}", headers=self.h(b)).status_code, 404)
        self.assertEqual(self.client.get(f"/api/family/children/{aid}", headers=self.h(parent)).status_code, 200)
        # A parent never sees counsellor-private notes.
        c = self.staff("counselor")
        self.client.post(f"/api/counsellor/students/{aid}/notes", headers=self.h(c), json={"note": "ISO private note", "shared": False})
        self.assertNotIn("ISO private", json.dumps(self.client.get(f"/api/family/children/{aid}", headers=self.h(parent)).json()))

    def test_counsellor_routes(self):
        a, b = self.subscribed("isocsa"), self.subscribed("isocsb")
        aid = a["user"]["id"]
        for path in (f"/api/counsellor/students/{aid}", "/api/counsellor/students", "/api/counsellor/insights"):
            self.assertEqual(self.client.get(path, headers=self.h(b)).status_code, 403, path)
        self.assertEqual(self.client.post(f"/api/counsellor/students/{aid}/notes", headers=self.h(b),
                                          json={"note": "hi there"}).status_code, 403)
        c, admin = self.staff("counselor"), self.staff("admin")
        self.assertEqual(self.client.get(f"/api/counsellor/students/{aid}", headers=self.h(c)).status_code, 200)
        # Counsellors work with students only: not admins' or other staff's accounts (chat, email, notes).
        self.assertEqual(self.client.get(f"/api/counsellor/students/{admin['user']['id']}", headers=self.h(c)).status_code, 404)
        self.assertEqual(self.client.post(f"/api/counsellor/students/{admin['user']['id']}/notes", headers=self.h(c),
                                          json={"note": "hello admin"}).status_code, 404)
        self.assertEqual(self.client.get(f"/api/counsellor/students/{c['user']['id']}", headers=self.h(admin)).status_code, 403,
                         "an old admin user role is not staff")
        from tests.admin_login import admin_headers
        self.assertEqual(self.client.get(f"/api/counsellor/students/{aid}", headers=admin_headers(self, self.client)).status_code, 200)

    def test_admin_routes_are_admin_only(self):
        b, c = self.subscribed("isoadm"), self.staff("counselor")
        for d in (b, c):
            self.assertEqual(self.client.get("/api/admin/stats", headers=self.h(d)).status_code, 403)
            self.assertEqual(self.client.post(f"/api/admin/users/{d['user']['id']}/role", headers=self.h(d),
                                              json={"role": "admin"}).status_code, 403)
            self.assertEqual(self.client.post(f"/api/admin/users/{d['user']['id']}/subscription", headers=self.h(d),
                                              json={}).status_code, 403)


class WhatsAppIsolation(_Iso):
    def test_status_is_per_user_and_link_codes_cannot_be_brute_forced(self):
        a, b = self.subscribed("isowa"), self.subscribed("isowb")
        out = []
        svc = WhatsAppService(DB, mock.Mock(), container.subscription_service, sender=lambda to, text: out.append((to, text)))

        def msg(phone, text):
            return {"entry": [{"changes": [{"value": {"messages": [{"from": phone, "id": f"wamid.iso{time.time_ns()}",
                                                                     "type": "text", "text": {"body": text}}]}}]}]}

        code = self.client.post("/api/whatsapp/link-code", headers=self.h(a)).json()["code"]
        attacker = f"91{time.time_ns() % 10**10:010d}"
        wrong = f"{(int(code) - 100000 + 1) % 900000 + 100000}"
        for _ in range(LINK_MAX_FAILURES):
            svc.handle_payload(msg(attacker, f"LINK {wrong}"), background=False)
        svc.handle_payload(msg(attacker, f"LINK {code}"), background=False)  # right code, but this phone is locked out
        self.assertFalse(self.client.get("/api/whatsapp/status", headers=self.h(a)).json()["linked"])
        owner = f"92{time.time_ns() % 10**10:010d}"
        svc.handle_payload(msg(owner, f"LINK {code}"), background=False)
        self.assertTrue(self.client.get("/api/whatsapp/status", headers=self.h(a)).json()["linked"])
        self.assertFalse(self.client.get("/api/whatsapp/status", headers=self.h(b)).json()["linked"])
        self.client.delete("/api/whatsapp/link", headers=self.h(b))  # B's unlink only touches B's row
        self.assertTrue(self.client.get("/api/whatsapp/status", headers=self.h(a)).json()["linked"])


class DeletionCoversJourney(_Iso):
    def test_delete_user_removes_journey_rows(self):
        a = self.subscribed("isodel")
        aid = a["user"]["id"]
        container.journey_service_factory().notify(aid, "iso", "test", "bye", f"{aid}:del", push=False)
        container.journey_service_factory().set_checklist_item(aid, "documents_ready", True)
        DB.delete_user(aid)
        self.assertIsNone(DB._fetchone(f"SELECT id FROM journey_notifications WHERE user_id = {DB.ph}", (aid,)))
        self.assertIsNone(DB._fetchone(f"SELECT user_id FROM journey_checklist WHERE user_id = {DB.ph}", (aid,)))


if __name__ == "__main__":
    unittest.main()


class CacheClearKeepsRevocationsTests(unittest.TestCase):
    def test_invalidate_all_keeps_revoked_tokens(self):
        from cache_service import CacheService
        c = CacheService()
        c.set("auth:revoked:iso-jti", 1, ttl_seconds=60)
        c.set("chat_answer:someone:abc", {"x": 1}, ttl_seconds=60)
        c.invalidate_all()
        self.assertIsNotNone(c.get("auth:revoked:iso-jti"), "a logged-out token must stay revoked")
        self.assertIsNone(c.get("chat_answer:someone:abc"))


class OrchestratorSessionFallbackTests(unittest.TestCase):
    def test_no_session_id_does_not_reuse_previous_callers_context(self):
        from orchestrator import Orchestrator
        orch = Orchestrator.__new__(Orchestrator)
        orch._current_session_id = "user-a"
        orch._conv_context = {"last_shortlist": ["private to A"]}
        orch.memory_store = None
        # Stop right after session selection so the test needs no data stores.
        with mock.patch.object(Orchestrator, "_route", side_effect=RuntimeError("stop")):
            with self.assertRaises(RuntimeError):
                orch.answer("hello")
        self.assertEqual(orch._current_session_id, "default_session")
        self.assertEqual(orch._conv_context, {})
