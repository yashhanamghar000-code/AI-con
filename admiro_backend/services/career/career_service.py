# -*- coding: utf-8 -*-
"""
Career tools: engineering-branch aptitude test, branch comparison and MHT-CET practice tests.

Content lives in ``admiro_backend/content/*.json`` (question banks and branch data in en / mr / hi).
Answer keys never leave the server until a test is submitted; a practice test is bound to its user
and expires (cache entry), so answers cannot be fished out by re-requesting the same test.
"""

from __future__ import annotations

import json
import random
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from admiro_backend.core.exceptions import EntityNotFoundError, ValidationError

CONTENT_DIR = Path(__file__).resolve().parents[2] / "content"
LANGS = ("en", "mr", "hi")
PRACTICE_TTL_SECONDS = 3 * 3600

# How much each ability dimension matters for a branch family (weights sum to 1).
_FAMILY_ABILITY = {
    "computer": {"logical": 0.5, "numerical": 0.35, "spatial": 0.15, "mechanical": 0.0},
    "electronics": {"logical": 0.3, "numerical": 0.35, "spatial": 0.1, "mechanical": 0.25},
    "electrical": {"logical": 0.25, "numerical": 0.35, "spatial": 0.0, "mechanical": 0.4},
    "mechanical": {"logical": 0.0, "numerical": 0.2, "spatial": 0.3, "mechanical": 0.5},
    "civil": {"logical": 0.0, "numerical": 0.25, "spatial": 0.5, "mechanical": 0.25},
    "chemical": {"logical": 0.35, "numerical": 0.45, "spatial": 0.0, "mechanical": 0.2},
}
INTEREST_WEIGHT = 0.55

_TEXT = {
    "reason_interest": {"en": "You enjoy {family}.", "mr": "तुम्हाला {family} आवडते.", "hi": "आपको {family} पसंद है।"},
    "reason_strength": {"en": "Strong in {dims}.", "mr": "{dims} मध्ये चांगले.", "hi": "{dims} में मज़बूत।"},
    "reason_demand": {"en": "High future demand.", "mr": "भविष्यात मोठी मागणी.", "hi": "भविष्य में अधिक माँग।"},
    "and": {"en": " and ", "mr": " आणि ", "hi": " और "},
    "disclaimer": {
        "en": "This test is a guide, not a verdict. Combine it with your interests, CET score and a talk with a counsellor.",
        "mr": "ही चाचणी मार्गदर्शनासाठी आहे, अंतिम निर्णय नाही. तुमची आवड, सीईटी स्कोअर आणि समुपदेशकाशी चर्चा यांच्यासोबत विचार करा.",
        "hi": "यह टेस्ट मार्गदर्शन है, अंतिम फ़ैसला नहीं। अपनी रुचि, सीईटी स्कोर और काउंसलर से बातचीत के साथ इसे देखें।",
    },
}


@lru_cache(maxsize=8)
def _load(name: str) -> Dict[str, Any]:
    with open(CONTENT_DIR / name, encoding="utf-8") as fh:
        return json.load(fh)


def _lang(lang: Optional[str]) -> str:
    return lang if lang in LANGS else "en"


def _pick(obj: Any, lang: str) -> Any:
    """Localised value of an {en, mr, hi} dict (falls back to English)."""
    if isinstance(obj, dict) and "en" in obj:
        return obj.get(lang) or obj["en"]
    return obj


class CareerService:
    def __init__(self, db_manager, cache=None):
        self.db = db_manager
        self._cache = cache

    @property
    def cache(self):
        if self._cache is None:
            try:
                from scripts.cache_service import get_cache_service
            except ImportError:  # pragma: no cover
                from cache_service import get_cache_service
            self._cache = get_cache_service()
        return self._cache

    # ================================================================ aptitude
    def aptitude_questions(self, lang: str = "en") -> Dict[str, Any]:
        lang = _lang(lang)
        bank = _load("aptitude_questions.json")
        questions = []
        for q in bank["questions"]:
            item = {"id": q["id"], "kind": q["kind"], "text": _pick(q["text"], lang)}
            if q["kind"] == "ability":
                item["dimension"] = q["dimension"]
                item["options"] = [_pick(o, lang) for o in q["options"]]
            else:
                item["family"] = q["family"]
            questions.append(item)
        return {
            "language": lang,
            "questions": questions,
            "likert": [{"value": item["value"], "label": _pick(item, lang)} for item in bank["likert"]],
            "dimensions": {k: _pick(v, lang) for k, v in bank["dimensions"].items()},
            "families": {k: _pick(v, lang) for k, v in bank["families"].items()},
            "estimated_minutes": 10,
        }

    def score_aptitude(self, answers: Dict[str, int], lang: str = "en") -> Dict[str, Any]:
        lang = _lang(lang)
        bank = _load("aptitude_questions.json")
        by_id = {q["id"]: q for q in bank["questions"]}
        unknown = [k for k in answers if k not in by_id]
        if unknown:
            raise ValidationError(f"Unknown question ids: {', '.join(sorted(unknown)[:5])}")

        ability: Dict[str, List[int]] = {d: [0, 0] for d in bank["dimensions"]}
        interest: Dict[str, List[float]] = {f: [] for f in bank["families"]}
        for q in bank["questions"]:
            given = answers.get(q["id"])
            if q["kind"] == "ability":
                ability[q["dimension"]][1] += 1
                if isinstance(given, int) and given == q["answer"]:
                    ability[q["dimension"]][0] += 1
            elif isinstance(given, int) and 1 <= given <= 5:
                interest[q["family"]].append(given)

        answered = sum(1 for q in bank["questions"] if isinstance(answers.get(q["id"]), int))
        if answered < len(bank["questions"]) * 0.6:
            raise ValidationError("Please answer at least 60% of the questions to get a reliable result.")

        ability_pct = {d: round(100 * c / t) if t else 0 for d, (c, t) in ability.items()}
        interest_pct = {f: round(100 * (sum(v) / len(v) - 1) / 4) if v else 0 for f, v in interest.items()}

        branches = _load("branches.json")["branches"]
        dims = bank["dimensions"]
        fams = bank["families"]
        ranked = []
        for b in branches:
            weights = _FAMILY_ABILITY.get(b["family"], {})
            ability_mix = sum(ability_pct.get(d, 0) * w for d, w in weights.items())
            # Small nudges inside a family: maths-heavy / coding-heavy branches lean on numerical / logical.
            nudge = (b.get("maths_intensity", 3) - 3) * (ability_pct.get("numerical", 0) - 50) / 100 + \
                    (b.get("coding_intensity", 3) - 3) * (ability_pct.get("logical", 0) - 50) / 100
            fit = INTEREST_WEIGHT * interest_pct.get(b["family"], 0) + (1 - INTEREST_WEIGHT) * ability_mix + nudge
            raw_fit = fit
            fit = max(0, min(100, round(fit)))
            reasons = []
            if interest_pct.get(b["family"], 0) >= 60:
                reasons.append(_TEXT["reason_interest"][lang].format(family=_pick(fams[b["family"]], lang).lower()
                                                                     if lang == "en" else _pick(fams[b["family"]], lang)))
            strong = [d for d, w in sorted(weights.items(), key=lambda kv: -kv[1]) if w >= 0.25 and ability_pct.get(d, 0) >= 60]
            if strong:
                reasons.append(_TEXT["reason_strength"][lang].format(
                    dims=_TEXT["and"][lang].join(_pick(dims[d], lang) for d in strong[:2])))
            if b.get("future_demand", 0) >= 5:
                reasons.append(_TEXT["reason_demand"][lang])
            ranked.append({"branch_id": b["id"], "name": _pick(b["name"], lang), "family": b["family"],
                           "fit": fit, "reasons": reasons, "_raw": raw_fit})
        ranked.sort(key=lambda r: -r["_raw"])
        for r in ranked:
            r.pop("_raw", None)

        top_dim = max(ability_pct, key=lambda d: ability_pct[d])
        top_family = max(interest_pct, key=lambda f: interest_pct[f])
        return {
            "language": lang,
            "answered": answered,
            "total_questions": len(bank["questions"]),
            "ability": [{"id": d, "label": _pick(dims[d], lang), "percent": p} for d, p in ability_pct.items()],
            "interest": [{"id": f, "label": _pick(fams[f], lang), "percent": p}
                         for f, p in sorted(interest_pct.items(), key=lambda kv: -kv[1])],
            "branches": ranked,
            "top_strength": {"id": top_dim, "label": _pick(dims[top_dim], lang)},
            "top_interest": {"id": top_family, "label": _pick(fams[top_family], lang)},
            "disclaimer": _TEXT["disclaimer"][lang],
        }

    def submit_aptitude(self, user_id: str, answers: Dict[str, int], lang: str = "en",
                        profile_repo=None) -> Dict[str, Any]:
        result = self.score_aptitude(answers, lang)
        attempt_id = f"apt_{secrets.token_urlsafe(10)}"
        # Store language-neutral answers so the result can be re-rendered in any language later.
        self.db.save_assessment({"id": attempt_id, "user_id": user_id, "kind": "aptitude",
                                 "score": result["branches"][0]["fit"] if result["branches"] else None,
                                 "max_score": 100, "result": {"answers": answers}})
        if profile_repo is not None:
            try:  # personalises chat answers (context builder reads aptitude_results)
                profile = profile_repo.get_by_user_id(user_id) or {"user_id": user_id}
                profile.pop("is_new_profile", None)
                profile["aptitude_results"] = {
                    "category_percentages": {a["id"]: a["percent"] for a in result["ability"]},
                    "interest_percentages": {i["id"]: i["percent"] for i in result["interest"]},
                    "top_branches": [b["branch_id"] for b in result["branches"][:3]],
                    "attempt_id": attempt_id,
                }
                profile_repo.upsert(user_id, profile)
            except Exception:  # profile sync is a bonus; the result is already saved
                pass
        return {**result, "attempt_id": attempt_id}

    def latest_aptitude(self, user_id: str, lang: str = "en") -> Optional[Dict[str, Any]]:
        rows = self.db.list_assessments(user_id, kind="aptitude", limit=1)
        if not rows:
            return None
        answers = (rows[0].get("result") or {}).get("answers") or {}
        try:
            result = self.score_aptitude({k: int(v) for k, v in answers.items()}, lang)
        except ValidationError:
            return None
        return {**result, "attempt_id": rows[0]["id"], "taken_at": rows[0].get("created_at")}

    # ================================================================ branches
    def branches(self, lang: str = "en") -> Dict[str, Any]:
        lang = _lang(lang)
        data = _load("branches.json")
        out = []
        for b in data["branches"]:
            item = {k: _pick(v, lang) for k, v in b.items() if k not in ("cap_keywords",)}
            out.append(item)
        return {"language": lang, "note": _pick(data["note"], lang), "branches": out}

    # ================================================================ practice
    def practice_meta(self, lang: str = "en") -> Dict[str, Any]:
        lang = _lang(lang)
        bank = _load("practice_questions.json")
        counts: Dict[str, int] = {}
        for q in bank["questions"]:
            counts[q["subject"]] = counts.get(q["subject"], 0) + 1
        return {
            "language": lang,
            "subjects": [{"id": k, "label": _pick(v, lang), "marks_per_question": v["marks_per_question"],
                          "available": counts.get(k, 0)} for k, v in bank["subjects"].items()],
            "question_language": "en",
            "presets": [
                {"id": "quick", "subject": "mixed", "count": 15, "minutes": 20},
                {"id": "physics", "subject": "physics", "count": 15, "minutes": 20},
                {"id": "chemistry", "subject": "chemistry", "count": 15, "minutes": 20},
                {"id": "mathematics", "subject": "mathematics", "count": 15, "minutes": 30},
                {"id": "full", "subject": "mixed", "count": 45, "minutes": 60},
            ],
        }

    def start_practice(self, user_id: str, subject: str = "mixed", count: int = 15,
                       weak_topics_first: bool = False) -> Dict[str, Any]:
        bank = _load("practice_questions.json")
        if subject not in ("mixed", *bank["subjects"]):
            raise ValidationError("Unknown subject. Use physics, chemistry, mathematics or mixed.")
        count = max(5, min(int(count or 15), 45))
        pool = [q for q in bank["questions"] if subject == "mixed" or q["subject"] == subject]
        rng = random.SystemRandom()
        if subject == "mixed":
            per = {s: [q for q in pool if q["subject"] == s] for s in bank["subjects"]}
            for qs in per.values():
                rng.shuffle(qs)
            chosen, i = [], 0
            while len(chosen) < count and any(per.values()):
                s = list(bank["subjects"])[i % len(bank["subjects"])]
                if per[s]:
                    chosen.append(per[s].pop())
                i += 1
        else:
            if weak_topics_first:
                weak = set(self._weak_topics(user_id))
                rng.shuffle(pool)
                pool.sort(key=lambda q: 0 if q["topic"] in weak else 1)
                chosen = pool[:count]
            else:
                chosen = rng.sample(pool, min(count, len(pool)))
        minutes = max(5, round(sum(2 if q["subject"] == "mathematics" else 1.2 for q in chosen)))
        test_id = f"pt_{secrets.token_urlsafe(12)}"
        if self.cache is None:
            raise ValidationError("Practice tests are unavailable right now.")
        self.cache.set(f"practice:{test_id}", {"user_id": user_id, "ids": [q["id"] for q in chosen],
                                               "subject": subject, "minutes": minutes},
                       ttl_seconds=PRACTICE_TTL_SECONDS)
        topics = bank["topics"]
        return {
            "test_id": test_id,
            "subject": subject,
            "minutes": minutes,
            "question_language": "en",
            "questions": [{"id": q["id"], "subject": q["subject"], "topic": q["topic"],
                           "topic_label": topics.get(q["topic"], {}).get("en", q["topic"]),
                           "difficulty": q["difficulty"], "text": q["text"], "options": q["options"],
                           "marks": bank["subjects"][q["subject"]]["marks_per_question"]} for q in chosen],
        }

    def submit_practice(self, user_id: str, test_id: str, answers: Dict[str, Optional[int]],
                        time_taken_seconds: Optional[int] = None, lang: str = "en") -> Dict[str, Any]:
        lang = _lang(lang)
        entry = self.cache.get(f"practice:{test_id}") if (self.cache and test_id) else None
        if not entry or entry.get("user_id") != user_id:
            raise EntityNotFoundError("This practice test has expired. Start a new one.")
        self.cache.delete(f"practice:{test_id}")  # one submission per test
        bank = _load("practice_questions.json")
        by_id = {q["id"]: q for q in bank["questions"]}
        topics, subjects = bank["topics"], bank["subjects"]

        score = max_score = 0
        correct = wrong = skipped = 0
        per_topic: Dict[str, List[int]] = {}
        per_subject: Dict[str, List[int]] = {}
        review = []
        for qid in entry["ids"]:
            q = by_id.get(qid)
            if not q:
                continue
            marks = subjects[q["subject"]]["marks_per_question"]
            max_score += marks
            given = answers.get(qid)
            ok = isinstance(given, int) and given == q["answer"]
            if given is None:
                skipped += 1
            elif ok:
                correct += 1
                score += marks  # MHT-CET has no negative marking
            else:
                wrong += 1
            per_topic.setdefault(q["topic"], [0, 0])
            per_topic[q["topic"]][1] += 1
            per_subject.setdefault(q["subject"], [0, 0, 0, 0])  # correct, total, score, max
            per_subject[q["subject"]][1] += 1
            per_subject[q["subject"]][3] += marks
            if ok:
                per_topic[q["topic"]][0] += 1
                per_subject[q["subject"]][0] += 1
                per_subject[q["subject"]][2] += marks
            review.append({"id": qid, "subject": q["subject"], "topic": q["topic"],
                           "topic_label": _pick(topics.get(q["topic"], {}), lang) or q["topic"],
                           "text": q["text"], "options": q["options"], "your_answer": given,
                           "correct_answer": q["answer"], "is_correct": ok, "explanation": q.get("explanation")})

        topic_rows = [{"topic": t, "label": _pick(topics.get(t, {}), lang) or t, "correct": c, "total": n,
                       "accuracy": round(100 * c / n)} for t, (c, n) in per_topic.items()]
        topic_rows.sort(key=lambda r: (r["accuracy"], -r["total"]))
        weak = [r for r in topic_rows if r["accuracy"] < 60]
        result = {
            "test_id": test_id,
            "score": score,
            "max_score": max_score,
            "percent": round(100 * score / max_score) if max_score else 0,
            "correct": correct, "wrong": wrong, "skipped": skipped,
            "time_taken_seconds": time_taken_seconds,
            "minutes_allowed": entry.get("minutes"),
            "subjects": [{"id": s, "label": _pick(subjects[s], lang), "correct": v[0], "total": v[1],
                          "score": v[2], "max_score": v[3]} for s, v in per_subject.items()],
            "topics": topic_rows,
            "weak_topics": weak[:5],
            "review": review,
        }
        self.db.save_assessment({"id": f"pa_{secrets.token_urlsafe(10)}", "user_id": user_id, "kind": "practice",
                                 "score": score, "max_score": max_score,
                                 "result": {k: v for k, v in result.items() if k != "review"}})
        return result

    def practice_history(self, user_id: str, limit: int = 10) -> Dict[str, Any]:
        rows = self.db.list_assessments(user_id, kind="practice", limit=limit)
        attempts = [{"id": r["id"], "score": r.get("score"), "max_score": r.get("max_score"),
                     "percent": (r.get("result") or {}).get("percent"),
                     "subject_breakdown": (r.get("result") or {}).get("subjects"),
                     "taken_at": r.get("created_at")} for r in rows]
        return {"attempts": attempts, "weak_topics": self._weak_topics(user_id)}

    def _weak_topics(self, user_id: str) -> List[str]:
        """Topics below 60% accuracy across the last 10 practice attempts."""
        rows = self.db.list_assessments(user_id, kind="practice", limit=10)
        totals: Dict[str, List[int]] = {}
        for r in rows:
            for t in (r.get("result") or {}).get("topics") or []:
                agg = totals.setdefault(t["topic"], [0, 0])
                agg[0] += int(t.get("correct") or 0)
                agg[1] += int(t.get("total") or 0)
        weak = [(t, c / n) for t, (c, n) in totals.items() if n and c / n < 0.6]
        return [t for t, _ in sorted(weak, key=lambda kv: kv[1])]
