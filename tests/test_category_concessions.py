"""
Category fee concessions (MahaDBT / TFWS schemes from admiro_backend/content/fee_schemes.json).
Verifies:
  - The concession uses the college's real FRA tuition / development split (PCCOE 06175:
    tuition 1,20,000 + development 18,000 + other 5,000 = 1,43,000).
  - Without a tuition split nothing is calculated (no assumed split, no invented amounts).
  - OBC / EWS half tuition, TFWS full tuition, SC / ST tuition + development, OPEN full fee.
  - Colleges missing from the master DB get no made-up fee or placement data.
  - Integration with CollegeMetricsService and Orchestrator.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath("."))

from scripts.college_metrics_service import CategoryConcessionEngine, CategoryConcessionResult, CollegeMetricsService
from scripts.agents.cutoff_agent import CutoffAgent
from scripts.agents.orchestrator import Orchestrator

BASE, TUITION, DEV = 143000.0, 120000.0, 18000.0


def calc(category):
    return CategoryConcessionEngine.calculate_concession(BASE, category, TUITION, DEV)


class TestCategoryConcessions(unittest.TestCase):

    def test_01_open_category_pays_full(self):
        res = calc("GOPENS")
        # OPEN may get the EBC half-tuition scheme if family income is within its limit
        self.assertEqual(res.base_annual_fee, BASE)
        self.assertAlmostEqual(res.annual_savings, TUITION * 0.5, delta=1.0)
        self.assertIn("lakh", res.income_criteria)

    def test_02_obc_half_tuition(self):
        res = calc("GOBCS")
        self.assertAlmostEqual(res.annual_savings, 60000.0, delta=1.0)
        self.assertAlmostEqual(res.effective_annual_fee, 83000.0, delta=1.0)
        self.assertAlmostEqual(res.total_4yr_savings, 240000.0, delta=4.0)
        self.assertIn("OBC", res.scheme_name)

    def test_03_tfws_full_tuition(self):
        res = calc("TFWS")
        self.assertAlmostEqual(res.effective_annual_fee, BASE - TUITION, delta=1.0)
        self.assertIn("TFWS", res.scheme_name)

    def test_04_sc_and_st_tuition_and_development(self):
        for cat in ("GSCS", "GSTS"):
            res = calc(cat)
            # They still pay the remaining (other) fees; no invented nominal amount
            self.assertAlmostEqual(res.effective_annual_fee, BASE - TUITION - DEV, delta=1.0)
            self.assertIn("2.5", res.income_criteria)

    def test_05_ews_half_tuition(self):
        self.assertAlmostEqual(calc("EWS").annual_savings, 60000.0, delta=1.0)

    def test_06_no_split_no_concession(self):
        self.assertIsNone(CategoryConcessionEngine.calculate_concession(BASE, "GOBCS"))

    def test_06b_college_metrics_service_integration(self):
        cms = CollegeMetricsService.get_instance()
        concession = cms.get_category_concession("06175", category="GOBCS")
        self.assertIsInstance(concession, CategoryConcessionResult)
        self.assertAlmostEqual(concession.effective_annual_fee, 83000.0, delta=1.0)
        self.assertIsNone(cms.get_category_concession("99999", category="GOBCS", institute_name="Unknown Institute"))

    def test_06c_unknown_college_gets_no_made_up_data(self):
        cms = CollegeMetricsService.get_instance()
        for name in ("Government College of Engineering, Nowhere", "Autonomous Institute of Tech", "Some Affiliated College"):
            self.assertEqual(cms.get_or_enrich_college("99998", name), {})
        self.assertIsNone(cms.get_fee_data_object("99998", "Some Affiliated College"))
        self.assertIsNone(cms.get_placement_data_object("99998", "Some Affiliated College"))
        self.assertNotIn("99998", cms._metrics_cache)

    def test_07_orchestrator_attaches_concession_data(self):
        """Shortlist items with a real fee split get concession data; others get none and say so."""
        ca = CutoffAgent("cutoffs/phase3_final_staging")
        orch = Orchestrator(cutoff_agent=ca)
        parsed = {
            "location": "Pune",
            "percentile": 93.0,
            "category": "GOBCS",
            "preferred_branches": ["Computer Engineering"],
            "requested_unique_colleges": 5,
        }
        res = orch._handle_multi_college_discovery("colleges in pune for 93 percentile OBC", parsed)
        shortlist = res.get("shortlist", [])
        self.assertGreater(len(shortlist), 0)
        with_fee = 0
        for item in shortlist:
            self.assertIn("concession_data", item)
            fee = item.get("fee_data") or {}
            if fee.get("annual_tuition_fee") is not None and fee.get("total_annual_fee"):
                with_fee += 1
                self.assertIsNotNone(item["concession_data"])
                self.assertIn("waiver", item["effective_annual_fee_str"].lower())
            elif not fee.get("total_annual_fee"):
                self.assertIsNone(item["concession_data"])
                self.assertEqual(item["effective_annual_fee_str"], "Not available")
        self.assertGreater(with_fee, 0)


if __name__ == "__main__":
    unittest.main()
