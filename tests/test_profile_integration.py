"""Server-side profile: validated explicit updates, isolation between users, guests have no profile."""
import sys
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from admiro_backend.container import container  # noqa: E402
from admiro_backend.services.profile.profile_service import (  # noqa: E402
    ProfileUpdateError, apply_update, extract_update, missing_fields)


class Extraction(unittest.TestCase):
    def test_explicit_update(self):
        self.assertEqual(extract_update("My percentile is now 85"), {"percentile": 85.0})
        self.assertEqual(extract_update("change my percentile to 91.5"), {"percentile": 91.5})
        self.assertEqual(extract_update("my category is obc"), {"category": "OBC"})

    def test_hypothetical_is_not_an_update(self):
        self.assertEqual(extract_update("What if my percentile is 95?"), {})
        self.assertEqual(extract_update("which colleges can I get if my percentile was 90"), {})

    def test_invalid_values_rejected(self):
        with self.assertRaises(ProfileUpdateError):
            extract_update("my percentile is 150")
        with self.assertRaises(ProfileUpdateError):
            extract_update("my category is banana")

    def test_apply_does_not_mutate_and_missing_fields(self):
        base = {"marks_info": {}}
        new = apply_update(base, {"percentile": 80.0})
        self.assertEqual(base, {"marks_info": {}})
        self.assertEqual(missing_fields(base), ["percentile", "category"])
        self.assertEqual(missing_fields(new), ["category"])


class Persistence(unittest.TestCase):
    def _user(self):
        uid = f"u-{uuid.uuid4().hex[:10]}"
        container.db_manager.create_user(uid, "Test", f"{uid}@example.test", "x" * 64)
        container.profile_repo.upsert(uid, {"user_id": uid, "marks_info": {"mht_cet_percentile": 70.0},
                                            "academic_info": {"category": "OPEN"}})
        return uid

    def test_chat_update_persists_for_that_user_only(self):
        a, b = self._user(), self._user()
        out = container.chat_service.answer_query("My percentile is now 85", user_id="ignored",
                                                  claims={"sub": a}, session_id="s1")
        self.assertIn("Profile updated", out["message"])
        self.assertEqual(container.profile_repo.get_by_user_id(a)["marks_info"]["mht_cet_percentile"], 85.0)
        self.assertEqual(container.profile_repo.get_by_user_id(b)["marks_info"]["mht_cet_percentile"], 70.0)

    def test_client_user_id_is_not_trusted(self):
        a, b = self._user(), self._user()
        container.chat_service.answer_query("My percentile is now 99", user_id=b, claims={"sub": a})
        self.assertEqual(container.profile_repo.get_by_user_id(b)["marks_info"]["mht_cet_percentile"], 70.0)

    def test_guest_cannot_update_profile(self):
        a = self._user()
        out = container.chat_service.answer_query("My percentile is now 99", user_id=a, session_id="g")
        self.assertNotIn("Profile updated", out["message"])
        self.assertEqual(container.profile_repo.get_by_user_id(a)["marks_info"]["mht_cet_percentile"], 70.0)

    def test_invalid_update_leaves_profile_untouched(self):
        a = self._user()
        out = container.chat_service.answer_query("My percentile is 250", user_id=a, claims={"sub": a})
        self.assertIn("did not change", out["message"])
        self.assertEqual(container.profile_repo.get_by_user_id(a)["marks_info"]["mht_cet_percentile"], 70.0)

    def test_known_profile_feeds_context_without_asking(self):
        a = self._user()
        out = container.chat_service.answer_query("Can I get computer engineering at PICT?", user_id=a,
                                                  claims={"sub": a}, session_id="s2")
        self.assertNotIn("What percentile", out["message"])


if __name__ == "__main__":
    unittest.main()
