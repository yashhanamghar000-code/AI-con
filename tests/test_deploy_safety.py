# -*- coding: utf-8 -*-
"""Fail-closed environment defaults and server-side admin bootstrap."""
import os
import sys
import unittest
import uuid
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
for _p in (str(ROOT), str(ROOT / "scripts"), str(ROOT / "scripts" / "agents")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from admiro_backend.config.settings import Settings  # noqa: E402

STRONG = "x" * 40


def _settings(**env):
    base = {k: v for k, v in os.environ.items() if k not in ("ENVIRONMENT", "JWT_SECRET", "ALLOW_DEMO_TOKENS",
                                                             "DOCS_ENABLED", "CORS_ORIGINS", "CORS_ORIGIN_REGEX")}
    base.update(env)
    with mock.patch.dict(os.environ, base, clear=True):
        return Settings()


class EnvironmentFailClosedTests(unittest.TestCase):
    def test_unset_environment_is_production(self):
        s = _settings(JWT_SECRET=STRONG)
        self.assertEqual(s.ENVIRONMENT, "production")
        self.assertTrue(s.is_production)
        self.assertFalse(s.ALLOW_DEMO_TOKENS)
        self.assertFalse(s.DOCS_ENABLED)
        self.assertEqual(s.CORS_ORIGINS, [])
        self.assertIsNone(s.CORS_ORIGIN_REGEX)

    def test_unset_environment_requires_jwt_secret(self):
        with self.assertRaises(RuntimeError):
            _settings()

    def test_unknown_environment_values_are_strict(self):
        for env in ("prod", "Production ", "live", "stage"):
            s = _settings(ENVIRONMENT=env, JWT_SECRET=STRONG, ALLOW_DEMO_TOKENS="true")
            self.assertTrue(s.is_production, env)
            self.assertFalse(s.ALLOW_DEMO_TOKENS, env)

    def test_development_must_be_explicit(self):
        s = _settings(ENVIRONMENT="development")
        self.assertFalse(s.is_production)
        self.assertTrue(s.ALLOW_DEMO_TOKENS)


class AdminBootstrapTests(unittest.TestCase):
    def test_no_student_account_can_become_admin(self):
        from admiro_backend.config.settings import settings
        from admiro_backend.container import container
        auth = container.auth_service
        email = f"boot_{uuid.uuid4().hex[:8]}@example.com"
        with mock.patch.object(settings, "ADMIN_EMAILS", [email]):
            user, _ = auth.register_with_tokens("Boot", email, "Passw0rd123")
        self.assertEqual(user["role"], "student")

        with mock.patch.object(settings, "ADMIN_USER_IDS", [user["id"]]):
            self.assertEqual(auth.login_with_tokens(email, "Passw0rd123")[0]["role"], "student")

        import manage_roles
        self.assertNotIn("admin", manage_roles.ROLES)
        self.assertEqual(manage_roles._set_role(email, "counselor"), 0)
        self.assertEqual(auth.login_with_tokens(email, "Passw0rd123")[0]["role"], "counselor")
        container.db_manager.set_user_role(user["id"], "admin")  # an old admin role left in the database
        self.assertEqual(auth.login_with_tokens(email, "Passw0rd123")[0]["role"], "student")
        self.assertEqual(manage_roles._set_role(email, "student"), 0)
        self.assertEqual(manage_roles._set_role("nobody_" + email, "counselor"), 1)


if __name__ == "__main__":
    unittest.main()
