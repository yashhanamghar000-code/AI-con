"""
Tests for UI separation backend contracts, structured chatbot answer format,
and elimination of hardcoded profile/cutoff defaults.
"""
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from scripts.api_server import app
from admiro_backend.api.routes.college_routes import search_colleges as route_search_colleges, compare_colleges, get_college_details
from admiro_backend.api.routes.onboarding_routes import get_student_profile
from admiro_backend.api.routes.chat_routes import send_chat_message
from admiro_backend.api.schemas.chat_schemas import ChatRequest
from admiro_backend.container import container
from admiro_backend.core.security import Principal


class TestUISeparationAndChatFormat(unittest.TestCase):
    def test_01_onboarding_profile_has_no_hardcoded_fake_scores(self):
        uid = f"fresh_student_{int(time.time() * 1000)}"
        # Profiles are tenant-scoped: the caller must be the owner.
        data = get_student_profile(user_id=uid, principal=Principal(user_id=uid), onboarding_service=container.onboarding_service)
        self.assertTrue(data.get("is_new_profile"))
        self.assertEqual(data.get("personal_info"), {})
        self.assertEqual(data.get("marks_info"), {})
        self.assertFalse(data.get("is_confirmed"))

    def test_02_college_search_detail_and_compare_endpoints(self):
        s_data = route_search_colleges(
            branch="Computer",
            category="OPEN",
            min_percentile=None,
            max_percentile=None,
            location="Pune",
            percentile=94.5,
            query=None,
            limit=10,
            cutoff_service=container.cutoff_service,
            resolver_service=container.resolver_service,
        )
        self.assertTrue(s_data["success"])
        self.assertGreater(len(s_data["results"]), 0)
        first = s_data["results"][0]
        self.assertIn("institute_code", first)
        self.assertIn("choice_code", first)
        self.assertIn("tier", first)

        d_resp = get_college_details("06006", category="OBC", percentile=94.5, cutoff_service=container.cutoff_service)
        d_data = d_resp["college"]
        self.assertEqual(d_data["institute_code"], "06006")
        self.assertGreater(len(d_data["branches"]), 0)
        self.assertIn("concession_data", d_data)

        c_data = compare_colleges(codes="06006,06271", category="OPEN", branch="Computer", percentile=94.5, cutoff_service=container.cutoff_service)
        self.assertEqual(len(c_data["results"]), 2)

    def test_03_chat_returns_structured_answer_for_multi_college_and_single_college(self):
        d1 = send_chat_message(
            ChatRequest(query="Suggest Computer Engineering colleges in Pune for 94.5 percentile OPEN", user_id="test_fmt_user"),
            principal=Principal(user_id="test_fmt_user"),  # route is subscription-gated; identity without stored profile
            chat_service=container.chat_service,
        )
        self.assertTrue(d1["success"])
        self.assertIn("structured_answer", d1)
        sa1 = d1["structured_answer"]
        self.assertEqual(sa1["format_version"], "2.0")
        self.assertIsNotNone(sa1["tier_summary"])
        self.assertGreater(sa1["tier_summary"]["total"], 0)
        self.assertGreater(len(sa1["follow_ups"]), 0)
        self.assertTrue(d1["offer_pdf"])

        d2 = send_chat_message(
            ChatRequest(query="What is the Computer Engineering cutoff for COEP Pune?", user_id="test_fmt_user"),
            principal=Principal(user_id="test_fmt_user"),  # route is subscription-gated; identity without stored profile
            chat_service=container.chat_service,
        )
        self.assertTrue(d2["success"])
        self.assertIn("structured_answer", d2)
        sa2 = d2["structured_answer"]
        self.assertIn("COEP", sa2["title"])
        self.assertGreater(len(sa2["sections"]), 0)

    def test_04_fastapi_routes_registered(self):
        paths = set(app.openapi()["paths"].keys())
        self.assertIn("/api/colleges/search", paths)
        self.assertIn("/api/colleges/compare", paths)
        self.assertIn("/api/colleges/{institute_code}", paths)
        self.assertIn("/api/chat", paths)
        self.assertIn("/api/onboarding/save", paths)
        self.assertIn("/api/auth/login", paths)


if __name__ == "__main__":
    unittest.main()
