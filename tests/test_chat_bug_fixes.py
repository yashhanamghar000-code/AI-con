# -*- coding: utf-8 -*-
"""Regression tests for the chat bugs found by the chat test set (eval/chat/README.md)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (str(ROOT), str(ROOT / "scripts"), str(ROOT / "scripts" / "agents")):
    if p not in sys.path:
        sys.path.insert(0, p)

from scripts.agents.cutoff_agent import match_category_codes  # noqa: E402
from scripts.agents.orchestrator import PERSONAL_QUERY_RE  # noqa: E402
from scripts.branch_taxonomy import BranchTaxonomyService  # noqa: E402

CODES = ["GOPENS", "GOPENH", "GOPENO", "LOPENS", "GOBCH", "GOBCO", "TFWS", "EWS", "DEFOPENS"]


class CategoryMatchTests(unittest.TestCase):
    def test_short_category_means_the_general_state_seat(self):
        self.assertEqual(match_category_codes("OPEN", CODES), {"GOPENS"})
        self.assertEqual(match_category_codes("open", CODES), {"GOPENS"})

    def test_falls_back_to_home_and_other_university_seats(self):
        self.assertEqual(match_category_codes("OBC", CODES), {"GOBCH", "GOBCO"})

    def test_exact_codes_only_match_themselves(self):
        for code in ("GOPENS", "LOPENS", "TFWS", "EWS", "DEFOPENS"):
            self.assertEqual(match_category_codes(code, CODES), {code})
        self.assertEqual(match_category_codes("LOPEN", CODES), {"LOPENS"})

    def test_unknown_category_matches_nothing_present(self):
        self.assertEqual(match_category_codes("NT2", CODES) & set(CODES), set())


class SmallRuleTests(unittest.TestCase):
    def test_for_me_is_a_whole_phrase(self):
        self.assertIsNone(PERSONAL_QUERY_RE.search("closing percentile for mechanical engineering at coep"))
        self.assertIsNotNone(PERSONAL_QUERY_RE.search("which colleges are good for me?"))

    def test_computer_and_cse_are_the_same_discipline(self):
        tax = BranchTaxonomyService()
        self.assertTrue(tax.matches_requested_branch("Computer Science and Engineering", ["Computer Engineering"]))
        self.assertTrue(tax.matches_requested_branch("Computer Engineering", ["Computer Science and Engineering"]))

    def test_unknown_category_is_not_reported_as_open(self):
        from admiro_backend.services.chat.context_builder import StudentContextBuilder
        ctx = StudentContextBuilder().build_context("u1", {"personal_info": {"fullName": "A"}, "marks_info": {}})
        self.assertIsNone(ctx["category"])
        ctx = StudentContextBuilder().build_context("u1", {"academic_info": {"category": "OBC"}})
        self.assertEqual(ctx["category"], "OBC")


class OrchestratorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from admiro_backend.container import container
        cls.o = container.chat_service.orchestrator

    def test_branch_short_forms_and_college_name_words(self):
        o = self.o
        self.assertEqual(o.extract_branch("PICT ST cutoff for Information Technology", "06271"), "Information Technology")
        self.assertEqual(o.extract_branch("PICT IT cutoff", "06271"), "Information Technology")
        self.assertEqual(o.extract_branch("Pune Institute of Computer Technology, Dhankavdi, Pune ENTC OPEN cutoff", "06271"),
                         "Electronics and Telecommunication Engg")
        # "it" is an English word, not the IT branch
        self.assertEqual(o.extract_branch("Is it good? PICT computer cutoff", "06271"), "Computer Engineering")

    def test_coep_old_code_years_are_found(self):
        rows = self.o.cutoff_agent.get_cutoffs("16006", year="2023-24", branch_query="Mechanical", category="NT1")
        self.assertTrue(rows)

    def test_national_institutes_are_not_matched_to_cap_colleges(self):
        self.assertEqual(self.o.entity_resolver.resolve("JEE Main cutoff for IIT Bombay").status, "not_found")

    def test_personalised_shortlist_never_assumes_a_percentile(self):
        self.assertIsNone(self.o._handle_personalized_student_query("suggest colleges for me", {"name": "A", "category": "OBC"}))

    def test_follow_up_shape(self):
        o = self.o
        for q in ("what about round 2?", "round 2 चे काय?", "round 2 में कितना था?", "and NT1?"):
            self.assertTrue(o._looks_like_follow_up(q), q)
        for q in ("Who is eligible for TFWS seats?", "Which documents are needed for OBC candidates in CAP?",
                  "What happens if I get my first preference in round 1?"):
            self.assertFalse(o._looks_like_follow_up(q), q)

    def test_follow_up_reuses_the_last_college_and_drops_it_on_a_new_topic(self):
        o, sid = self.o, "bugfix-follow-up"
        o._remember_slots(sid, intent="cutoff", name="Pune Institute of Computer Technology, Dhankavdi, Pune",
                          branch="Computer Engineering", category="OPEN", round=1, year="2024-25")
        self.assertEqual(o._expand_follow_up("what about round 2?", sid, None),
                         "Pune Institute of Computer Technology, Dhankavdi, Pune Computer Engineering OPEN cutoff 2024-25 round 2")
        self.assertEqual(o._expand_follow_up("What is a home university seat?", sid, None), "What is a home university seat?")
        self.assertEqual(o._expand_follow_up("what about round 3?", sid, None), "what about round 3?")

    def test_years_before_2020_are_read(self):
        self.assertEqual(self.o.extract_academic_year("VJTI cutoff 2019-20"), "2019-20")


class GuidanceTests(unittest.TestCase):
    def test_rules_questions_route_to_guidance_in_three_languages(self):
        from admiro_backend.services.chat.i18n import normalize_query
        from scripts.agents.query_router import AdmissionGuidance, route
        g = AdmissionGuidance()
        for q, topic in (("What is freeze, float and slide in CAP?", "freeze_float_slide"),
                         ("CAP मध्ये फ्रीझ, फ्लोट आणि स्लाइड म्हणजे काय?", "freeze_float_slide"),
                         ("होम यूनिवर्सिटी सीट क्या होती है?", "seat_types"),
                         ("Who is eligible for TFWS seats?", "seat_types")):
            n = normalize_query(q)
            self.assertEqual(route(n).intent, "admission_guidance", q)
            self.assertEqual(g.lookup(n)["topic"], topic, q)


if __name__ == "__main__":
    unittest.main()
