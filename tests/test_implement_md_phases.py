"""
Regression tests for the original implementation plan, Phases 1-6:
- Percentile correction in follow-up ("Why am I getting colleges of 99.50 when I filled my percentile as 80?")
- Category raw vs normalized preservation ("80.00 percentile OPEN" -> category="OPEN", normalized="GOPENS")
- Context persistence across branch/category follow-ups
- Centralized CacheService versioning, stats, and invalidation
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from scripts.agents.cutoff_agent import CutoffAgent
from scripts.college_discovery import StructuredCollegeDiscoveryService
from scripts.agents.orchestrator import Orchestrator
from scripts.cache_service import CacheService


class TestImplementMdPhases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cutoff_agent = CutoffAgent(cutoffs_dir=os.path.join("cutoffs", "phase3_final_staging"))
        cls.discovery_service = StructuredCollegeDiscoveryService(cls.cutoff_agent)

    def _new_orchestrator(self):
        orch = Orchestrator(cutoff_agent=self.cutoff_agent)
        orch.discovery_service = self.discovery_service
        return orch

    def test_1_percentile_correction_followup(self):
        orch = self._new_orchestrator()
        r1 = orch.answer("Recommend 20 Computer Engineering colleges in Pune for 99.50 percentile GOPENS")
        self.assertEqual(r1["parsed_student_profile"]["percentile"], 99.5)

        r2 = orch.answer("Why am I getting colleges of 99.50 when I filled my percentile as 80?")
        self.assertNotEqual(r2.get("status"), "needs_clarification")
        self.assertEqual(r2["parsed_student_profile"]["percentile"], 80.0)
        self.assertEqual(r2["parsed_student_profile"]["location"], "Pune")
        self.assertEqual(r2["parsed_student_profile"]["preferred_branches"], ["Computer Engineering"])

    def test_2_open_category_preserved_alongside_gopens(self):
        orch = self._new_orchestrator()
        r = orch.answer("Suggest 20 Mechanical Engineering colleges in Pune for 80.00 percentile OPEN")
        prof = r["parsed_student_profile"]
        self.assertEqual(prof["percentile"], 80.0)
        self.assertEqual(prof["category"], "OPEN")
        self.assertEqual(prof["normalized_seat_code"], "GOPENS")
        self.assertEqual(prof["preferred_branches"], ["Mechanical Engineering"])
        self.assertIn("OPEN", r["message"])

    def test_3_cache_service_versioning_and_invalidation(self):
        cs = CacheService()
        cs.cache_cutoff("06006", "Computer Engineering", "GOPENS", {"cutoff": 99.9})
        stats = cs.get_stats()
        self.assertIn("cache_version", stats)
        self.assertGreaterEqual(stats["memory_entries"], 1)
        cs.invalidate_all()
        self.assertEqual(cs.get_stats()["memory_entries"], 0)


if __name__ == "__main__":
    unittest.main()
