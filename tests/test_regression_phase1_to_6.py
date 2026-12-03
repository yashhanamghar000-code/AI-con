"""
Comprehensive regression test suite for Phases 1-6 architectural upgrade:
1. Candidate discovery discovers top institutes (COEP, VJTI, SPIT, PICT) without premature cutoff filtering.
2. Stratification produces a balanced portfolio across Reach, Target, and Safety tiers.
3. Summary matrix table exists in the orchestrator output message.
4. Correct code comment mapping for VIT Pune (06273) and Cummins (06276).
"""
import unittest
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from scripts.agents.cutoff_agent import CutoffAgent
from scripts.college_discovery import StructuredCollegeDiscoveryService, PUNE_SPECIAL_CODES
from scripts.agents.orchestrator import Orchestrator


class TestArchitecturalUpgradePhases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cutoffs_dir = os.path.join("cutoffs", "phase3_final_staging")
        cls.cutoff_agent = CutoffAgent(cutoffs_dir=cls.cutoffs_dir)
        cls.discovery_service = StructuredCollegeDiscoveryService(cls.cutoff_agent)
        cls.orchestrator = Orchestrator(cutoff_agent=cls.cutoff_agent)
        cls.orchestrator.discovery_service = cls.discovery_service

    def test_pune_special_codes_vit_cummins_mapping(self):
        self.assertIn("06273", PUNE_SPECIAL_CODES)
        self.assertIn("06276", PUNE_SPECIAL_CODES)

    def test_no_premature_cutoff_filtering_in_discovery(self):
        res = self.discovery_service.discover_colleges(
            location="maharashtra",
            preferred_branches=["Computer Engineering"],
            category="GOPENS",
            percentile=93.0,
            requested_unique_colleges=20
        )
        colleges = res["colleges"]
        codes = [c.institute_code for c in colleges]
        
        # Verify that top tier aspirational/reach colleges are NOT pruned out
        self.assertIn("03012", codes, "VJTI Mumbai should be present in candidate pool")
        self.assertIn("06006", codes, "COEP Technological University should be present in candidate pool")
        self.assertIn("03215", codes, "SPIT Mumbai should be present in candidate pool")
        self.assertIn("06271", codes, "PICT Pune should be present in candidate pool")

    def test_balanced_feasibility_tiering(self):
        res = self.discovery_service.discover_colleges(
            location="maharashtra",
            preferred_branches=["Computer Engineering"],
            category="GOPENS",
            percentile=93.0,
            requested_unique_colleges=20
        )
        colleges = res["colleges"]
        tiers = {"Reach": 0, "Target": 0, "Safety": 0}
        for c in colleges:
            cut = c.best_cutoff_percentile
            self.assertIsNotNone(cut)
            delta = 93.0 - cut
            if delta < -2.0:
                tiers["Reach"] += 1
            elif -2.0 <= delta <= 2.5:
                tiers["Target"] += 1
            else:
                tiers["Safety"] += 1

        self.assertGreaterEqual(tiers["Reach"], 3, "At least 3 Reach colleges must be present")
        self.assertGreaterEqual(tiers["Target"], 4, "At least 4 Target colleges must be present")
        self.assertGreaterEqual(tiers["Safety"], 3, "At least 3 Safety colleges must be present")
        self.assertEqual(len(colleges), 20, "Total colleges returned must equal 20")

    def test_orchestrator_matrix_table_output(self):
        query = (
            "I scored 93.00 percentile in MHT-CET 2026 and belong to the GOPENS category. "
            "I want admission to B.E./B.Tech Computer Engineering colleges across Maharashtra through CAP. "
            "Recommend 20 unique colleges with Safety, Target, and Reach classifications."
        )
        ans = self.orchestrator.answer(query)
        msg = ans.get("message", "")
        self.assertIn("Master College Feasibility & Quality Matrix", msg)
        self.assertIn("| Preference | Institute Code | Institute Name | Feasibility Tier |", msg)
        self.assertIn("06006", msg)
        self.assertIn("03012", msg)
        self.assertEqual(ans.get("total_matches"), 20)


if __name__ == "__main__":
    unittest.main()
