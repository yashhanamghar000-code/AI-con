"""Permanent student profile updates made through chat.

Three kinds of student state exist and must not be mixed:
  1. PERMANENT PROFILE  - stored per authenticated user; changed only by validated, explicit statements or the profile form.
  2. CONVERSATION CONTEXT - temporary (last shortlist, pinned college); lives in conversation memory.
  3. CURRENT FILTERS    - per-request query constraints ("under 2 lakh"); never written to the profile.

Only (1) is handled here. A hypothetical ("what if my percentile was 90?") is NOT an update.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

VALID_CATEGORIES = {"OPEN", "OBC", "SC", "ST", "VJ", "NT1", "NT2", "NT3", "SBC", "SEBC", "EWS", "TFWS"}
_HYPOTHETICAL = re.compile(r"\b(if|what if|suppose|assuming|in case|would|were|imagine)\b", re.I)

_PERCENTILE = re.compile(
    r"\b(?:my\s+(?:mht[- ]?cet\s+)?percentile\s+(?:is|was|is now|=)\s*(?:now\s*)?"
    r"|(?:change|update|set|correct)\s+my\s+(?:mht[- ]?cet\s+)?percentile\s+(?:to|as)\s*)"
    r"(\d{1,3}(?:\.\d{1,4})?)", re.I)
_CATEGORY = re.compile(
    r"\b(?:my\s+category\s+(?:is|=)\s*(?:now\s*)?|(?:change|update|set)\s+my\s+category\s+(?:to|as)\s*)"
    r"([A-Za-z0-9]{2,6})\b", re.I)


class ProfileUpdateError(ValueError):
    pass


def extract_update(text: str) -> Dict[str, Any]:
    """Explicit, validated profile statements only. Raises ProfileUpdateError for an invalid value."""
    if not text or _HYPOTHETICAL.search(text):
        return {}
    out: Dict[str, Any] = {}
    m = _PERCENTILE.search(text)
    if m:
        v = float(m.group(1))
        if not 0.0 <= v <= 100.0:
            raise ProfileUpdateError("Percentile must be between 0 and 100.")
        out["percentile"] = v
    m = _CATEGORY.search(text)
    if m:
        cat = m.group(1).upper()
        if cat not in VALID_CATEGORIES:
            raise ProfileUpdateError(f"'{m.group(1)}' is not a recognised category ({', '.join(sorted(VALID_CATEGORIES))}).")
        out["category"] = cat
    return out


def apply_update(profile: Optional[Dict[str, Any]], update: Dict[str, Any]) -> Dict[str, Any]:
    """Return a new profile dict with the update merged into the canonical sections (no mutation)."""
    p = {k: (dict(v) if isinstance(v, dict) else v) for k, v in (profile or {}).items()}
    marks = p.setdefault("marks_info", {})
    acad = p.setdefault("academic_info", {})
    if "percentile" in update:
        marks["mht_cet_percentile"] = update["percentile"]
        marks["percentile"] = update["percentile"]
    if "category" in update:
        acad["category"] = update["category"]
    return p


def missing_fields(profile: Optional[Dict[str, Any]]) -> List[str]:
    """Fields we genuinely do not know. The assistant asks only for these, never for known ones."""
    p = profile or {}
    m, a = p.get("marks_info") or {}, p.get("academic_info") or {}
    missing = []
    if not (m.get("mht_cet_percentile") or m.get("percentile")):
        missing.append("percentile")
    if not (a.get("category") or (p.get("personal_info") or {}).get("category")):
        missing.append("category")
    return missing
