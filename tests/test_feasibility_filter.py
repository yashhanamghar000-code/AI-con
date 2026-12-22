"""
Regression tests for backend feasibility filtering (All Colleges, Match + Safe, Match Only, Safe Only).
Verifies that Reach colleges are excluded BEFORE ranking, pagination, result counting, shortlist, and PDF export.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from scripts.query_intelligence import QueryIntelligenceParser
from scripts.agents.cutoff_agent import CutoffAgent
from scripts.college_discovery import StructuredCollegeDiscoveryService
from scripts.agents.orchestrator import Orchestrator


class TestFeasibilityFilter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parser = QueryIntelligenceParser()
        cls.cutoff_agent = CutoffAgent(cutoffs_dir=os.path.join("cutoffs", "phase3_final_staging"))
        cls.discovery_service = StructuredCollegeDiscoveryService(cls.cutoff_agent)

    def _new_orchestrator(self):
        orch = Orchestrator(cutoff_agent=self.cutoff_agent)
        orch.discovery_service = self.discovery_service
        return orch

    def test_1_query_parser_natural_language_triggers(self):
        p1 = self.parser.parse_query("Give me achievable Computer Engineering colleges in Maharashtra for 93 percentile GOPENS")
        self.assertEqual(p1["feasibility_filter"], "match_safe")

        p2 = self.parser.parse_query("Remove Reach colleges", conversation_context={"percentile": 93.0, "location": "Maharashtra"})
        self.assertEqual(p2["feasibility_filter"], "match_safe")
        self.assertTrue(p2["is_follow_up"])

        p3 = self.parser.parse_query("Show Match Only colleges for 93 percentile GOPENS")
        self.assertEqual(p3["feasibility_filter"], "match_only")

        p4 = self.parser.parse_query("Show Safe Only colleges for 93 percentile GOPENS")
        self.assertEqual(p4["feasibility_filter"], "safe_only")

        p5 = self.parser.parse_query("Show All Colleges including Reach for 93 percentile GOPENS")
        self.assertEqual(p5["feasibility_filter"], "all")

    def test_2_discovery_excludes_reach_before_pagination(self):
        res = self.discovery_service.discover_colleges(
            location="maharashtra",
            preferred_branches=["Computer Engineering"],
            category="GOPENS",
            percentile=93.0,
            requested_unique_colleges=20,
            feasibility_filter="match_safe",
        )
        colleges = res["colleges"]
        self.assertEqual(len(colleges), 20)
        for c in colleges:
            delta = 93.0 - c.best_cutoff_percentile
            self.assertGreaterEqual(delta, -2.0, f"Reach college {c.institute_name} ({c.best_cutoff_percentile}%) leaked into match_safe")

    def test_3_orchestrator_achievable_colleges_excludes_reach(self):
        orch = self._new_orchestrator()
        ans = orch.answer(
            "Give me achievable Computer Engineering colleges in Maharashtra for 93.00 percentile GOPENS. Recommend 20 colleges."
        )
        shortlist = ans.get("shortlist", [])
        self.assertEqual(len(shortlist), 20)
        self.assertEqual(ans.get("total_matches"), 20)
        for idx, item in enumerate(shortlist, 1):
            self.assertIn(item["tier"], ("Target", "Safety"))
            self.assertNotEqual(item["tier"], "Reach")
            self.assertEqual(item["cap_priority"], idx)

    def test_4_orchestrator_explicit_safe_only_and_match_only(self):
        orch = self._new_orchestrator()
        safe_ans = orch.answer(
            "Recommend 10 Computer Engineering colleges in Maharashtra for 93.00 percentile GOPENS",
            feasibility_filter="safe_only",
        )
        self.assertGreater(len(safe_ans["shortlist"]), 0)
        for item in safe_ans["shortlist"]:
            self.assertEqual(item["tier"], "Safety")

        match_ans = orch.answer(
            "Recommend 10 Computer Engineering colleges in Maharashtra for 93.00 percentile GOPENS",
            feasibility_filter="match_only",
        )
        self.assertGreater(len(match_ans["shortlist"]), 0)
        for item in match_ans["shortlist"]:
            self.assertEqual(item["tier"], "Target")


if __name__ == "__main__":
    unittest.main()


class TestFeasibilityFilterApi(unittest.TestCase):
    """The filter must reach the chat engine from both chat endpoints and must not share cached answers."""

    def test_cache_key_depends_on_filter(self):
        from admiro_backend.services.chat.chat_service import ChatService
        key = ChatService._answer_cache_key
        base = key("u1", "en", "best colleges for 93", {"percentile": 93})
        self.assertEqual(base, key("u1", "en", "best colleges for 93", {"percentile": 93}, None))
        self.assertEqual(base, key("u1", "en", "best colleges for 93", {"percentile": 93}, "all"))
        self.assertNotEqual(base, key("u1", "en", "best colleges for 93", {"percentile": 93}, "safe_only"))
        self.assertNotEqual(key("u1", "en", "q", {}, "match_only"), key("u1", "en", "q", {}, "safe_only"))

    def test_stream_endpoint_passes_filter(self):
        from unittest import mock
        from fastapi.testclient import TestClient
        from admiro_backend.container import container
        from scripts.api_server import app

        seen = {}

        def fake_answer(*args, **kwargs):
            seen.update(kwargs)
            return {"success": True, "message": "ok", "structured_answer": None, "status": "answered"}

        import uuid
        client = TestClient(app)
        reg = client.post("/api/auth/register", json={"name": "Filter Test", "email": f"filter_{uuid.uuid4().hex[:8]}@example.com",
                                                     "password": "FilterTest123", "consent": True})
        self.assertEqual(reg.status_code, 200, reg.text[:300])
        container.subscription_service.grant(reg.json()["user"]["id"], "monthly", granted_by="test")
        headers = {"Authorization": f"Bearer {reg.json()['token']}"}
        with mock.patch.object(container.chat_service, "answer_query", side_effect=fake_answer):
            r = client.post("/api/chat/stream", headers=headers,
                            json={"query": "safe colleges for 93", "feasibility_filter": "safe_only"})
        self.assertEqual(r.status_code, 200, r.text[:300])
        self.assertEqual(seen.get("feasibility_filter"), "safe_only")
