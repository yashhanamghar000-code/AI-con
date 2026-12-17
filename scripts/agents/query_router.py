"""Deterministic intent router. Language models are not used for routing so that behaviour is testable.

Pipeline position: intent -> entity resolution -> context retrieval -> source selection -> agent -> evidence validation.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

GUIDANCE_FILE = Path(__file__).resolve().parents[2] / "data" / "admission_guidance.json"

# (intent, patterns). Order = priority: the first intent with a hit wins unless a higher score exists.
_RULES: List[tuple] = [
    ("admission_guidance", [r"\bcap\b.*\b(process|rounds?|form|works?)\b", r"\b(admission|counsell?ing) process\b",
                            r"\bdocuments?\b", r"\boption form\b", r"\bchoice codes?\b", r"\bhow (do|to) (i )?(apply|register)\b",
                            r"\b(freeze|float|slide|betterment)\b", r"\bfirst preference\b", r"\bhome university\b",
                            r"\b(who|eligib\w*)\b.*\btfws\b", r"\btfws\b.*\beligib\w*", r"\bhow many (cap )?rounds\b",
                            r"फ्रीझ|फ्रीज|फ़्रीज़|फ्लोट|फ़्लोट|स्लाइड|पहिली पसंती|पहली पसंद|होम यु|होम यू|कागदपत्र|दस्तावेज|पात्र"]),
    ("comparison", [r"\bcompare\b", r"\bversus\b", r"\bvs\.?\b", r"\bbetter than\b", r"\bdifference between\b"]),
    ("admission_chance", [r"\bcan i get\b", r"\bchances? (of|for|at)\b", r"\bwill i get\b", r"\bam i eligible\b",
                          r"\bpredict\w*\b", r"\bexpected cutoff\b"]),
    ("placement", [r"\bplacements?\b", r"\bpackages?\b", r"\bsalary\b", r"\bctc\b", r"\brecruiters?\b", r"\blpa\b"]),
    ("college_info", [r"\bhostel\b", r"\bnaac\b", r"\bnba\b", r"\bnirf\b", r"\branking\b", r"\bfees?\b", r"\bscholarship\b",
                      r"\bfacilit\w+\b", r"\bcampus\b", r"\baccredit\w+\b", r"\bautonom\w+\b", r"\babout\b", r"\btell me\b"]),
    ("cutoff", [r"\bcut[- ]?offs?\b", r"\bclosing (rank|percentile)\b", r"\bpercentile\b", r"\bmerit\b"]),
    ("counselling", [r"\bshould i\b", r"\bwhich (branch|college)\b", r"\badvice\b", r"\bsuggest\b", r"\brecommend\b", r"\bconfused\b"]),
]


@dataclass
class Route:
    intent: str
    confidence: float
    matched: List[str]


def route(question: str) -> Route:
    q = (question or "").lower()
    best: Optional[Route] = None
    for intent, pats in _RULES:
        hits = [p for p in pats if re.search(p, q)]
        if hits:
            conf = min(0.95, 0.6 + 0.15 * len(hits))
            if best is None or conf > best.confidence:
                best = Route(intent, conf, hits)
    return best or Route("general", 0.3, [])


class AdmissionGuidance:
    """Static, source-attributed process guidance. Never contains dates; says so explicitly."""

    def __init__(self, path: Path = GUIDANCE_FILE):
        self.data: Dict[str, Any] = json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).exists() else {}

    def lookup(self, question: str, lang: str = "en") -> Optional[Dict[str, Any]]:
        """Best-matching topic. ``lang`` (mr | hi) uses the topic's translated title/steps/caveat when present."""
        q = (question or "").lower()
        topics = self.data.get("topics", {})
        best, best_n = None, 0
        for key, t in topics.items():
            n = sum(1 for k in t.get("keywords", []) if k in q)
            if n > best_n:
                best, best_n = key, n
        if not best:
            return None
        t, meta = topics[best], self.data.get("meta", {})
        footer = ("Dates, fees and seat matrices change every year; I don't state them here. "
                  "Check the official portal for the current schedule: {url}")
        if lang != "en" and (t.get("i18n") or {}).get(lang):
            t = {**t, **t["i18n"][lang]}
            footer = (meta.get("footer_i18n") or {}).get(lang, footer)
        lines = [f"**{t['title']}**"] + [f"{i}. {s}" for i, s in enumerate(t["steps"], 1)]
        if t.get("caveat"):
            lines.append(f"_{t['caveat']}_")
        lines.append(footer.format(url=meta.get("source_url", "")))
        return {"topic": best, "answer": "\n".join(lines),
                "source": meta.get("source"), "source_url": meta.get("source_url"), "last_reviewed": meta.get("last_reviewed")}
