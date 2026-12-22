# -*- coding: utf-8 -*-
"""
Production-hardening tests: authentication, authorization (tenancy + RBAC),
rate limiting, transport security, error envelopes, observability, DPDP
endpoints, caching and DB migrations. Runs fully offline via TestClient.
"""

import hashlib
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
from admiro_backend.core.exceptions import AuthenticationError  # noqa: E402
from admiro_backend.services.auth.hasher import Pbkdf2PasswordHasher  # noqa: E402
from scripts.cache_service import CacheService  # noqa: E402


def _email(tag: str) -> str:
    return f"{tag}_{time.time_ns()}@example.com"


class _Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._rl = mock.patch.object(settings, "RATE_LIMIT_ENABLED", False)
        cls._rl.start()
        cls.client = TestClient(api.app)

    @classmethod
    def tearDownClass(cls):
        cls._rl.stop()

    def register(self, tag="user", password="Passw0rd123", **extra):
        r = self.client.post("/api/auth/register",
                             json={"name": tag.title(), "email": _email(tag), "password": password, **extra})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    @staticmethod
    def bearer(token):
        return {"Authorization": f"Bearer {token}"}


class TestPasswordHashing(unittest.TestCase):
    def test_salted_hash_format_and_uniqueness(self):
        h = Pbkdf2PasswordHasher(iterations=1000)
        a, b = h.hash_password("Secret123"), h.hash_password("Secret123")
        self.assertTrue(a.startswith("pbkdf2_sha256$1000$"))
        self.assertNotEqual(a, b, "same password must produce different hashes (random salt)")
        self.assertTrue(h.verify_password("Secret123", a))
        self.assertFalse(h.verify_password("Wrong123", a))
        self.assertFalse(h.needs_rehash(a))

    def test_legacy_hashes_verify_and_need_rehash(self):
        h = Pbkdf2PasswordHasher()
        legacy_sha = hashlib.sha256(b"Secret123").hexdigest()
        legacy_pbkdf2 = hashlib.pbkdf2_hmac("sha256", b"Secret123", b"admiro_education_salt_2026", 100_000).hex()
        for legacy in (legacy_sha, legacy_pbkdf2):
            self.assertTrue(h.verify_password("Secret123", legacy))
            self.assertFalse(h.verify_password("nope", legacy))
            self.assertTrue(h.needs_rehash(legacy))


class TestTokens(_Base):
    def test_refresh_token_cannot_be_used_as_access_token(self):
        data = self.register("typ")
        r = self.client.get("/api/auth/me", headers=self.bearer(data["refresh_token"]))
        self.assertEqual(r.status_code, 401)

    def test_refresh_rotation_and_reuse_detection(self):
        data = self.register("rot")
        r1 = self.client.post("/api/auth/refresh", json={"refresh_token": data["refresh_token"]})
        self.assertEqual(r1.status_code, 200)
        self.assertNotEqual(r1.json()["refresh_token"], data["refresh_token"])
        r2 = self.client.post("/api/auth/refresh", json={"refresh_token": data["refresh_token"]})
        self.assertEqual(r2.status_code, 401)

    def test_logout_revokes_access_token(self):
        data = self.register("logout")
        h = self.bearer(data["token"])
        self.assertEqual(self.client.get("/api/auth/me", headers=h).status_code, 200)
        self.client.post("/api/auth/logout", headers=h, json={"refresh_token": data["refresh_token"]})
        self.assertEqual(self.client.get("/api/auth/me", headers=h).status_code, 401)
        r = self.client.post("/api/auth/refresh", json={"refresh_token": data["refresh_token"]})
        self.assertEqual(r.status_code, 401)

    def test_demo_tokens_rejected_when_disabled(self):
        with mock.patch.object(settings, "ALLOW_DEMO_TOKENS", False):
            with self.assertRaises(AuthenticationError):
                container.token_provider.decode_token("admiro_token_anyone")

    def test_login_upgrades_legacy_hash(self):
        email = _email("legacy")
        uid = f"user_legacy_{time.time_ns()}"
        container.db_manager.create_user(uid, "Legacy", email, hashlib.sha256(b"OldPass123").hexdigest())
        r = self.client.post("/api/auth/login", json={"email": email, "password": "OldPass123"})
        self.assertEqual(r.status_code, 200, r.text)
        stored = container.db_manager.get_user_by_id(uid)["password_hash"]
        self.assertTrue(stored.startswith("pbkdf2_sha256$"))


class TestTenantIsolation(_Base):
    @staticmethod
    def subscribe(*users):
        # Product endpoints are subscription-gated (402); tenant isolation is tested for paying users.
        for u in users:
            container.subscription_service.grant(u["user"]["id"], "monthly", granted_by="test")

    def test_profile_and_history_require_owner(self):
        a, b = self.register("alice"), self.register("bob")
        self.subscribe(a, b)
        a_id = a["user"]["id"]
        save = self.client.post("/api/onboarding/save", headers=self.bearer(a["token"]),
                                json={"user_id": b["user"]["id"], "personal_info": {"fullName": "Alice"}})
        self.assertEqual(save.status_code, 200)
        self.assertEqual(save.json()["user_id"], a_id, "writes must bind to the token's user, not the body")

        self.assertEqual(self.client.get(f"/api/onboarding/profile/{a_id}").status_code, 401)
        self.assertEqual(self.client.get(f"/api/onboarding/profile/{a_id}", headers=self.bearer(b["token"])).status_code, 403)
        own = self.client.get(f"/api/onboarding/profile/{a_id}", headers=self.bearer(a["token"]))
        self.assertEqual(own.json()["personal_info"]["fullName"], "Alice")

        self.assertEqual(self.client.get(f"/api/chat/history/{a_id}").status_code, 401)
        self.assertEqual(self.client.get(f"/api/chat/history/{a_id}", headers=self.bearer(b["token"])).status_code, 403)

    def test_guest_endpoints_are_locked(self):
        # No anonymous access to product data any more: login + subscription are required.
        self.assertEqual(self.client.get("/api/onboarding/profile/guest").status_code, 401)
        r = self.client.post("/api/onboarding/save", json={"user_id": "guest", "current_step": 2})
        self.assertEqual(r.status_code, 401)
        self.assertEqual(self.client.get("/api/chat/history/guest").status_code, 401)

    def test_invalid_token_is_rejected_not_downgraded(self):
        r = self.client.get("/api/onboarding/profile/guest", headers=self.bearer("garbage.token.value"))
        self.assertEqual(r.status_code, 401)

    def test_pdf_reports_use_unguessable_ids(self):
        owner, other = self.register("pdfowner"), self.register("pdfother")
        self.subscribe(owner, other)
        self.assertEqual(self.client.get("/api/chat/pdf/abcdefghijklmnopqrstuvwx").status_code, 401)
        self.assertEqual(self.client.get("/api/chat/pdf/user_demo", headers=self.bearer(owner["token"])).status_code, 404)
        container.chat_service.cache.set("report:abcdefghijklmnopqrstuvwx", {
            "owner": owner["user"]["id"], "query": "Test", "user_context": {},
            "shortlist": [{"institute_code": "06006", "institute_name": "COEP", "branch": "Computer Engineering",
                           "closing_percentile": 99.5, "tier": "reach"}],
        }, ttl_seconds=60)
        self.assertEqual(self.client.get("/api/chat/pdf/abcdefghijklmnopqrstuvwx",
                                         headers=self.bearer(other["token"])).status_code, 404,
                         "reports are bound to the user they were issued to")
        r = self.client.get("/api/chat/pdf/abcdefghijklmnopqrstuvwx", headers=self.bearer(owner["token"]))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers["content-type"], "application/pdf")


class TestRBAC(_Base):
    def test_admin_routes_require_admin_role(self):
        user = self.register("student")
        self.assertEqual(self.client.get("/api/admin/stats").status_code, 401)
        self.assertEqual(self.client.get("/api/admin/stats", headers=self.bearer(user["token"])).status_code, 403)

        email = _email("admin")
        # Registering an address listed in ADMIN_EMAILS must NOT grant admin (email ownership is unverified).
        with mock.patch.object(settings, "ADMIN_EMAILS", [email]):
            r = self.client.post("/api/auth/register", json={"name": "Admin", "email": email, "password": "Adm1nPass99"})
            self.assertEqual(r.json()["user"]["role"], "student")
            self.assertEqual(self.client.get("/api/admin/stats", headers=self.bearer(r.json()["token"])).status_code, 403)
        admin_id = r.json()["user"]["id"]
        with mock.patch.object(settings, "ADMIN_USER_IDS", [admin_id]):
            r = self.client.post("/api/auth/login", json={"email": email, "password": "Adm1nPass99"})
            self.assertEqual(r.json()["user"]["role"], "student", "ADMIN_USER_IDS grants nothing")
            self.assertEqual(self.client.get("/api/admin/stats", headers=self.bearer(r.json()["token"])).status_code, 403)
        # Only the admin login from the environment (ADMIN_EMAIL + ADMIN_PASSWORD) reaches admin routes.
        from tests.admin_login import admin_headers
        if True:
            h = admin_headers(self, self.client)
            stats = self.client.get("/api/admin/stats", headers=h)
            self.assertEqual(stats.status_code, 200)
            self.assertGreaterEqual(stats.json()["schema_version"], 3)
            role = self.client.post(f"/api/admin/users/{user['user']['id']}/role", headers=h, json={"role": "counselor"})
            self.assertEqual(role.status_code, 200)
            # role change bumps token_version -> old refresh token is invalid
            rr = self.client.post("/api/auth/refresh", json={"refresh_token": user["refresh_token"]})
            self.assertEqual(rr.status_code, 401)


class TestAccountLifecycle(_Base):
    def test_password_reset_flow(self):
        data = self.register("reset")
        email = data["user"]["email"]
        r = self.client.post("/api/auth/password/forgot", json={"email": email})
        token = r.json()["debug_reset_token"]
        unknown = self.client.post("/api/auth/password/forgot", json={"email": _email("ghost")})
        self.assertEqual(unknown.status_code, 200, "must not reveal whether an account exists")

        ok = self.client.post("/api/auth/password/reset", json={"token": token, "new_password": "BrandNew123"})
        self.assertEqual(ok.status_code, 200, ok.text)
        again = self.client.post("/api/auth/password/reset", json={"token": token, "new_password": "Another123"})
        self.assertEqual(again.status_code, 401, "reset tokens are single-use")

        self.assertEqual(self.client.post("/api/auth/login", json={"email": email, "password": "Passw0rd123"}).status_code, 401)
        self.assertEqual(self.client.post("/api/auth/login", json={"email": email, "password": "BrandNew123"}).status_code, 200)
        self.assertEqual(self.client.post("/api/auth/refresh", json={"refresh_token": data["refresh_token"]}).status_code, 401)

    def test_export_and_delete_account(self):
        data = self.register("dpdp")
        h, uid = self.bearer(data["token"]), data["user"]["id"]
        export = self.client.get("/api/auth/me/export", headers=h).json()["data"]
        self.assertEqual(export["user"]["id"], uid)
        self.assertNotIn("password_hash", export["user"])

        bad = self.client.request("DELETE", "/api/auth/me", headers=h, json={"password": "wrong"})
        self.assertEqual(bad.status_code, 401)
        ok = self.client.request("DELETE", "/api/auth/me", headers=h, json={"password": "Passw0rd123"})
        self.assertEqual(ok.status_code, 200)
        self.assertIsNone(container.db_manager.get_user_by_id(uid))

    def test_registration_validation(self):
        weak = self.client.post("/api/auth/register", json={"name": "W", "email": _email("w"), "password": "short"})
        self.assertEqual(weak.status_code, 400)
        bad_email = self.client.post("/api/auth/register", json={"name": "W", "email": "not-an-email", "password": "Passw0rd123"})
        self.assertEqual(bad_email.status_code, 422)
        self.assertEqual(bad_email.json()["error"]["code"], "validation_error")
        no_consent = self.client.post("/api/auth/register", json={"name": "W", "email": _email("c"), "password": "Passw0rd123", "consent": False})
        self.assertEqual(no_consent.status_code, 400)


class TestTransportAndObservability(_Base):
    def test_security_headers_and_request_id(self):
        r = self.client.get("/api/health", headers={"X-Request-ID": "trace-12345678"})
        self.assertEqual(r.headers["x-request-id"], "trace-12345678")
        self.assertEqual(r.headers["x-content-type-options"], "nosniff")
        self.assertEqual(r.headers["x-frame-options"], "DENY")
        self.assertIn("frame-ancestors 'none'", r.headers["content-security-policy"])
        self.assertEqual(r.headers["cache-control"], "no-store")

    def test_error_envelope(self):
        r = self.client.get("/api/does-not-exist")
        body = r.json()
        self.assertEqual(r.status_code, 404)
        self.assertFalse(body["success"])
        self.assertEqual(body["error"]["code"], "not_found")
        self.assertTrue(body["error"]["request_id"])
        self.assertIn("detail", body, "legacy `detail` field kept for existing clients")

    def test_api_v1_alias(self):
        self.assertEqual(self.client.get("/api/v1/health").json()["status"], "healthy")

    def test_body_size_limit(self):
        r = self.client.post("/api/chat", content=b"x" * (settings.MAX_REQUEST_BYTES + 1),
                             headers={"content-type": "application/json"})
        self.assertEqual(r.status_code, 413)

    def test_readiness_and_metrics(self):
        ready = self.client.get("/api/ready")
        self.assertEqual(ready.status_code, 200)
        self.assertTrue(ready.json()["checks"]["database"])
        m = self.client.get("/metrics")
        self.assertEqual(m.status_code, 200)
        self.assertIn("admiro_http_requests_total", m.text)
        self.assertIn("admiro_http_request_duration_seconds_bucket", m.text)

    def test_metrics_token(self):
        with mock.patch.object(settings, "METRICS_TOKEN", "s3cret"):
            self.assertEqual(self.client.get("/metrics").status_code, 401)
            self.assertEqual(self.client.get("/metrics", headers=self.bearer("s3cret")).status_code, 200)


class TestRateLimiting(unittest.TestCase):
    def test_auth_endpoint_rate_limited(self):
        client = TestClient(api.app)
        with mock.patch.object(settings, "RATE_LIMIT_ENABLED", True), \
                mock.patch.object(settings, "RATE_LIMIT_AUTH_PER_MIN", 3):
            # Unique client IP per run keeps the window isolated from other tests.
            ip = f"10.99.{time.time_ns() % 250}.{time.time_ns() % 199}"
            with mock.patch("admiro_backend.core.middleware.client_ip", return_value=ip):
                codes = [client.post("/api/auth/login", json={"email": "x@y.com", "password": "nope"}).status_code
                         for _ in range(5)]
                self.assertEqual(codes[:3], [401, 401, 401])
                self.assertEqual(codes[3], 429)
                r = client.post("/api/auth/login", json={"email": "x@y.com", "password": "nope"})
                self.assertIn("retry-after", r.headers)
                self.assertEqual(r.json()["error"]["code"], "rate_limited")


class TestCacheService(unittest.TestCase):
    def test_incr_and_prefix_invalidation(self):
        cs = CacheService()
        self.assertEqual(cs.incr("rl:test", 60), 1)
        self.assertEqual(cs.incr("rl:test", 60), 2)
        cs.set("report:a", 1)
        cs.set("report:b", 2)
        cs.set("other:c", 3)
        self.assertEqual(cs.invalidate_prefix("report:"), 2)
        self.assertIsNone(cs.get("report:a"))
        self.assertEqual(cs.get("other:c"), 3)
        stats = cs.get_stats()
        self.assertIn("hit_ratio", stats)


class TestMigrations(unittest.TestCase):
    def test_migrations_idempotent(self):
        db = container.db_manager
        before = db.schema_version()
        db.init_db()
        self.assertEqual(db.schema_version(), before)
        self.assertGreaterEqual(before, 3)
        user = db.get_user_by_email("nobody@nowhere.invalid")
        self.assertIsNone(user)


if __name__ == "__main__":
    unittest.main()
