# -*- coding: utf-8 -*-
"""Test helper: log in as the one administrator (ADMIN_EMAIL + ADMIN_PASSWORD from the environment)."""

import uuid
from unittest import mock

from admiro_backend.config.settings import settings


def admin_headers(testcase, client) -> dict:
    """Bearer headers for an admin-panel session. Settings are restored when the test ends."""
    email = f"admin_{uuid.uuid4().hex[:8]}@example.in"
    password = f"TestAdmin{uuid.uuid4().hex[:8]}9"
    for name, value in (("ADMIN_EMAIL", email), ("ADMIN_PASSWORD", password), ("ADMIN_PASSWORD_HASH", ""),
                        ("ADMIN_REQUIRE_2FA", False)):
        patcher = mock.patch.object(settings, name, value)
        patcher.start()
        testcase.addCleanup(patcher.stop)
    r = client.post("/api/admin/panel/auth/login", json={"username": email, "password": password})
    testcase.assertEqual(r.status_code, 200, r.text)
    return {"Authorization": f"Bearer {r.json()['token']}"}
