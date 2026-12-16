# -*- coding: utf-8 -*-
"""True 4-year cost of a college: FRA-approved fees, minus the one fee scheme a student qualifies for,
plus the living costs the student enters.

Fees come only from colleges with a real FRA fee record (tuition and development split, year, source).
Colleges without one are returned with fee_available = false; nothing is estimated for them.
Scheme rules live in admiro_backend/content/fee_schemes.json and are shown as estimates to confirm on
MahaDBT — the portal and the college decide eligibility, not Admiro.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from admiro_backend.services.admission.simulator import category_base

ROOT = Path(__file__).resolve().parents[3]
SCHEMES_PATH = ROOT / "admiro_backend" / "content" / "fee_schemes.json"
MASTER_METRICS_PATH = ROOT / "data" / "maharashtra_colleges_master_metrics.json"
YEARS = 4


@lru_cache(maxsize=1)
def schemes_doc() -> Dict[str, Any]:
    return json.loads(SCHEMES_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _fee_records() -> Dict[str, Dict[str, Any]]:
    """Only real per-college fee records (no benchmarks or averages)."""
    try:
        raw = json.loads(MASTER_METRICS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    items = raw.values() if isinstance(raw, dict) else raw
    out = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        fee = item.get("fee_data") or {}
        if fee.get("total_annual_fee") and fee.get("annual_tuition_fee") is not None and fee.get("source_citation"):
            out[str(item.get("institute_code") or "").zfill(5)] = {"name": item.get("institute_name"), **fee}
    return out


def fee_record(code: str) -> Optional[Dict[str, Any]]:
    return _fee_records().get(str(code or "").zfill(5))


def eligible_schemes(category: Optional[str], income_lakh: Optional[float], female: bool, tfws_seat: bool) -> List[Dict[str, Any]]:
    base = category_base(category)
    out = []
    for s in schemes_doc()["schemes"]:
        if s.get("requires_tfws_seat") and not tfws_seat:
            continue
        if s.get("female_only") and not female:
            continue
        if "*" not in s["categories"] and base not in s["categories"]:
            continue
        if income_lakh is None or income_lakh > float(s["max_income_lakh"]):
            continue
        out.append(s)
    return out


def _money(x: float) -> int:
    return int(round(x))


def college_cost(code: str, schemes: List[Dict[str, Any]], living_per_year: Dict[str, float], lang: str) -> Dict[str, Any]:
    rec = fee_record(code)
    living = {k: max(0.0, float(v or 0)) for k, v in living_per_year.items()}
    living_year = sum(living.values())
    if not rec:
        return {"institute_code": str(code).zfill(5), "fee_available": False, "living_per_year": _money(living_year)}
    tuition = float(rec.get("annual_tuition_fee") or 0)
    development = float(rec.get("development_fee") or 0)
    total = float(rec["total_annual_fee"])
    other = max(0.0, total - tuition - development)

    def concession(s: Dict[str, Any]) -> float:
        return tuition * float(s["tuition_share"]) + development * float(s["development_share"])

    best = max(schemes, key=concession) if schemes else None
    saved_year = concession(best) if best else 0.0
    fees_year = total - saved_year
    return {
        "institute_code": str(code).zfill(5),
        "institute_name": rec.get("name"),
        "fee_available": True,
        "fee_year": rec.get("academic_year"),
        "fee_source": rec.get("source_citation"),
        "fra_fee_per_year": _money(total),
        "tuition_per_year": _money(tuition),
        "development_per_year": _money(development),
        "other_fees_per_year": _money(other),
        "scheme": {"id": best["id"], "name": best["name"].get(lang) or best["name"]["en"],
                   "saving_per_year": _money(saved_year)} if best else None,
        "fees_you_pay_per_year": _money(fees_year),
        "living_per_year": _money(living_year),
        "total_per_year": _money(fees_year + living_year),
        "total_4_years": _money((fees_year + living_year) * YEARS),
        "saving_4_years": _money(saved_year * YEARS),
        "full_fee_4_years": _money(total * YEARS),
    }
