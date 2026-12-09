"""Intent routing and grounded answers: guidance, placements, admission chances, no invented facts."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts", ROOT / "scripts" / "agents"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from cutoff_agent import CutoffAgent  # noqa: E402
from orchestrator import Orchestrator  # noqa: E402
from query_router import AdmissionGuidance, route  # noqa: E402


class Router(unittest.TestCase):
    def test_intents(self):
        cases = {
            "How does the CAP process work?": "admission_guidance",
            "What documents are required?": "admission_guidance",
            "How to fill the option form": "admission_guidance",
            "Compare PCCOE and VIIT": "comparison",
            "Placements at COEP": "placement",
            "Is there a hostel at PICT?": "college_info",
            "Can I get CSE at COEP with 94 percentile": "admission_chance",
            "what is the cutoff for pict": "cutoff",
        }
        for q, want in cases.items():
            self.assertEqual(route(q).intent, want, q)

    def test_guidance_has_source_and_no_dates(self):
        g = AdmissionGuidance().lookup("how to fill the option form")
        self.assertIn("cetcell.mahacet.org", g["source_url"])
        self.assertIsNone(re.search(r"\b(20\d\d|January|February|March|April|May|June|July|August|September|October|November|December)\b", g["answer"]))


class Chat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.orch = Orchestrator(cutoff_agent=CutoffAgent(str(ROOT / "cutoffs" / "phase3_final_staging")), college_info_agent=None)

    def test_cap_guidance_answered_without_college(self):
        out = self.orch.answer("Explain the CAP process", session_id="g1")
        self.assertEqual(out["intent"], "admission_guidance")
        self.assertTrue(out["sources"])

    def test_placement_is_grounded_with_source_and_year(self):
        out = self.orch.answer("What are the placements at PICT?", session_id="g2")
        self.assertEqual(out["status"], "answered")
        self.assertIn("source", out["message"])
        self.assertIn("Placement year", out["message"])

    def test_admission_chance_uses_model_and_label(self):
        out = self.orch.answer("Can I get computer engineering at PICT with 94 percentile GOPENS", session_id="g3")
        self.assertIn(out["status"], ("answered",))
        self.assertIn("Not an Official CAP Cutoff", out["message"])

    def test_admission_chance_asks_for_missing_percentile(self):
        out = self.orch.answer("Can I get computer engineering at PICT", session_id="g4")
        self.assertEqual(out["status"], "needs_clarification")

    def test_unknown_placement_not_invented(self):
        from agents import orchestrator as _  # noqa: F401
        res = self.orch._grounded_answer("placement", "placements", "Nowhere College", "00000", None, {})
        self.assertEqual(res["status"], "unavailable")
        self.assertNotRegex(res["message"], r"\d+(\.\d+)? LPA")


class Comparison(unittest.TestCase):
    def test_no_fabricated_placement_defaults(self):
        from college_comparison_service import CollegeComparisonService  # noqa: E402
        svc = CollegeComparisonService.__new__(CollegeComparisonService)
        r = svc._get_college_placements("00000")
        self.assertEqual(r["status"], "unavailable")
        self.assertIsNone(r["median_ctc"])


if __name__ == "__main__":
    unittest.main()
