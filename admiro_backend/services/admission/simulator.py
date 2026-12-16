# -*- coding: utf-8 -*-
"""CAP round simulator: which option-form choice a student would have got in each round of a past year.

The rule is the one CAP uses for one candidate: in each round you are allotted the highest choice on your
list whose seat you are eligible for (your percentile is at or above that round's closing percentile).
If you keep floating, a later round can only move you up your list, never down.

Only official, round-wise closing percentiles from the CET Cell cutoff lists are used (each with its
evidence id). Seats counted for a student:
  * their own category and open merit (reserved-category students are also considered for open seats),
  * State Level and Other-Than-Home-University seats (Home-University seats could only help, but we do
    not know the student's home university, so we leave them out — the result is on the safe side),
  * ladies seats for female students.
This is a simulation of a past year, not a prediction: real cutoffs move every year.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[3]
CUTOFF_DIR = ROOT / "cutoffs" / "phase3_final_staging"
TOUGHER_SHIFT = 1.0      # percentile points added to every cutoff for the "tougher year" run
BORDERLINE_GAP = 0.5     # a seat won by less than this margin is a close call
_YEAR_RE = re.compile(r"^\d{4}-\d{2}$")
_BASES = ("OPEN", "OBC", "SEBC", "SC", "ST", "VJ", "NT1", "NT2", "NT3", "EWS")


def available_years() -> List[str]:
    if not CUTOFF_DIR.exists():
        return []
    return sorted((p.name for p in CUTOFF_DIR.iterdir() if p.is_dir() and _YEAR_RE.match(p.name)), reverse=True)


@lru_cache(maxsize=4096)
def _college(year: str, code: str) -> Optional[Dict[str, Any]]:
    if not _YEAR_RE.match(year) or not re.fullmatch(r"\d{5}", code or ""):
        return None
    path = CUTOFF_DIR / year / f"{code}.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def category_base(category: Optional[str]) -> str:
    """'GOPENS' / 'OPEN' / 'General' -> 'OPEN'; 'GOBCS' -> 'OBC'; 'EWS' -> 'EWS'."""
    c = re.sub(r"[^A-Z0-9]", "", (category or "OPEN").upper())
    if c in ("GENERAL", "GEN"):
        return "OPEN"
    if c in _BASES:
        return c
    m = re.fullmatch(r"(?:DEF|PWD)?[GL]?(OPEN|OBC|SEBC|SC|ST|VJ|NT1|NT2|NT3|EWS)[SHO]?", c)
    return m.group(1) if m else "OPEN"


def seat_codes(category: Optional[str], female: bool = False) -> Tuple[str, ...]:
    """CAP category codes a student can be allotted on, own category first, then open merit."""
    base = category_base(category)
    bases = [base] + (["OPEN"] if base != "OPEN" else [])
    out: List[str] = []
    for b in bases:
        if b == "EWS":
            out.append("EWS")
            continue
        prefixes = ("G", "L") if female else ("G",)
        for p in prefixes:
            out += [f"{p}{b}S", f"{p}{b}O"]
    return tuple(dict.fromkeys(out))


def _branch_record(college: Dict[str, Any], branch: str, choice_code: Optional[str]) -> Optional[Dict[str, Any]]:
    branches = college.get("branches") or []
    cc = re.sub(r"\D", "", choice_code or "")[:9]
    if len(cc) == 9:
        for b in branches:
            if str(b.get("course_code") or "").startswith(cc):
                return b
    want = re.sub(r"\s+", " ", (branch or "").strip().lower())
    for b in branches:
        if re.sub(r"\s+", " ", str(b.get("branch") or "").strip().lower()) == want:
            return b
    return None


def closing_for(year: str, choice: Dict[str, Any], codes: Tuple[str, ...]) -> Dict[int, Dict[str, Any]]:
    """{round: {"closing": pct, "category": code, "evidence_id": ...}} — the easiest seat open to the student."""
    college = _college(year, str(choice.get("institute_code") or "").zfill(5))
    if not college:
        return {}
    rec = _branch_record(college, str(choice.get("branch") or ""), choice.get("choice_code"))
    if not rec:
        return {}
    best: Dict[int, Dict[str, Any]] = {}
    for cat in rec.get("categories") or []:
        if cat.get("category") not in codes:
            continue
        for row in cat.get("cutoffs") or []:
            try:
                rnd, pct = int(row.get("round")), float(row.get("closing_percentile"))
            except (TypeError, ValueError):
                continue
            if rnd not in best or pct < best[rnd]["closing"]:
                best[rnd] = {"closing": pct, "category": cat.get("category"), "evidence_id": row.get("evidence_id")}
    return best


def simulate(choices: List[Dict[str, Any]], percentile: float, category: Optional[str], year: str,
             female: bool = False, shift: float = 0.0) -> Dict[str, Any]:
    """Round-by-round result for one reference year. `shift` raises every cutoff (tougher-year run)."""
    codes = seat_codes(category, female)
    table = [closing_for(year, c, codes) for c in choices]
    rounds = sorted({r for t in table for r in t})
    current: Optional[int] = None  # 0-based index into choices
    out_rounds = []
    for rnd in rounds:
        eligible = None
        for i, t in enumerate(table):
            row = t.get(rnd)
            if row and percentile >= min(100.0, row["closing"] + shift):
                eligible = i
                break
        upgraded = eligible is not None and (current is None or eligible < current)
        if upgraded:
            current = eligible
        entry: Dict[str, Any] = {"round": rnd, "preference_no": None if current is None else current + 1,
                                 "upgraded": bool(upgraded)}
        if current is not None:
            c, row = choices[current], table[current].get(rnd)
            entry.update({"institute_code": c.get("institute_code"), "institute_name": c.get("institute_name"),
                          "branch": c.get("branch"), "choice_code": c.get("choice_code")})
            if row:  # closing of the seat held this round (absent when the seat is carried from an earlier round)
                closing = round(min(100.0, row["closing"] + shift), 4)
                entry.update({"closing_percentile": closing, "margin": round(percentile - closing, 2),
                              "seat_category": row["category"], "evidence_id": row["evidence_id"]})
        out_rounds.append(entry)
    final = out_rounds[-1] if out_rounds and out_rounds[-1]["preference_no"] else None
    return {
        "year": year,
        "rounds": out_rounds,
        "final": final,
        "first_seat_round": next((r["round"] for r in out_rounds if r["preference_no"]), None),
        "auto_freeze_round": next((r["round"] for r in out_rounds if r["preference_no"] == 1), None),
        "choices_without_data": sum(1 for t in table if not t),
        "seat_codes": list(codes),
    }
