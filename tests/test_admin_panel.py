# -*- coding: utf-8 -*-
"""
Super admin panel: admin login, lockout, two-step codes, permissions, user management (suspend / ban / logout /
delete), feature switches, maintenance mode, announcements, chat feedback, audit log and the admin team.
Fully offline (TestClient). Every test puts the app settings back, so other tests are not affected.
"""

import sys
import time
import unittest
import uuid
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
from admiro_backend.services.admin import totp  # noqa: E402
from admiro_backend.services.auth.hasher import Pbkdf2PasswordHasher  # noqa: E402

PANEL = "/api/admin/panel"
SUPER_PASSWORD = "SuperPass2026x"


def _reset_app_settings():
    repo = container.app_config.repo
    repo.set_setting("features", {}, "test-reset")
    repo.set_setting("maintenance", {"enabled": False}, "test-reset")
    repo.set_setting("app_version", {}, "test-reset")
    for a in repo.list_announcements():
        if a.get("created_by", "").startswith("adm_"):
            repo.delete_announcement(a["id"])
    container.app_config.invalidate()


class AdminPanelBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(api.app)
        cls.username = f"admin_{uuid.uuid4().hex[:8]}@example.in"
        cls.patches = [
            mock.patch.object(settings, "ADMIN_EMAIL", cls.username),
            mock.patch.object(settings, "ADMIN_PASSWORD", ""),
            mock.patch.object(settings, "ADMIN_PASSWORD_HASH", Pbkdf2PasswordHasher(1000).hash_password(SUPER_PASSWORD)),
            mock.patch.object(settings, "ADMIN_TEAM_ENABLED", True),  # these tests also cover the optional team logins
            mock.patch.object(settings, "ADMIN_REQUIRE_2FA", False),
            mock.patch.object(settings, "SUBSCRIPTION_REQUIRED", False),
        ]
        for p in cls.patches:
            p.start()

    @classmethod
    def tearDownClass(cls):
        for p in cls.patches:
            p.stop()

    def tearDown(self):
        _reset_app_settings()

    def login(self, username=None, password=SUPER_PASSWORD):
        r = self.client.post(f"{PANEL}/auth/login", json={"username": username or self.username, "password": password})
        self.assertEqual(r.status_code, 200, r.text)
        return {"Authorization": f"Bearer {r.json()['token']}"}

    def register(self, name="Test Student"):
        email = f"{uuid.uuid4().hex[:10]}@example.in"
        r = self.client.post("/api/auth/register", json={"name": name, "email": email, "password": "Passw0rd123",
                                                         "consent": True})
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        return body, {"Authorization": f"Bearer {body['access_token']}"}


class TestAdminLogin(AdminPanelBase):
    def test_wrong_password_and_unknown_user_look_the_same(self):
        a = self.client.post(f"{PANEL}/auth/login", json={"username": self.username, "password": "nope12345"})
        b = self.client.post(f"{PANEL}/auth/login", json={"username": "no_such_admin", "password": "nope12345"})
        self.assertEqual(a.status_code, 401)
        self.assertEqual(b.status_code, 401)
        self.assertEqual(a.json()["detail"], b.json()["detail"])

    def test_super_admin_created_from_environment_and_password_never_returned(self):
        r = self.client.post(f"{PANEL}/auth/login", json={"username": self.username, "password": SUPER_PASSWORD})
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual(body["admin"]["role"], "super")
        self.assertNotIn("password_hash", str(body))
        self.assertNotIn(SUPER_PASSWORD, str(body))

    def test_lockout_after_too_many_wrong_passwords(self):
        h = self.login()
        r = self.client.post(f"{PANEL}/team", headers=h, json={"username": f"lock_{uuid.uuid4().hex[:6]}",
                                                               "role": "viewer", "password": "ViewerPass123"})
        name = r.json()["admin"]["username"]
        for _ in range(settings.ADMIN_MAX_FAILED_LOGINS):
            self.client.post(f"{PANEL}/auth/login", json={"username": name, "password": "wrongpass1"})
        locked = self.client.post(f"{PANEL}/auth/login", json={"username": name, "password": "ViewerPass123"})
        self.assertEqual(locked.status_code, 401)
        self.assertIn("locked", locked.json()["detail"])

    def test_admin_token_is_not_a_user_token_and_user_token_is_not_an_admin_token(self):
        h = self.login()
        self.assertEqual(self.client.get("/api/auth/me", headers=h).status_code, 401)
        _, uh = self.register()
        self.assertEqual(self.client.get(f"{PANEL}/me", headers=uh).status_code, 401)
        self.assertEqual(self.client.get(f"{PANEL}/overview").status_code, 401)

    def test_logout_ends_admin_session(self):
        h = self.login()
        self.assertEqual(self.client.post(f"{PANEL}/auth/logout", headers=h).status_code, 200)
        self.assertEqual(self.client.get(f"{PANEL}/me", headers=h).status_code, 401)

    def test_admin_password_cannot_be_changed_in_the_panel(self):
        h = self.login()
        r = self.client.post(f"{PANEL}/me/password", headers=h,
                             json={"current_password": SUPER_PASSWORD, "new_password": "AnotherPass2027"})
        self.assertEqual(r.status_code, 403)
        self.assertIn("ADMIN_PASSWORD", r.json()["detail"])

    def test_change_password_ends_old_sessions(self):
        h = self.login()
        r = self.client.post(f"{PANEL}/team", headers=h, json={"username": f"pw_{uuid.uuid4().hex[:6]}",
                                                               "role": "viewer", "password": "ViewerPass123"})
        name = r.json()["admin"]["username"]
        vh = self.login(name, "ViewerPass123")
        weak = self.client.post(f"{PANEL}/me/password", headers=vh,
                                json={"current_password": "ViewerPass123", "new_password": "short1"})
        self.assertEqual(weak.status_code, 400)
        ok = self.client.post(f"{PANEL}/me/password", headers=vh,
                              json={"current_password": "ViewerPass123", "new_password": "NewViewerPass456"})
        self.assertEqual(ok.status_code, 200, ok.text)
        self.assertEqual(self.client.get(f"{PANEL}/me", headers=vh).status_code, 401, "old session must end")
        self.assertEqual(self.client.get(f"{PANEL}/me", headers={"Authorization": f"Bearer {ok.json()['token']}"}).status_code, 200)


class TestTwoStepLogin(AdminPanelBase):
    def test_totp_matches_rfc_6238_vectors(self):
        secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"  # base32 of "12345678901234567890"
        self.assertEqual(totp.code_at(secret, 59), "287082")
        self.assertEqual(totp.code_at(secret, 1111111109), "081804")
        self.assertIsNotNone(totp.verify(secret, totp.code_at(secret)))
        self.assertIsNone(totp.verify(secret, "000000" if totp.code_at(secret) != "000000" else "111111"))

    def test_setup_enable_and_login_with_code(self):
        h = self.login()
        r = self.client.post(f"{PANEL}/team", headers=h, json={"username": f"tf_{uuid.uuid4().hex[:6]}",
                                                               "role": "support", "password": "SupportPass123"})
        name = r.json()["admin"]["username"]
        sh = self.login(name, "SupportPass123")
        setup = self.client.post(f"{PANEL}/me/2fa/setup", headers=sh).json()
        self.assertTrue(setup["otpauth_url"].startswith("otpauth://totp/"))
        bad = self.client.post(f"{PANEL}/me/2fa/enable", headers=sh, json={"code": "123456"})
        self.assertEqual(bad.status_code, 400)
        code = totp.code_at(setup["secret"])
        ok = self.client.post(f"{PANEL}/me/2fa/enable", headers=sh, json={"code": code})
        self.assertEqual(ok.status_code, 200, ok.text)

        first = self.client.post(f"{PANEL}/auth/login", json={"username": name, "password": "SupportPass123"}).json()
        self.assertTrue(first["two_factor_required"])
        self.assertNotIn("token", first)
        wrong = self.client.post(f"{PANEL}/auth/2fa", json={"mfa_token": first["mfa_token"], "code": "000001"})
        self.assertEqual(wrong.status_code, 401)
        # The code used to enable 2FA cannot be replayed; the next time step's code works.
        nxt = totp.code_at(setup["secret"], time.time() + 30)
        done = self.client.post(f"{PANEL}/auth/2fa", json={"mfa_token": first["mfa_token"], "code": nxt})
        self.assertEqual(done.status_code, 200, done.text)
        self.assertIn("token", done.json())
        replay = self.client.post(f"{PANEL}/auth/2fa", json={"mfa_token": first["mfa_token"], "code": nxt})
        self.assertEqual(replay.status_code, 401)

    def test_required_two_step_blocks_panel_until_set_up(self):
        with mock.patch.object(settings, "ADMIN_REQUIRE_2FA", True):
            h = self.login()
            me = self.client.get(f"{PANEL}/me", headers=h)
            self.assertEqual(me.status_code, 200)
            if not me.json()["admin"]["two_factor"]:
                self.assertTrue(me.json()["two_factor_setup_required"])
                self.assertEqual(self.client.get(f"{PANEL}/overview", headers=h).status_code, 403)


class TestPermissions(AdminPanelBase):
    def test_team_roles_limit_what_admins_can_do(self):
        h = self.login()
        r = self.client.post(f"{PANEL}/team", headers=h, json={"username": f"view_{uuid.uuid4().hex[:6]}",
                                                               "role": "viewer", "password": "ViewerPass123"})
        self.assertEqual(r.status_code, 200, r.text)
        vh = self.login(r.json()["admin"]["username"], "ViewerPass123")
        self.assertEqual(self.client.get(f"{PANEL}/overview", headers=vh).status_code, 200)
        self.assertEqual(self.client.get(f"{PANEL}/users", headers=vh).status_code, 200)
        self.assertEqual(self.client.put(f"{PANEL}/maintenance", headers=vh, json={"enabled": True}).status_code, 403)
        self.assertEqual(self.client.get(f"{PANEL}/team", headers=vh).status_code, 403)
        self.assertEqual(self.client.get(f"{PANEL}/audit", headers=vh).status_code, 403)

    def test_super_admin_cannot_be_changed_or_created_from_team_page(self):
        h = self.login()
        team = self.client.get(f"{PANEL}/team", headers=h).json()["admins"]
        sup = next(a for a in team if a["username"] == self.username)
        r = self.client.patch(f"{PANEL}/team/{sup['id']}", headers=h, json={"status": "disabled"})
        self.assertEqual(r.status_code, 403)
        r = self.client.post(f"{PANEL}/team", headers=h, json={"username": "another_super", "role": "super",
                                                               "password": "AnotherPass123"})
        self.assertEqual(r.status_code, 422)

    def test_disabling_a_team_member_ends_their_session(self):
        h = self.login()
        r = self.client.post(f"{PANEL}/team", headers=h, json={"username": f"dis_{uuid.uuid4().hex[:6]}",
                                                               "role": "content", "password": "ContentPass123"})
        member = r.json()["admin"]
        ch = self.login(member["username"], "ContentPass123")
        self.client.patch(f"{PANEL}/team/{member['id']}", headers=h, json={"status": "disabled"})
        self.assertEqual(self.client.get(f"{PANEL}/me", headers=ch).status_code, 401)
        again = self.client.post(f"{PANEL}/auth/login", json={"username": member["username"], "password": "ContentPass123"})
        self.assertEqual(again.status_code, 401)


class TestUserManagement(AdminPanelBase):
    def test_search_and_detail(self):
        h = self.login()
        body, _ = self.register("Searchable Person")
        uid, email = body["user"]["id"], body["user"]["email"]
        found = self.client.get(f"{PANEL}/users", headers=h, params={"q": email[:8]}).json()
        self.assertIn(uid, [u["id"] for u in found["users"]])
        detail = self.client.get(f"{PANEL}/users/{uid}", headers=h).json()
        self.assertEqual(detail["user"]["email"], email)
        self.assertNotIn("password_hash", str(detail))
        self.assertIn("activity", detail)

    def test_suspend_blocks_at_once_and_unsuspend_restores(self):
        h = self.login()
        body, uh = self.register()
        uid, email = body["user"]["id"], body["user"]["email"]
        self.assertEqual(self.client.get("/api/auth/me", headers=uh).status_code, 200)
        no_reason = self.client.post(f"{PANEL}/users/{uid}/status", headers=h, json={"status": "suspended"})
        self.assertEqual(no_reason.status_code, 400)
        r = self.client.post(f"{PANEL}/users/{uid}/status", headers=h,
                             json={"status": "suspended", "reason": "spam messages"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.client.get("/api/auth/me", headers=uh).status_code, 401, "old token must stop working")
        login = self.client.post("/api/auth/login", json={"email": email, "password": "Passw0rd123"})
        self.assertEqual(login.status_code, 401)
        self.assertIn("suspended", login.json()["detail"])
        refresh = self.client.post("/api/auth/refresh", json={"refresh_token": body["refresh_token"]})
        self.assertEqual(refresh.status_code, 401)
        self.client.post(f"{PANEL}/users/{uid}/status", headers=h, json={"status": "active"})
        time.sleep(1.1)  # new tokens must be issued after the cut-off second
        login = self.client.post("/api/auth/login", json={"email": email, "password": "Passw0rd123"})
        self.assertEqual(login.status_code, 200, login.text)
        nh = {"Authorization": f"Bearer {login.json()['access_token']}"}
        self.assertEqual(self.client.get("/api/auth/me", headers=nh).status_code, 200)

    def test_ban_and_force_logout(self):
        h = self.login()
        body, uh = self.register()
        uid = body["user"]["id"]
        self.client.post(f"{PANEL}/users/{uid}/logout", headers=h)
        self.assertEqual(self.client.get("/api/auth/me", headers=uh).status_code, 401)
        self.client.post(f"{PANEL}/users/{uid}/status", headers=h, json={"status": "banned", "reason": "fraud"})
        login = self.client.post("/api/auth/login", json={"email": body["user"]["email"], "password": "Passw0rd123"})
        self.assertEqual(login.status_code, 401)
        self.assertIn("closed", login.json()["detail"])

    def test_delete_needs_exact_email(self):
        h = self.login()
        body, _ = self.register()
        uid, email = body["user"]["id"], body["user"]["email"]
        self.assertEqual(self.client.post(f"{PANEL}/users/{uid}/delete", headers=h,
                                          json={"confirm_email": "wrong@example.in"}).status_code, 400)
        self.assertEqual(self.client.post(f"{PANEL}/users/{uid}/delete", headers=h,
                                          json={"confirm_email": email}).status_code, 200)
        self.assertEqual(self.client.get(f"{PANEL}/users/{uid}", headers=h).status_code, 404)

    def test_reading_chats_needs_a_reason_and_is_audited(self):
        h = self.login()
        body, _ = self.register()
        uid = body["user"]["id"]
        self.assertEqual(self.client.post(f"{PANEL}/users/{uid}/chats", headers=h, json={"reason": "x"}).status_code, 400)
        ok = self.client.post(f"{PANEL}/users/{uid}/chats", headers=h,
                              json={"reason": "student reported a wrong cutoff answer"})
        self.assertEqual(ok.status_code, 200, ok.text)
        audit = self.client.get(f"{PANEL}/audit", headers=h, params={"event": "admin_chat_viewed"}).json()
        self.assertTrue(any(uid in (e["detail"] or "") for e in audit["events"]))

    def test_grant_plan_and_role_change(self):
        h = self.login()
        body, _ = self.register()
        uid = body["user"]["id"]
        g = self.client.post(f"{PANEL}/users/{uid}/subscription", headers=h, json={"plan_id": "monthly", "days": 7})
        self.assertEqual(g.status_code, 200, g.text)
        self.assertTrue(g.json()["subscription"]["active"])
        r = self.client.post(f"{PANEL}/users/{uid}/role", headers=h, json={"role": "counselor"})
        self.assertEqual(r.json()["user"]["role"], "counselor")


class TestAppControls(AdminPanelBase):
    def test_feature_switch_blocks_api_per_app_and_shows_in_config(self):
        h = self.login()
        r = self.client.put(f"{PANEL}/features", headers=h, json={"changes": {"simulator": {"app": False}}})
        self.assertEqual(r.status_code, 200, r.text)
        _, uh = self.register()
        app_h = {**uh, "X-Admiro-Client": "app"}
        web_h = {**uh, "X-Admiro-Client": "web"}
        blocked = self.client.post("/api/admission/simulate", headers=app_h, json={})
        self.assertEqual(blocked.status_code, 403)
        self.assertEqual(blocked.json()["error"]["code"], "feature_disabled")
        self.assertNotEqual(self.client.post("/api/admission/simulate", headers=web_h, json={}).status_code, 403)
        self.assertFalse(self.client.get("/api/config", headers={"X-Admiro-Client": "app"}).json()["features"]["simulator"])
        self.assertTrue(self.client.get("/api/config", headers={"X-Admiro-Client": "web"}).json()["features"]["simulator"])
        bad = self.client.put(f"{PANEL}/features", headers=h, json={"changes": {"teleport": {"web": False}}})
        self.assertEqual(bad.status_code, 400)

    def test_signups_switch(self):
        h = self.login()
        self.client.put(f"{PANEL}/features", headers=h, json={"changes": {"signups": {"web": False, "app": False}}})
        r = self.client.post("/api/auth/register", json={"name": "X", "email": f"{uuid.uuid4().hex[:8]}@example.in",
                                                         "password": "Passw0rd123", "consent": True})
        self.assertEqual(r.status_code, 403)

    def test_chat_switch_keeps_history_working(self):
        h = self.login()
        self.client.put(f"{PANEL}/features", headers=h, json={"changes": {"chat": {"web": False, "app": False}}})
        body, uh = self.register()
        self.assertEqual(self.client.post("/api/chat", headers=uh, json={"query": "COEP cutoff"}).status_code, 403)
        self.assertNotEqual(self.client.get(f"/api/chat/history/{body['user']['id']}", headers=uh).status_code, 403)

    def test_maintenance_mode_stops_app_but_not_admin_or_health(self):
        h = self.login()
        _, uh = self.register()
        r = self.client.put(f"{PANEL}/maintenance", headers=h,
                            json={"enabled": True, "message": {"en": "Back at 6 pm.", "mr": "संध्याकाळी 6 वाजता परत."}})
        self.assertEqual(r.status_code, 200, r.text)
        down = self.client.get("/api/journey/events", headers=uh)
        self.assertEqual(down.status_code, 503)
        self.assertEqual(down.json()["error"]["code"], "maintenance")
        self.assertEqual(down.json()["detail"], "Back at 6 pm.")
        mr = self.client.get("/api/journey/events", headers={**uh, "Accept-Language": "mr"})
        self.assertEqual(mr.json()["detail"], "संध्याकाळी 6 वाजता परत.")
        self.assertEqual(self.client.get("/api/health").status_code, 200)
        cfg = self.client.get("/api/config").json()
        self.assertTrue(cfg["maintenance"]["enabled"])
        self.assertEqual(self.client.get(f"{PANEL}/overview", headers=h).status_code, 200)
        self.client.put(f"{PANEL}/maintenance", headers=h, json={"enabled": False})
        self.assertNotEqual(self.client.get("/api/journey/events", headers=uh).status_code, 503)
        audit = self.client.get(f"{PANEL}/audit", headers=h, params={"prefix": "admin_maintenance"}).json()
        self.assertGreaterEqual(audit["total"], 2)

    def test_min_app_version_marks_update_required(self):
        h = self.login()
        self.client.put(f"{PANEL}/app-version", headers=h, json={"min_version": "2.4.0"})
        old = self.client.get("/api/config", headers={"X-Admiro-Client": "app", "X-Admiro-App-Version": "2.3.9"}).json()
        new = self.client.get("/api/config", headers={"X-Admiro-Client": "app", "X-Admiro-App-Version": "2.10.0"}).json()
        self.assertTrue(old["app_version"]["update_required"])
        self.assertFalse(new["app_version"]["update_required"])

    def test_announcements(self):
        h = self.login()
        missing = self.client.post(f"{PANEL}/announcements", headers=h, json={"title": {"mr": "x"}, "body": {"mr": "y"}})
        self.assertEqual(missing.status_code, 400)
        r = self.client.post(f"{PANEL}/announcements", headers=h, json={
            "title": {"en": "CAP round 2 results are out", "hi": "CAP राउंड 2 नतीजे आ गए"},
            "body": {"en": "Check your allotment today."}, "level": "info", "audience": "app"})
        self.assertEqual(r.status_code, 200, r.text)
        ann_id = r.json()["announcement"]["id"]
        app_cfg = self.client.get("/api/config", headers={"X-Admiro-Client": "app"}).json()
        web_cfg = self.client.get("/api/config", headers={"X-Admiro-Client": "web"}).json()
        self.assertIn(ann_id, [a["id"] for a in app_cfg["announcements"]])
        self.assertNotIn(ann_id, [a["id"] for a in web_cfg["announcements"]])
        self.client.post(f"{PANEL}/announcements/{ann_id}/active", headers=h, json={"active": False})
        app_cfg = self.client.get("/api/config", headers={"X-Admiro-Client": "app"}).json()
        self.assertNotIn(ann_id, [a["id"] for a in app_cfg["announcements"]])


class TestInsights(AdminPanelBase):
    def test_feedback_reaches_quality_page_with_pii_removed(self):
        h = self.login()
        _, uh = self.register()
        r = self.client.post("/api/feedback", headers=uh, json={
            "rating": -1, "query": "PICT cutoff? my phone is 9876543210", "answer": "Wrong year shown.",
            "comment": "showed 2023", "language": "en"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.client.post("/api/feedback", json={"rating": 1}).status_code, 401)
        q = self.client.get(f"{PANEL}/quality", headers=h).json()
        mine = [f for f in q["bad_answers"] if f["answer"] == "Wrong year shown."]
        self.assertTrue(mine)
        self.assertNotIn("9876543210", mine[0]["query"])
        self.assertIn("test_set", q)

    def test_overview_and_data_status(self):
        h = self.login()
        o = self.client.get(f"{PANEL}/overview", headers=h).json()
        for key in ("users_total", "signups_per_day", "questions_per_day", "latency", "system", "tool_usage"):
            self.assertIn(key, o)
        d = self.client.get(f"{PANEL}/data", headers=h).json()
        self.assertTrue(d["cutoff_years"], "cutoff data years are listed")
        self.assertIn("files", d)

    def test_admin_actions_are_in_audit_log(self):
        h = self.login()
        self.client.put(f"{PANEL}/features", headers=h, json={"changes": {"voice": {"web": False}}})
        audit = self.client.get(f"{PANEL}/audit", headers=h, params={"event": "admin_features_changed"}).json()
        self.assertTrue(any("voice" in (e["detail"] or "") for e in audit["events"]))


if __name__ == "__main__":
    unittest.main()


class TestEnvironmentOnlyAdmin(unittest.TestCase):
    """Only ADMIN_EMAIL + ADMIN_PASSWORD(_HASH) from the environment can act as administrator."""

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(api.app)

    def env(self, email, password="", pw_hash="", team=False):
        return [mock.patch.object(settings, "ADMIN_EMAIL", email), mock.patch.object(settings, "ADMIN_PASSWORD", password),
                mock.patch.object(settings, "ADMIN_PASSWORD_HASH", pw_hash),
                mock.patch.object(settings, "ADMIN_TEAM_ENABLED", team), mock.patch.object(settings, "ADMIN_REQUIRE_2FA", False),
                mock.patch.object(settings, "SUBSCRIPTION_REQUIRED", False)]

    def run_with(self, patches, fn):
        for p in patches:
            p.start()
        try:
            return fn()
        finally:
            for p in reversed(patches):
                p.stop()

    def login(self, email, password):
        return self.client.post(f"{PANEL}/auth/login", json={"username": email, "password": password})

    def student(self, role=None):
        email = f"{uuid.uuid4().hex[:10]}@example.in"
        r = self.client.post("/api/auth/register", json={"name": "S", "email": email, "password": "Passw0rd123", "consent": True})
        body = r.json()
        if role:
            container.db_manager.set_user_role(body["user"]["id"], role)
            body = self.client.post("/api/auth/login", json={"email": email, "password": "Passw0rd123"}).json()
        return body, {"Authorization": f"Bearer {body['access_token']}"}

    def test_configured_plain_password_works_and_wrong_ones_fail(self):
        email = f"admin_{uuid.uuid4().hex[:6]}@example.in"

        def check():
            ok = self.login(email, "EnvPass2026abc")
            self.assertEqual(ok.status_code, 200, ok.text)
            self.assertEqual(ok.json()["admin"]["username"], email)
            self.assertNotIn("EnvPass2026abc", ok.text)
            self.assertEqual(self.login(email.upper(), "EnvPass2026abc").status_code, 200, "email is case-insensitive")
            self.assertEqual(self.login(email, "EnvPass2026abX").status_code, 401)
            self.assertEqual(self.login("someone@example.in", "EnvPass2026abc").status_code, 401)
            self.assertEqual(self.login("", "EnvPass2026abc").status_code, 422)
        self.run_with(self.env(email, password="EnvPass2026abc"), check)

    def test_changing_the_environment_changes_the_login_and_ends_sessions(self):
        email = f"admin_{uuid.uuid4().hex[:6]}@example.in"
        token = self.run_with(self.env(email, password="FirstPass2026a"), lambda: self.login(email, "FirstPass2026a").json()["token"])
        h = {"Authorization": f"Bearer {token}"}
        new_email = f"boss_{uuid.uuid4().hex[:6]}@example.in"

        def check():
            self.assertEqual(self.client.get(f"{PANEL}/me", headers=h).status_code, 401, "old session ends")
            self.assertEqual(self.login(email, "FirstPass2026a").status_code, 401, "old email/password no longer work")
            self.assertEqual(self.login(new_email, "SecondPass2026b").status_code, 200)
        self.run_with(self.env(new_email, password="SecondPass2026b"), check)

    def test_no_environment_means_no_admin_login(self):
        email = f"admin_{uuid.uuid4().hex[:6]}@example.in"
        self.run_with(self.env(email, password="ThirdPass2026c"), lambda: self.login(email, "ThirdPass2026c"))

        def check():
            self.assertEqual(self.login(email, "ThirdPass2026c").status_code, 401)
        self.run_with(self.env("", password=""), check)

    def test_weak_or_non_hash_environment_values_are_refused(self):
        email = f"admin_{uuid.uuid4().hex[:6]}@example.in"
        self.run_with(self.env(email, password="short"), lambda: self.assertEqual(self.login(email, "short").status_code, 401))
        self.run_with(self.env(email, pw_hash="not-a-hash"),
                      lambda: self.assertEqual(self.login(email, "not-a-hash").status_code, 401))

    def test_team_logins_are_off_unless_enabled(self):
        email = f"admin_{uuid.uuid4().hex[:6]}@example.in"
        hashed = Pbkdf2PasswordHasher(1000).hash_password("TeamBoss2026x")

        def make_member():
            h = {"Authorization": f"Bearer {self.login(email, 'TeamBoss2026x').json()['token']}"}
            r = self.client.post(f"{PANEL}/team", headers=h, json={"username": f"t_{uuid.uuid4().hex[:6]}", "role": "viewer",
                                                                   "password": "ViewerPass123"})
            self.assertEqual(r.status_code, 200, r.text)
            return r.json()["admin"]["username"], h
        name, _ = self.run_with(self.env(email, pw_hash=hashed, team=True), make_member)

        def check():
            self.assertEqual(self.login(name, "ViewerPass123").status_code, 401, "team login refused when disabled")
            h = {"Authorization": f"Bearer {self.login(email, 'TeamBoss2026x').json()['token']}"}
            r = self.client.post(f"{PANEL}/team", headers=h, json={"username": "t_new", "role": "viewer", "password": "ViewerPass123"})
            self.assertEqual(r.status_code, 403)
        self.run_with(self.env(email, pw_hash=hashed), check)

    def test_student_accounts_never_get_admin_access(self):
        email = f"admin_{uuid.uuid4().hex[:6]}@example.in"

        def check():
            # Registering with the admin email gives a normal student account, nothing more.
            r = self.client.post("/api/auth/register", json={"name": "Fake", "email": email, "password": "EnvPass2026abc",
                                                             "consent": True})
            self.assertEqual(r.json()["user"]["role"], "student")
            fake = {"Authorization": f"Bearer {r.json()['access_token']}"}
            # An old "admin" role in the database, or ADMIN_USER_IDS, grants nothing.
            _, old_admin = self.student(role="admin")
            body, plain = self.student()
            with mock.patch.object(settings, "ADMIN_USER_IDS", [body["user"]["id"]]):
                listed = self.client.post("/api/auth/login", json={"email": body["user"]["email"], "password": "Passw0rd123"})
                self.assertEqual(listed.json()["user"]["role"], "student")
            for h in (fake, old_admin, plain, {}):
                self.assertIn(self.client.get("/api/admin/stats", headers=h).status_code, (401, 403))
                self.assertEqual(self.client.get(f"{PANEL}/overview", headers=h).status_code, 401)
                self.assertIn(self.client.post(f"/api/admin/users/{body['user']['id']}/role", headers=h,
                                               json={"role": "counselor"}).status_code, (401, 403))
                self.assertIn(self.client.get(f"/api/chat/history/{body['user']['id']}", headers=h).status_code,
                              (200, 401, 403) if h is plain else (401, 403))
            # Nobody can be given the admin role any more, not even by the real admin.
            ah = {"Authorization": f"Bearer {self.login(email, 'EnvPass2026abc').json()['token']}"}
            self.assertEqual(self.client.post(f"{PANEL}/users/{body['user']['id']}/role", headers=ah,
                                              json={"role": "admin"}).status_code, 422)
            self.assertEqual(self.client.post(f"/api/admin/users/{body['user']['id']}/role", headers=ah,
                                              json={"role": "admin"}).status_code, 422)
            # A forged token with role=admin is rejected (wrong signature).
            forged = r.json()["access_token"].rsplit(".", 1)[0] + ".AAAA"
            self.assertEqual(self.client.get("/api/admin/stats", headers={"Authorization": f"Bearer {forged}"}).status_code, 401)
        self.run_with(self.env(email, password="EnvPass2026abc"), check)

    def test_admin_session_works_on_the_older_admin_api(self):
        email = f"admin_{uuid.uuid4().hex[:6]}@example.in"

        def check():
            h = {"Authorization": f"Bearer {self.login(email, 'EnvPass2026abc').json()['token']}"}
            self.assertEqual(self.client.get("/api/admin/stats", headers=h).status_code, 200)
            body, _ = self.student()
            r = self.client.post(f"/api/admin/users/{body['user']['id']}/role", headers=h, json={"role": "counselor"})
            self.assertEqual(r.status_code, 200, r.text)
        self.run_with(self.env(email, password="EnvPass2026abc"), check)

    def test_two_step_setup_token_cannot_use_admin_api(self):
        email = f"admin_{uuid.uuid4().hex[:6]}@example.in"

        def check():
            with mock.patch.object(settings, "ADMIN_REQUIRE_2FA", True):
                r = self.login(email, "EnvPass2026abc")
                self.assertTrue(r.json().get("two_factor_setup_required"))
                h = {"Authorization": f"Bearer {r.json()['token']}"}
                self.assertEqual(self.client.get("/api/admin/stats", headers=h).status_code, 401)
        self.run_with(self.env(email, password="EnvPass2026abc"), check)
