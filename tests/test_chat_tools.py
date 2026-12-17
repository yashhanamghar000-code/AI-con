# -*- coding: utf-8 -*-
"""Chat runs the CAP simulator, 4-year cost and allotment advice (same numbers as the Tools pages)."""
import sys
import unittest
import uuid
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
for p in (str(ROOT), str(ROOT / "scripts"), str(ROOT / "scripts" / "agents"), str(ROOT / "tests")):
    if p not in sys.path:
        sys.path.insert(0, p)

from admiro_backend.config.settings import settings  # noqa: E402
from admiro_backend.services.chat.tools import detect, extract, is_follow_up, rupees  # noqa: E402
from test_subscription_language_pdf import _Base  # noqa: E402


class DetectionTests(unittest.TestCase):
    def test_detects_tools_in_three_languages(self):
        cases = {
            "Which seat will I get in CAP?": "simulator", "मला कोणती जागा मिळेल?": "simulator",
            "मुझे कौन सी सीट मिलेगी?": "simulator", "Simulate my CAP rounds": "simulator",
            "How much will PICT cost for 4 years?": "cost", "4 वर्षांचा खर्च किती?": "cost",
            "इन कॉलेजों का 4 साल का खर्च": "cost",
            "I got choice 5 in round 1, should I freeze?": "allotment",
            "फेरी 1 मध्ये मला पसंती 5 मिळाली, फ्रीझ करू का?": "allotment",
            "राउंड 2 में मुझे पसंद 3 मिली, फ़्रीज़ करूँ?": "allotment",
        }
        for q, kind in cases.items():
            self.assertEqual(detect(q), kind, q)

    def test_leaves_other_questions_alone(self):
        for q in ("What is freeze, float and slide in CAP?", "What is the annual fee of PICT?",
                  "PICT computer cutoff 2024-25 round 2", "colleges in Pune for 91 percentile",
                  "PICT ची वार्षिक फी किती आहे?"):
            self.assertIsNone(detect(q), q)

    def test_extracts_what_the_student_said(self):
        self.assertEqual(extract("what if 92.5 percentile")["percentile"], 92.5)
        self.assertEqual(extract("95 पर्सेंटाइल मिळाले तर?")["percentile"], 95.0)
        self.assertNotIn("percentile", extract("what is 2024-25 percentile cutoff for COEP"))
        self.assertEqual(extract("Use 2024-25 data")["year"], "2024-25")
        self.assertTrue(extract("महिला जागांसह पाहा")["female"])
        self.assertEqual(extract("Income up to 2.5 lakh")["income_band"], "upto_2_5")
        self.assertEqual(extract("उत्पन्न 2.5 ते 8 लाख")["income_band"], "upto_8")
        self.assertEqual(extract("income 12 lakh")["income_band"], "above_8")
        p = extract("I got choice 5 in round 2, last round")
        self.assertEqual((p["preference_no"], p["cap_round"], p["last_round"]), (5, 2, True))
        self.assertEqual(extract("hostel 60,000 and travel 12000"), {"hostel_mess": 60000, "travel": 12000})
        self.assertEqual(extract("hostel not needed")["hostel_mess"], 0)

    def test_follow_up_rules(self):
        self.assertTrue(is_follow_up("what if 94", extract("what if 94"), "simulator"))
        self.assertTrue(is_follow_up("Try with ladies seats", extract("Try with ladies seats"), "simulator"))
        q = "PICT computer cutoff 2024-25 round 2"
        self.assertFalse(is_follow_up(q, extract(q), "simulator"))
        q = "I am a girl with income 5 lakh, hostel not needed"
        self.assertTrue(is_follow_up(q, extract(q), "cost"))

    def test_rupees(self):
        self.assertEqual(rupees(432000), "₹4,32,000")
        self.assertEqual(rupees(12345678), "₹1,23,45,678")
        self.assertEqual(rupees(500), "₹500")


class ChatToolApiTests(_Base):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._cache = mock.patch.object(settings, "CHAT_CACHE_TTL_SECONDS", 0)
        cls._cache.start()

    @classmethod
    def tearDownClass(cls):
        cls._cache.stop()
        super().tearDownClass()

    def student(self, tag, form=True):
        d = self.subscribed_user(tag)
        r = self.client.post("/api/onboarding/save", headers=self.h(d), json={
            "user_id": d["user"]["id"], "current_step": 5, "is_confirmed": True,
            "personal_info": {"fullName": "Test Student", "category": "OBC", "district": "Pune"},
            "academic_info": {"category": "OBC", "exam": "MHT-CET"}, "marks_info": {"mht_cet_percentile": 91},
            "interests_info": {"branches": ["Computer Engineering"], "locations": ["Pune"]}})
        self.assertEqual(r.status_code, 200, r.text)
        if form:
            built = self.client.post("/api/admission/option-form/build", headers=self.h(d)).json()
            self.assertTrue(built["choices"])
            self.client.put("/api/admission/option-form", headers=self.h(d), json={"choices": built["choices"]})
            d["choices"] = built["choices"]
        return d

    def ask(self, d, q, lang="en", sid=None):
        r = self.client.post("/api/chat", headers=self.h(d),
                             json={"query": q, "language": lang, "session_id": sid or uuid.uuid4().hex[:12]})
        self.assertEqual(r.status_code, 200, r.text)
        out = r.json()
        self.assertEqual(out["structured_answer"]["format_version"], "2.0")
        return out, out["structured_answer"].get("tool") or {}

    def test_simulator_matches_tools_page_and_follow_ups(self):
        d = self.student("chatsim")
        api = self.client.post("/api/admission/simulate", headers=self.h(d), json={}).json()
        out, tool = self.ask(d, "Which seat will I get in CAP?")
        self.assertEqual(tool["type"], "simulator")
        self.assertEqual(tool["data"]["simulation"]["final"], api["simulation"]["final"])
        self.assertEqual(out["query_type"], "tool")
        self.assertIn(api["simulation"]["final"]["institute_name"] or "", out["structured_answer"]["summary"])
        # what-if follow-up re-runs with the new percentile, keeping the rest
        _, tool2 = self.ask(d, "what if 96 percentile")
        self.assertEqual(tool2["params"]["percentile"], 96.0)
        api96 = self.client.post("/api/admission/simulate", headers=self.h(d), json={"percentile": 96}).json()
        self.assertEqual(tool2["data"]["simulation"]["final"], api96["simulation"]["final"])
        _, tool3 = self.ask(d, "Try with ladies seats")
        self.assertTrue(tool3["data"]["female"])
        self.assertEqual(tool3["params"]["percentile"], 96.0)

    def test_simulator_marathi_and_needs_option_form(self):
        d = self.student("chatsimmr")
        out, tool = self.ask(d, "मला कोणती जागा मिळेल?", "mr")
        self.assertEqual(tool["type"], "simulator")
        self.assertIn("फेरी", out["structured_answer"]["sections"][0]["items"][0])
        self.assertTrue(out["structured_answer"]["follow_ups"])
        nf = self.student("chatsimnf", form=False)
        out, tool = self.ask(nf, "Simulate my CAP rounds")
        self.assertEqual(tool["needs"], "option_form")
        self.assertIsNone(tool["data"])

    def test_cost_named_colleges_income_and_add(self):
        d = self.student("chatcost")
        out, tool = self.ask(d, "How much will PICT and COEP cost for 4 years?")
        self.assertEqual(tool["type"], "cost")
        self.assertEqual(tool["needs"], "income")
        rows = {c["institute_code"]: c for c in tool["data"]["colleges"]}
        self.assertIn("06271", rows)
        self.assertIn("06006", rows)  # COEP's FRA record is under its older code
        self.assertTrue(rows["06006"]["fee_available"])
        api = self.client.post("/api/admission/costs", headers=self.h(d), json={"institute_codes": ["06271", "06006"]}).json()
        self.assertEqual([c["total_4_years"] for c in tool["data"]["colleges"]], [c["total_4_years"] for c in api["colleges"]])
        self.assertIn("₹4,32,000", out["message"])
        _, tool2 = self.ask(d, "Income up to 2.5 lakh")
        self.assertIsNone(tool2["needs"])
        self.assertEqual(tool2["data"]["income_band"], "upto_2_5")
        self.assertIsNotNone(tool2["data"]["colleges"][0]["scheme"])
        _, tool3 = self.ask(d, "add VJTI")
        self.assertIn("03012", [c["institute_code"] for c in tool3["data"]["colleges"]])

    def test_allotment_advice(self):
        d = self.student("chatallot")
        out, tool = self.ask(d, "I got choice 2 in round 1, should I freeze?")
        self.assertEqual(tool["type"], "allotment")
        self.assertEqual(tool["data"]["allotment"]["preference_no"], 2)
        self.assertEqual(tool["data"]["allotment"]["institute_code"], d["choices"][1]["institute_code"])
        self.assertIn(tool["data"]["advice"]["decision"], ("FREEZE", "FLOAT", "SLIDE"))
        # nothing is saved to the allotment history by asking in chat
        self.assertEqual(self.client.get("/api/admission/allotment", headers=self.h(d)).json()["history"], [])
        _, first = self.ask(d, "राउंड 1 में मुझे पसंद 1 मिली, फ़्रीज़ करूँ?", "hi")
        self.assertEqual(first["data"]["advice"]["decision"], "AUTO_FREEZE")
        _, need = self.ask(d, "I got a seat in round 1, should I float?")
        self.assertEqual(need["needs"], "preference")
        _, missing = self.ask(d, "I got choice 250 in round 1, should I freeze?")
        self.assertEqual(missing["needs"], "preference")

    def test_normal_questions_are_not_tools(self):
        d = self.student("chatnormal", form=False)
        out, tool = self.ask(d, "PICT computer engineering cutoff 2024-25 round 2")
        self.assertEqual(tool, {})
        self.assertNotEqual(out["query_type"], "tool")
