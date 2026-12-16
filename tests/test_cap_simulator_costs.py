# -*- coding: utf-8 -*-
"""CAP round simulator and true 4-year cost calculator. Offline: the simulator runs on synthetic cutoff files."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
for p in (str(ROOT), str(ROOT / "scripts"), str(ROOT / "scripts" / "agents"), str(ROOT / "tests")):
    if p not in sys.path:
        sys.path.insert(0, p)

from admiro_backend.services.admission import costs as cost_calc  # noqa: E402
from admiro_backend.services.admission import simulator as sim  # noqa: E402
from test_subscription_language_pdf import _Base  # noqa: E402

# code -> {category: {round: closing}}
FAKE = {
    "2025-26": {
        "01001": {"GOPENS": {1: 99.0, 2: 98.8, 3: 98.5, 4: 98.0}},
        "02002": {"GOPENS": {1: 95.0, 2: 94.0, 3: 92.6, 4: 92.0}, "GOBCS": {1: 93.0, 2: 92.0, 3: 91.0}},
        "03003": {"GOPENS": {1: 91.0, 2: 90.0, 3: 89.0, 4: 88.0}, "LOPENS": {1: 89.5, 2: 88.0}},
        "04004": {"GOPENS": {1: 85.0, 2: 84.0, 3: 83.0, 4: 82.0}},
    },
    "2024-25": {
        "02002": {"GOPENS": {1: 96.0, 2: 95.0, 3: 94.0}},
        "04004": {"GOPENS": {1: 86.0, 2: 85.0, 3: 84.0}},
    },
}


def _write_fake(root: Path):
    for year, colleges in FAKE.items():
        (root / year).mkdir(parents=True, exist_ok=True)
        for code, cats in colleges.items():
            doc = {"institute_code": code, "branches": [{
                "branch": "Computer Engineering", "course_code": f"{code}24510",
                "categories": [{"category": cat, "cutoffs": [
                    {"round": r, "closing_percentile": v, "evidence_id": f"ev-{year}-{code}-{cat}-{r}"}
                    for r, v in rounds.items()]} for cat, rounds in cats.items()]}]}
            (root / year / f"{code}.json").write_text(json.dumps(doc), encoding="utf-8")


def ch(code, name=None):
    return {"institute_code": code, "institute_name": name or f"College {code}", "branch": "Computer Engineering",
            "choice_code": f"{code}2451"}


FORM = [ch("01001"), ch("02002"), ch("03003"), ch("04004"), ch("09999")]


class _FakeCutoffs:
    def setUp(self):
        super().setUp()
        self.tmp = Path(tempfile.mkdtemp())
        _write_fake(self.tmp)
        self.patch = mock.patch.object(sim, "CUTOFF_DIR", self.tmp)
        self.patch.start()
        sim._college.cache_clear()

    def tearDown(self):
        self.patch.stop()
        sim._college.cache_clear()
        shutil.rmtree(self.tmp, ignore_errors=True)
        super().tearDown()


class SeatCodeTests(unittest.TestCase):
    def test_category_base(self):
        self.assertEqual(sim.category_base("GOPENS"), "OPEN")
        self.assertEqual(sim.category_base("General"), "OPEN")
        self.assertEqual(sim.category_base("LOBCO"), "OBC")
        self.assertEqual(sim.category_base("nt2"), "NT2")
        self.assertEqual(sim.category_base("EWS"), "EWS")
        self.assertEqual(sim.category_base(None), "OPEN")

    def test_seat_codes(self):
        self.assertEqual(sim.seat_codes("OPEN"), ("GOPENS", "GOPENO"))
        self.assertEqual(sim.seat_codes("OBC"), ("GOBCS", "GOBCO", "GOPENS", "GOPENO"))
        self.assertIn("LOPENS", sim.seat_codes("OPEN", female=True))
        self.assertEqual(sim.seat_codes("EWS"), ("EWS", "GOPENS", "GOPENO"))
        # Home-university seats are never counted (we do not know the student's home university).
        self.assertFalse(any(c.endswith("H") for c in sim.seat_codes("SC", female=True)))


class SimulatorTests(_FakeCutoffs, unittest.TestCase):
    def test_float_moves_only_up(self):
        res = sim.simulate(FORM, 92.7, "OPEN", "2025-26")
        prefs = [r["preference_no"] for r in res["rounds"]]
        self.assertEqual(prefs, [3, 3, 2, 2])
        self.assertTrue(all(a >= b for a, b in zip(prefs, prefs[1:])))
        self.assertEqual(res["first_seat_round"], 1)
        self.assertIsNone(res["auto_freeze_round"])
        self.assertEqual(res["final"]["institute_code"], "02002")
        self.assertEqual(res["rounds"][2]["evidence_id"], "ev-2025-26-02002-GOPENS-3")
        self.assertAlmostEqual(res["rounds"][2]["margin"], 0.1, places=2)
        self.assertEqual(res["choices_without_data"], 1)

    def test_auto_freeze_and_no_seat(self):
        top = sim.simulate(FORM, 99.5, "OPEN", "2025-26")
        self.assertEqual(top["auto_freeze_round"], 1)
        self.assertEqual({r["preference_no"] for r in top["rounds"]}, {1})
        none = sim.simulate(FORM, 50.0, "OPEN", "2025-26")
        self.assertIsNone(none["final"])
        self.assertIsNone(none["first_seat_round"])

    def test_category_and_ladies_seats(self):
        obc = sim.simulate(FORM, 93.1, "OBC", "2025-26")
        self.assertEqual(obc["rounds"][0]["preference_no"], 2)
        self.assertEqual(obc["rounds"][0]["seat_category"], "GOBCS")
        open_male = sim.simulate(FORM, 89.6, "OPEN", "2025-26")
        self.assertEqual(open_male["rounds"][0]["preference_no"], 4)
        open_female = sim.simulate(FORM, 89.6, "OPEN", "2025-26", female=True)
        self.assertEqual(open_female["rounds"][0]["preference_no"], 3)
        self.assertEqual(open_female["rounds"][0]["seat_category"], "LOPENS")

    def test_tougher_year_is_never_better(self):
        for pct in (85.5, 90.2, 92.7, 98.6):
            base = sim.simulate(FORM, pct, "OPEN", "2025-26")["final"]
            hard = sim.simulate(FORM, pct, "OPEN", "2025-26", shift=sim.TOUGHER_SHIFT)["final"]
            if hard:
                self.assertIsNotNone(base)
                self.assertGreaterEqual(hard["preference_no"], base["preference_no"])

    def test_unknown_year_or_code_is_empty(self):
        self.assertEqual(sim.closing_for("2025-26", ch("../x"), ("GOPENS",)), {})
        self.assertEqual(sim.closing_for("bad", ch("01001"), ("GOPENS",)), {})
        self.assertEqual(sim.available_years(), ["2025-26", "2024-25"])


class CostTests(unittest.TestCase):
    def test_only_real_fee_records(self):
        recs = cost_calc._fee_records()
        self.assertTrue(recs)
        for rec in recs.values():
            self.assertTrue(rec["source_citation"])
            self.assertGreater(rec["total_annual_fee"], 0)
        row = cost_calc.college_cost("99999", [], {"hostel_mess": 60000}, "en")
        self.assertFalse(row["fee_available"])
        self.assertNotIn("fra_fee_per_year", row)

    def test_scheme_rules(self):
        ids = lambda *a: {s["id"] for s in cost_calc.eligible_schemes(*a)}  # noqa: E731
        self.assertEqual(ids("OPEN", None, False, False), set())
        self.assertIn("ebc_shahu", ids("OPEN", 8.0, False, False))
        self.assertNotIn("ebc_shahu", ids("OPEN", 99.0, False, False))
        self.assertIn("girls_obc_sebc_ews", ids("OBC", 8.0, True, False))
        self.assertNotIn("girls_obc_sebc_ews", ids("OBC", 8.0, False, False))
        self.assertIn("sc_st_postmatric", ids("SC", 2.5, False, False))
        self.assertNotIn("sc_st_postmatric", ids("SC", 8.0, False, False))
        self.assertIn("tfws", ids("OPEN", 8.0, False, True))

    def test_cost_math(self):
        code = sorted(cost_calc._fee_records())[0]
        rec = cost_calc.fee_record(code)
        schemes = cost_calc.eligible_schemes("OBC", 8.0, True, False)
        row = cost_calc.college_cost(code, schemes, {"hostel_mess": 50000, "travel": 10000}, "mr")
        self.assertEqual(row["scheme"]["id"], "girls_obc_sebc_ews")
        self.assertEqual(row["scheme"]["saving_per_year"], round(rec["annual_tuition_fee"]))
        self.assertEqual(row["fees_you_pay_per_year"], round(rec["total_annual_fee"] - rec["annual_tuition_fee"]))
        self.assertEqual(row["total_4_years"], (row["fees_you_pay_per_year"] + 60000) * 4)
        self.assertEqual(row["full_fee_4_years"], round(rec["total_annual_fee"]) * 4)
        plain = cost_calc.college_cost(code, [], {}, "en")
        self.assertIsNone(plain["scheme"])
        self.assertEqual(plain["fees_you_pay_per_year"], plain["fra_fee_per_year"])


class ApiTests(_FakeCutoffs, _Base):
    def student(self, tag, percentile=92.7, category="OPEN"):
        d = self.subscribed_user(tag)
        uid = d["user"]["id"]
        r = self.client.post("/api/onboarding/save", headers=self.h(d), json={
            "user_id": uid, "current_step": 5, "is_confirmed": True,
            "personal_info": {"fullName": "Test Student", "category": category, "district": "Pune"},
            "academic_info": {"category": category, "exam": "MHT-CET"},
            "marks_info": {"mht_cet_percentile": percentile},
            "interests_info": {"branches": ["Computer Engineering"], "locations": ["Pune"]},
        })
        self.assertEqual(r.status_code, 200, r.text)
        return d

    def test_simulate_needs_subscription(self):
        self.assertEqual(self.client.post("/api/admission/simulate", json={}).status_code, 401)
        d = self.register("simfree")
        self.assertEqual(self.client.post("/api/admission/simulate", headers=self.h(d), json={}).status_code, 402)
        self.assertEqual(self.client.post("/api/admission/costs", headers=self.h(d), json={}).status_code, 402)

    def test_simulate_saved_form(self):
        d = self.student("simok")
        self.assertEqual(self.client.post("/api/admission/simulate", headers=self.h(d), json={}).status_code, 400)
        r = self.client.put("/api/admission/option-form", headers=self.h(d), json={"choices": FORM})
        self.assertEqual(r.status_code, 200, r.text)
        r = self.client.post("/api/admission/simulate", headers=self.h(d), json={"language": "mr"})
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual(body["year"], "2025-26")
        self.assertEqual(body["simulation"]["final"]["preference_no"], 2)
        self.assertEqual(body["other_year"]["year"], "2024-25")
        kinds = [ln["kind"] for ln in body["lines"]]
        self.assertEqual(kinds[:4], ["round"] * 4)
        self.assertIn("warn", kinds)  # won round 3 by 0.1: close call
        self.assertIn("फेरी", body["lines"][0]["text"])
        # what-if percentile and an older year
        r = self.client.post("/api/admission/simulate", headers=self.h(d), json={"percentile": 99.5, "year": "2024-25"})
        self.assertEqual(r.json()["simulation"]["final"]["institute_code"], "02002")

    def test_simulate_validation(self):
        d = self.student("simbad")
        self.client.put("/api/admission/option-form", headers=self.h(d), json={"choices": FORM})
        self.assertEqual(self.client.post("/api/admission/simulate", headers=self.h(d), json={"percentile": 120}).status_code, 422)
        self.assertEqual(self.client.post("/api/admission/simulate", headers=self.h(d), json={"year": "1999-00"}).status_code, 400)

    def test_costs(self):
        d = self.student("costok", category="OBC")
        self.assertEqual(self.client.post("/api/admission/costs", headers=self.h(d), json={}).status_code, 400)
        code = sorted(cost_calc._fee_records())[0]
        r = self.client.post("/api/admission/costs", headers=self.h(d), json={
            "institute_codes": [code, "99999"], "income_band": "upto_8", "female": True, "hostel_mess": 60000})
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        rows = {c["institute_code"]: c for c in body["colleges"]}
        self.assertTrue(rows[code]["fee_available"] and rows[code]["cheapest"])
        self.assertFalse(rows["99999"]["fee_available"])
        self.assertTrue(rows["99999"]["note"])
        self.assertIn("girls_obc_sebc_ews", [s["id"] for s in body["schemes"]])
        self.assertIn("mahadbt", body["disclaimer"].lower())
        bad = self.client.post("/api/admission/costs", headers=self.h(d), json={"institute_codes": [code], "income_band": "lots"})
        self.assertEqual(bad.status_code, 422)
