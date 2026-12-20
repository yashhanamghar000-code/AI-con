# -*- coding: utf-8 -*-
"""
Google sign-in: ID token checks (signature, audience, issuer, expiry, verified email), sign-up, sign-in,
safe linking to an existing password account, suspended accounts, and deleting a Google-only account.
Offline: tokens are signed with a local RSA key that stands in for Google's published keys.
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

import jwt  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import rsa  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import scripts.api_server as api  # noqa: E402
from admiro_backend.config.settings import settings  # noqa: E402
from admiro_backend.container import container  # noqa: E402
from admiro_backend.services.auth.google_auth import GoogleTokenVerifier  # noqa: E402

WEB_ID = "test-web-client.apps.googleusercontent.com"
GOOGLE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class _Key:
    def __init__(self, key):
        self.key = key


class FakeJwks:
    """Plays Google's key endpoint: knows only GOOGLE_KEY ("kid" = google-1)."""

    def get_signing_key_from_jwt(self, token):
        kid = jwt.get_unverified_header(token).get("kid")
        if kid != "google-1":
            raise jwt.PyJWKClientError("Unable to find a signing key that matches")
        return _Key(GOOGLE_KEY.public_key())


def google_token(sub=None, email=None, aud=WEB_ID, iss="https://accounts.google.com", verified=True,
                 exp_in=600, key=GOOGLE_KEY, kid="google-1", name="Asha Patil"):
    now = int(time.time())
    claims = {"iss": iss, "aud": aud, "sub": sub or str(uuid.uuid4().int)[:21], "email": email or
              f"{uuid.uuid4().hex[:10]}@gmail.com", "email_verified": verified, "name": name,
              "iat": now, "exp": now + exp_in}
    return jwt.encode(claims, key, algorithm="RS256", headers={"kid": kid}), claims


class TestGoogleLogin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(api.app)
        cls.patches = [
            mock.patch.object(settings, "GOOGLE_WEB_CLIENT_ID", WEB_ID),
            mock.patch.object(settings, "SUBSCRIPTION_REQUIRED", False),
            mock.patch.object(GoogleTokenVerifier, "jwks_client", new=property(lambda self: FakeJwks())),
        ]
        for p in cls.patches:
            p.start()

    @classmethod
    def tearDownClass(cls):
        for p in cls.patches:
            p.stop()

    def google(self, token, **extra):
        return self.client.post("/api/auth/google", json={"id_token": token, **extra})

    def test_new_user_needs_consent_then_signs_up_and_signs_in(self):
        token, claims = google_token()
        self.assertEqual(self.google(token).status_code, 400, "consent is needed for a new account")
        r = self.google(token, consent=True)
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertTrue(body["created"])
        self.assertEqual(body["user"]["email"], claims["email"])
        self.assertEqual(body["user"]["auth_provider"], "google")
        me = self.client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
        self.assertEqual(me.status_code, 200)
        token2, _ = google_token(sub=claims["sub"], email=claims["email"])
        again = self.google(token2)
        self.assertEqual(again.status_code, 200, again.text)
        self.assertFalse(again.json()["created"])
        self.assertEqual(again.json()["user"]["id"], body["user"]["id"])

    def test_google_only_account_cannot_log_in_with_a_password(self):
        token, claims = google_token()
        self.google(token, consent=True)
        for pw in ("", "!google$", "Passw0rd123"):
            r = self.client.post("/api/auth/login", json={"email": claims["email"], "password": pw or "x"})
            self.assertEqual(r.status_code, 401)
        self.assertIn("Google", r.json()["detail"])

    def test_rejects_bad_tokens(self):
        cases = {
            "wrong audience": google_token(aud="someone-else.apps.googleusercontent.com")[0],
            "wrong issuer": google_token(iss="https://evil.example.com")[0],
            "expired": google_token(exp_in=-120)[0],
            "unverified email": google_token(verified=False)[0],
            "not signed by Google": google_token(key=OTHER_KEY)[0],
            "unknown key id": google_token(kid="nope")[0],
            "garbage": "not.a.token-at-all-but-long-enough",
        }
        for label, token in cases.items():
            with self.subTest(label):
                r = self.google(token, consent=True)
                self.assertEqual(r.status_code, 401, f"{label}: {r.text}")

    def test_existing_password_account_needs_password_to_link(self):
        email = f"{uuid.uuid4().hex[:10]}@gmail.com"
        reg = self.client.post("/api/auth/register", json={"name": "Rahul", "email": email, "password": "Passw0rd123",
                                                           "consent": True}).json()
        token, _ = google_token(email=email)
        r = self.google(token, consent=True)
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["error"]["code"], "google_link_required")
        wrong = self.google(token, consent=True, password="WrongPass999")
        self.assertEqual(wrong.status_code, 401)
        ok = self.google(token, consent=True, password="Passw0rd123")
        self.assertEqual(ok.status_code, 200, ok.text)
        self.assertEqual(ok.json()["user"]["id"], reg["user"]["id"])
        self.assertEqual(ok.json()["user"]["auth_provider"], "both")
        # Both ways keep working.
        self.assertEqual(self.client.post("/api/auth/login", json={"email": email, "password": "Passw0rd123"}).status_code, 200)

    def test_email_linked_to_another_google_account_is_refused(self):
        token, claims = google_token()
        self.google(token, consent=True)
        other, _ = google_token(email=claims["email"])  # same email, different Google account id
        r = self.google(other, consent=True)
        self.assertEqual(r.status_code, 409)

    def test_suspended_user_cannot_sign_in_with_google(self):
        token, claims = google_token()
        uid = self.google(token, consent=True).json()["user"]["id"]
        container.db_manager.set_user_status(uid, "suspended", "test")
        token2, _ = google_token(sub=claims["sub"], email=claims["email"])
        r = self.google(token2)
        self.assertEqual(r.status_code, 401)
        self.assertIn("suspended", r.json()["detail"])

    def test_google_only_account_deletes_with_fresh_google_confirmation(self):
        token, claims = google_token()
        body = self.google(token, consent=True).json()
        h = {"Authorization": f"Bearer {body['access_token']}"}
        self.assertEqual(self.client.request("DELETE", "/api/auth/me", headers=h, json={"password": ""}).status_code, 401)
        other, _ = google_token()
        self.assertEqual(self.client.request("DELETE", "/api/auth/me", headers=h,
                                             json={"google_id_token": other}).status_code, 401)
        fresh, _ = google_token(sub=claims["sub"], email=claims["email"])
        ok = self.client.request("DELETE", "/api/auth/me", headers=h, json={"google_id_token": fresh})
        self.assertEqual(ok.status_code, 200, ok.text)
        self.assertIsNone(container.db_manager.get_user_by_google_sub(claims["sub"]))

    def test_not_configured_and_switched_off(self):
        with mock.patch.object(settings, "GOOGLE_WEB_CLIENT_ID", ""):
            r = self.google(google_token()[0], consent=True)
            self.assertEqual(r.status_code, 503)
            self.assertFalse(self.client.get("/api/config").json()["google"]["enabled"])
        self.assertTrue(self.client.get("/api/config").json()["google"]["enabled"])
        self.assertEqual(self.client.get("/api/config").json()["google"]["web_client_id"], WEB_ID)
        container.app_config.set_features({"google_login": {"web": False, "app": False}}, "test")
        try:
            r = self.google(google_token()[0], consent=True)
            self.assertEqual(r.status_code, 403)
            self.assertFalse(self.client.get("/api/config").json()["google"]["enabled"])
        finally:
            container.app_config.repo.set_setting("features", {}, "test-reset")
            container.app_config.invalidate()


if __name__ == "__main__":
    unittest.main()
