"""College entity resolution through the orchestrator: aliases, typos, ambiguity, follow-ups."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts", ROOT / "scripts" / "agents"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from cutoff_agent import CutoffAgent  # noqa: E402
from orchestrator import Orchestrator  # noqa: E402


class EntityResolutionChat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.orch = Orchestrator(cutoff_agent=CutoffAgent(str(ROOT / "cutoffs" / "phase3_final_staging")),
                                college_info_agent=None)
        cls.er = cls.orch.entity_resolver

    def test_entity_resolver_built(self):
        self.assertIsNotNone(self.er)

    def test_coep_abbreviation(self):
        r = self.er.resolve("Tell me about COEP")
        self.assertEqual(r.status, "resolved")
        self.assertIn("COEP", r.institute_name)

    def test_misspelled_name(self):
        r = self.er.resolve("pikt")
        self.assertEqual((r.status, r.institute_code), ("resolved", "06271"))

    def test_partial_name_with_city(self):
        self.assertEqual(self.er.resolve("vjit mumbai").institute_code, "03012")

    def test_ambiguous_asks_clarification(self):
        r = self.er.resolve("D.Y. Patil")
        self.assertEqual(r.status, "needs_clarification")
        self.assertGreaterEqual(len(r.candidates), 2)
        self.assertTrue(r.question)

    def test_similar_names_not_merged(self):
        a = self.er.resolve("VIT Pune").institute_code
        b = self.er.resolve("VIIT").institute_code
        self.assertNotEqual(a, b)

    def test_comparison_resolves_both(self):
        codes = {r.institute_code for r in self.er.resolve_all("Compare PCCOE and VIIT")}
        self.assertEqual(len(codes), 2)

    def test_generic_query_not_forced_to_a_college(self):
        self.assertEqual(self.er.resolve("best colleges in Pune").status, "not_found")

    def test_chat_returns_clarification_for_ambiguous(self):
        out = self.orch.answer("What are the placements at D.Y. Patil?", session_id="t-amb")
        self.assertEqual(out["status"], "needs_clarification")
        self.assertTrue(out["candidates"])

    def test_chat_follow_up_uses_pinned_college(self):
        self.orch.answer("Tell me about COEP", session_id="t-follow")
        pinned = self.orch._active_institute.get("t-follow")
        self.assertIsNotNone(pinned)
        out = self.orch.answer("what about its cutoff?", session_id="t-follow")
        self.assertNotEqual(out.get("status"), "needs_clarification")

    def test_pin_is_per_session(self):
        self.orch.answer("Tell me about COEP", session_id="user-a")
        self.assertIsNone(self.orch._active_institute.get("user-b"))


if __name__ == "__main__":
    unittest.main()
