# -*- coding: utf-8 -*-
"""CAP admission tools: option-form builder + checker, allotment (freeze / float / slide) advice, college extras."""
from __future__ import annotations

import csv
import io
import json
import logging
import re
import secrets
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from admiro_backend.core.exceptions import ValidationError
from admiro_backend.services.admission.chance import chance_band, chance_percent
from admiro_backend.services.admission.districts import distance_km
from admiro_backend.services.admission.messages import m

logger = logging.getLogger("admiro.admission")

ROOT = Path(__file__).resolve().parents[3]
MAX_CHOICES = 300
CHOICE_CODE_RE = re.compile(r"^\d{9}T?$")
INVERSION_GAP = 1.5          # percentile points: a choice this much easier than one below it is out of order
FLOAT_MIN_CHANCE = 35        # a higher choice with at least this chance makes floating worthwhile
BUILD_MIX = {"dream": 5, "target": 9, "safe": 6}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _lang(lang: Optional[str]) -> str:
    return lang if lang in ("en", "mr", "hi") else "en"


def _num(v: Any) -> Optional[float]:
    try:
        return None if v is None or v == "" else float(v)
    except (TypeError, ValueError):
        return None


@lru_cache(maxsize=1)
def _directory() -> Dict[str, Dict[str, str]]:
    """Website / phone / email / taluka from the college master directory (covers part of the colleges)."""
    out: Dict[str, Dict[str, str]] = {}
    path = ROOT / "cutoffs" / "raw_extracted" / "V4_daataa" / "college_master_final.csv"
    try:
        with path.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                code = (row.get("institute_code") or "").strip().zfill(5)
                out[code] = {
                    "website": (row.get("directory_website") or row.get("url") or "").strip(),
                    "phone": (row.get("directory_phone") or "").strip(),
                    "email": (row.get("directory_email") or "").strip(),
                    "taluka": (row.get("directory_taluka") or "").strip().title(),
                    "district": (row.get("directory_district") or "").strip().title(),
                    "college_type": (row.get("directory_college_type") or row.get("status") or "").strip(),
                }
    except OSError:
        logger.info("college directory not found at %s", path)
    return out


@lru_cache(maxsize=1)
def _hostel_docs() -> Dict[str, List[Dict[str, str]]]:
    """Official hostel documents (notices / forms) found on college websites, where we crawled them."""
    out: Dict[str, List[Dict[str, str]]] = {}
    folder = ROOT / "cutoffs" / "raw_extracted" / "V4_daataa" / "college_info_v2"
    for p in sorted(folder.glob("*.json")) if folder.exists() else []:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        code = str(d.get("institute_code") or p.name[:5]).zfill(5)
        docs = []
        for doc in d.get("documents") or []:
            url, title = str(doc.get("url") or ""), str(doc.get("title") or "")
            if "hostel" in (url + title).lower() and url.startswith("https://"):
                docs.append({"title": title.rsplit(".", 1)[0].replace("_", " ")[:80], "url": url})
        if docs:
            out[code] = docs[:5]
    return out


class AdmissionService:
    def __init__(self, db, cutoff_service, profile_repo, user_repo, context_builder):
        self.db = db
        self.cutoffs = cutoff_service
        self.profile_repo = profile_repo
        self.user_repo = user_repo
        self.context_builder = context_builder

    @property
    def ph(self) -> str:
        return self.db.ph

    # ------------------------------------------------------------------ helpers
    def context(self, user_id: str) -> Dict[str, Any]:
        profile = self.profile_repo.get_by_user_id(user_id) or {}
        user = self.user_repo.get_by_id(user_id)
        return self.context_builder.build_context(user_id=user_id, profile=profile, user_record=user) or {}

    def _category(self, ctx: Dict[str, Any]) -> str:
        return self.cutoffs._normalize_category(ctx.get("category"))

    def _predict(self, code: str, branch: str, category: str) -> Dict[str, Any]:
        try:
            return self.cutoffs.forecaster.predict(code, branch, category)
        except Exception as e:  # model artifacts missing -> no prediction rather than an error
            logger.debug("prediction failed for %s/%s: %s", code, branch, e)
            return {"status": "unavailable", "predicted_cutoff": None}

    @staticmethod
    def _clean_choice(c: Dict[str, Any]) -> Dict[str, Any]:
        code = str(c.get("institute_code") or "").strip()
        if not code or not str(c.get("branch") or "").strip():
            raise ValidationError("Each option needs an institute code and a branch.")
        return {
            "institute_code": code.zfill(5) if code.isdigit() else code[:12],
            "institute_name": str(c.get("institute_name") or "")[:200],
            "branch": str(c.get("branch") or "")[:120],
            "choice_code": (str(c.get("choice_code") or "").strip().upper() or None),
            "district": str(c.get("district") or "")[:60] or None,
            "category": str(c.get("category") or "")[:12] or None,
        }

    def _evaluate(self, choices: List[Dict[str, Any]], percentile: Optional[float], category: str) -> List[Dict[str, Any]]:
        out = []
        for i, c in enumerate(choices, start=1):
            pred = self._predict(c["institute_code"], c["branch"], c.get("category") or category)
            ch = chance_percent(percentile, pred)
            out.append({**c, "preference_no": i, "predicted_cutoff": pred.get("predicted_cutoff"),
                        "closing_percentile": _num(c.get("closing_percentile")) or (pred.get("history") or [{}])[-1].get("cutoff"),
                        "chance": ch, "band": chance_band(ch)})
        return out

    # ------------------------------------------------------------- option form
    def get_option_form(self, user_id: str, lang: str = "en") -> Dict[str, Any]:
        row = self.db._fetchone(f"SELECT choices, updated_at FROM option_forms WHERE user_id = {self.ph}", (user_id,))
        choices = json.loads(row["choices"]) if row else []
        return {"choices": choices, "updated_at": row["updated_at"] if row else None,
                "audit": self.audit(user_id, choices, lang) if choices else None}

    def save_option_form(self, user_id: str, choices: List[Dict[str, Any]], lang: str = "en") -> Dict[str, Any]:
        if len(choices) > MAX_CHOICES:
            raise ValidationError(f"An option form can have at most {MAX_CHOICES} choices.")
        clean = [self._clean_choice(c) for c in choices]
        now, ph = _now(), self.ph
        payload = json.dumps(clean, ensure_ascii=False)
        if self.db._fetchone(f"SELECT user_id FROM option_forms WHERE user_id = {ph}", (user_id,)):
            self.db._execute(f"UPDATE option_forms SET choices = {ph}, updated_at = {ph} WHERE user_id = {ph}", (payload, now, user_id))
        else:
            self.db._execute(f"INSERT INTO option_forms (user_id, choices, updated_at) VALUES ({ph}, {ph}, {ph})", (user_id, payload, now))
        return {"choices": clean, "updated_at": now, "audit": self.audit(user_id, clean, lang) if clean else None}

    def build_option_form(self, user_id: str, lang: str = "en") -> Dict[str, Any]:
        """Draft an option form from the profile: a dream / target / safe mix, ordered hardest first."""
        lang = _lang(lang)
        ctx = self.context(user_id)
        pct = ctx.get("percentile")
        if pct is None:
            raise ValidationError(m("of.no_percentile", lang))
        category = self._category(ctx)
        branches = [b for b in (ctx.get("preferred_branches") or []) if b][:3] or ["Computer Engineering"]
        locations = [loc for loc in (ctx.get("locations") or []) if loc and "anywhere" not in str(loc).lower()][:2] or [None]
        pool: Dict[tuple, Dict[str, Any]] = {}
        for br in branches:
            for loc in locations:
                for it in self.cutoffs.search_cutoffs(branch=br, category=category, location=loc, percentile=pct, limit=30):
                    ch = it.get("chance_percent")
                    if ch is None:
                        continue
                    key = (it.get("institute_code"), it.get("branch"))
                    pool.setdefault(key, {
                        "institute_code": it.get("institute_code"), "institute_name": it.get("institute_name"),
                        "branch": it.get("branch"), "choice_code": it.get("choice_code"), "district": it.get("district"),
                        "category": it.get("category"), "predicted_cutoff": it.get("predicted_cutoff"),
                        "closing_percentile": it.get("closing_percentile"), "chance": ch, "band": chance_band(ch),
                    })
        items = list(pool.values())
        picked: List[Dict[str, Any]] = []
        for band, n in BUILD_MIX.items():
            group = [x for x in items if x["band"] == band]
            if band == "dream":      # the most reachable dreams first
                group.sort(key=lambda x: -x["chance"])
            else:                    # the strongest colleges within the band first
                group.sort(key=lambda x: -(x["predicted_cutoff"] or 0))
            picked += group[:n]
        if not picked:
            raise ValidationError(m("of.nothing_found", lang))
        picked.sort(key=lambda x: (-(x["predicted_cutoff"] or 0), x["chance"]))
        for i, x in enumerate(picked, start=1):
            x["preference_no"] = i
        return {"choices": picked, "audit": self._audit_evaluated(picked, pct, lang), "saved": False}

    def audit(self, user_id: str, choices: List[Dict[str, Any]], lang: str = "en") -> Dict[str, Any]:
        lang = _lang(lang)
        ctx = self.context(user_id)
        clean = [self._clean_choice(c) for c in choices][:MAX_CHOICES]
        evaluated = self._evaluate(clean, ctx.get("percentile"), self._category(ctx))
        return self._audit_evaluated(evaluated, ctx.get("percentile"), lang)

    def _audit_evaluated(self, ev: List[Dict[str, Any]], pct: Optional[float], lang: str) -> Dict[str, Any]:
        checks: List[Dict[str, str]] = []

        def add(cid: str, status: str, key: str, **kw):
            checks.append({"id": cid, "status": status, "message": m(key, lang, **kw)})

        if not ev:
            add("empty", "fail", "of.empty")
        else:
            if pct is None:
                add("percentile", "warn", "of.no_percentile")
            first = ev[0]
            name = first.get("institute_name") or first["institute_code"]
            if first.get("chance") is not None and first["chance"] >= 85 and len(ev) > 1:
                add("first", "warn", "of.first_safe", name=name)
            elif first.get("chance") is not None:
                add("first", "ok", "of.first_ok")

            known = [x for x in ev if x.get("chance") is not None]
            safe = [x for x in known if x["chance"] >= 80]
            if known and all(x["chance"] < 40 for x in known):
                add("all_dream", "fail", "of.all_dream")
            elif known and not safe:
                add("safe", "fail", "of.no_safe")
            elif safe:
                add("safe", "ok", "of.safe_ok", n=len(safe))

            inversions = 0
            for i, a in enumerate(ev):
                da = a.get("predicted_cutoff") or a.get("closing_percentile")
                if da is None:
                    continue
                for b in ev[i + 1:]:
                    db = b.get("predicted_cutoff") or b.get("closing_percentile")
                    if db is not None and db - da >= INVERSION_GAP:
                        inversions += 1
                        if inversions <= 3:
                            add(f"order_{a['preference_no']}_{b['preference_no']}", "warn", "of.inversion",
                                low=a.get("institute_name") or a["institute_code"], high=b.get("institute_name") or b["institute_code"],
                                a=a["preference_no"], b=b["preference_no"])
                        break
            if inversions == 0 and len(known) >= 2:
                add("order", "ok", "of.order_ok")

            seen: Dict[tuple, List[int]] = {}
            for x in ev:
                seen.setdefault((x["institute_code"], x["branch"].lower()), []).append(x["preference_no"])
            for (code, br), nos in seen.items():
                if len(nos) > 1:
                    nm = next((x.get("institute_name") for x in ev if x["institute_code"] == code), code) or code
                    add(f"dup_{code}_{br}", "fail", "of.duplicate", name=f"{nm} · {br}", list=", ".join(map(str, nos)))

            if len(ev) < 10:
                add("few", "warn", "of.few", n=len(ev))
            bad_codes = sum(1 for x in ev if not CHOICE_CODE_RE.match(str(x.get("choice_code") or "")))
            if bad_codes:
                add("codes", "warn", "of.code_missing", n=bad_codes)
            unknown = len(ev) - len(known)
            if unknown:
                add("unknown", "warn", "of.unknown_chance", n=unknown)

        statuses = {c["status"] for c in checks}
        overall = "fail" if "fail" in statuses else ("warn" if "warn" in statuses else "ok")
        bands = {b: sum(1 for x in ev if x.get("band") == b) for b in ("dream", "target", "safe", "unknown")}
        return {"overall": overall, "checks": checks, "bands": bands, "choices": ev,
                "disclaimer": m("of.disclaimer", lang)}

    def export_csv(self, user_id: str) -> str:
        form = self.get_option_form(user_id)
        audit = form.get("audit") or {"choices": []}
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["Preference", "Choice code", "Institute code", "Institute", "Branch", "Chance %", "Predicted cutoff"])
        for x in audit["choices"]:
            w.writerow([x["preference_no"], x.get("choice_code") or "", x["institute_code"], x.get("institute_name") or "",
                        x["branch"], "" if x.get("chance") is None else x["chance"],
                        "" if x.get("predicted_cutoff") is None else x["predicted_cutoff"]])
        return buf.getvalue()

    # --------------------------------------------------------------- allotment
    def record_allotment(self, user_id: str, data: Dict[str, Any], lang: str = "en") -> Dict[str, Any]:
        lang = _lang(lang)
        cap_round = int(data.get("cap_round") or 1)
        if not 1 <= cap_round <= 6:
            raise ValidationError("CAP round must be between 1 and 6.")
        allotted = bool(data.get("allotted", True))
        payload = {
            "cap_round": cap_round, "allotted": allotted,
            "institute_name": str(data.get("institute_name") or "")[:200],
            "institute_code": str(data.get("institute_code") or "")[:12] or None,
            "branch": str(data.get("branch") or "")[:120],
            "choice_code": (str(data.get("choice_code") or "").strip().upper()[:12] or None),
            "preference_no": int(data["preference_no"]) if data.get("preference_no") not in (None, "") else None,
            "last_round": bool(data.get("last_round", False)),
        }
        if allotted and not (payload["institute_name"] or payload["institute_code"]):
            raise ValidationError("Enter the allotted college.")
        advice = self.advise(user_id, payload, lang)
        rid = "al_" + secrets.token_urlsafe(9)
        ph = self.ph
        self.db._execute(
            f"INSERT INTO cap_allotments (id, user_id, cap_round, payload, advice, created_at) VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph})",
            (rid, user_id, cap_round, json.dumps(payload, ensure_ascii=False), json.dumps({"decision": advice["decision"]}), _now()))
        return {"id": rid, "allotment": payload, "advice": advice}

    def _match_preference(self, choices: List[Dict[str, Any]], p: Dict[str, Any]) -> Optional[int]:
        if p.get("preference_no"):
            return p["preference_no"]
        for i, c in enumerate(choices, start=1):
            if p.get("choice_code") and c.get("choice_code") and str(c["choice_code"]).upper() == p["choice_code"]:
                return i
        for i, c in enumerate(choices, start=1):
            same_inst = (p.get("institute_code") and c["institute_code"] == str(p["institute_code"]).zfill(5)) or \
                        (p.get("institute_name") and (c.get("institute_name") or "").lower() == p["institute_name"].lower())
            if same_inst and (not p.get("branch") or p["branch"].lower() in c["branch"].lower() or c["branch"].lower() in p["branch"].lower()):
                return i
        return None

    def advise(self, user_id: str, p: Dict[str, Any], lang: str = "en") -> Dict[str, Any]:
        lang = _lang(lang)
        name = " · ".join(x for x in (p.get("institute_name") or p.get("institute_code"), p.get("branch")) if x)
        if not p.get("allotted"):
            return {"decision": "NOT_ALLOTTED", "title": m("al.none.title", lang),
                    "explanation": m("al.none.why", lang, round=p["cap_round"]),
                    "steps": [m("al.step.update_form", lang)], "higher_choices": [], "disclaimer": m("al.disclaimer", lang)}
        form = self.get_option_form(user_id, lang)
        choices = form["choices"]
        pref = self._match_preference(choices, p)
        if pref == 1:
            return {"decision": "AUTO_FREEZE", "title": m("al.auto_freeze.title", lang),
                    "explanation": m("al.auto_freeze.why", lang, name=name), "preference_no": 1,
                    "steps": [m("al.step.accept", lang), m("al.step.report", lang)], "higher_choices": [],
                    "disclaimer": m("al.disclaimer", lang)}
        if p.get("last_round"):
            return {"decision": "FREEZE", "title": m("al.freeze.title", lang), "explanation": m("al.freeze_last.why", lang, name=name),
                    "preference_no": pref, "steps": [m("al.step.accept", lang), m("al.step.freeze", lang), m("al.step.report", lang)],
                    "higher_choices": [], "disclaimer": m("al.disclaimer", lang)}
        higher = (form.get("audit") or {}).get("choices", [])[: (pref - 1)] if pref else []
        hopeful = [h for h in higher if (h.get("chance") or 0) >= FLOAT_MIN_CHANCE]
        best = max((h.get("chance") or 0 for h in higher), default=0)
        summary = [{"preference_no": h["preference_no"], "institute_name": h.get("institute_name"), "branch": h["branch"],
                    "chance": h.get("chance")} for h in sorted(higher, key=lambda x: -(x.get("chance") or 0))[:5]]
        if hopeful:
            top = max(hopeful, key=lambda h: h.get("chance") or 0)
            inst_code = str(p.get("institute_code") or "").zfill(5) if p.get("institute_code") else None
            same_inst = inst_code and all(h["institute_code"] == inst_code for h in hopeful)
            if same_inst:
                return {"decision": "SLIDE", "title": m("al.slide.title", lang),
                        "explanation": m("al.slide.why", lang, inst=p.get("institute_name") or inst_code), "preference_no": pref,
                        "steps": [m("al.step.accept", lang), m("al.step.slide", lang)], "higher_choices": summary,
                        "disclaimer": m("al.disclaimer", lang)}
            return {"decision": "FLOAT", "title": m("al.float.title", lang),
                    "explanation": m("al.float.why", lang, n=len(hopeful), top=top.get("institute_name") or top["institute_code"],
                                     best=top.get("chance"), name=name),
                    "preference_no": pref, "steps": [m("al.step.accept", lang), m("al.step.float", lang)],
                    "higher_choices": summary, "disclaimer": m("al.disclaimer", lang)}
        return {"decision": "FREEZE", "title": m("al.freeze.title", lang), "explanation": m("al.freeze.why", lang, best=best, name=name),
                "preference_no": pref, "steps": [m("al.step.accept", lang), m("al.step.freeze", lang), m("al.step.report", lang)],
                "higher_choices": summary, "disclaimer": m("al.disclaimer", lang)}

    def allotment_history(self, user_id: str) -> List[Dict[str, Any]]:
        rows = self.db._fetchall(
            f"SELECT id, cap_round, payload, advice, created_at FROM cap_allotments WHERE user_id = {self.ph} ORDER BY created_at DESC LIMIT 20",
            (user_id,))
        out = []
        for r in rows:
            out.append({"id": r["id"], "cap_round": r["cap_round"], "created_at": r["created_at"],
                        "allotment": json.loads(r["payload"] or "{}"), "decision": json.loads(r["advice"] or "{}").get("decision")})
        return out

    def allotment_prefill(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Values read from the student's latest uploaded allotment letter, if any."""
        try:
            docs = self.db._fetchall(
                f"SELECT filename, doc_type, facts FROM uploaded_documents WHERE user_id = {self.ph} "
                f"ORDER BY created_at DESC LIMIT 10", (user_id,))
        except Exception:
            return None
        for d in docs:
            facts = d.get("facts") or {}
            if isinstance(facts, str):
                try:
                    facts = json.loads(facts)
                except ValueError:
                    facts = {}
            if facts.get("allotted_institute") or d.get("doc_type") == "allotment":
                rnd = re.search(r"\d", str(facts.get("cap_round") or ""))
                return {"institute_name": facts.get("allotted_institute"), "branch": facts.get("allotted_branch"),
                        "choice_code": facts.get("allotted_choice_code"), "cap_round": int(rnd.group()) if rnd else None,
                        "source": d.get("filename")}
        return None

    # ----------------------------------------------------------- college extras
    def college_extras(self, institute_code: str, user_id: Optional[str] = None,
                       college_district: Optional[str] = None) -> Dict[str, Any]:
        code = str(institute_code).strip().zfill(5)
        directory = _directory().get(code, {})
        district = college_district or directory.get("district")
        home = None
        if user_id:
            ctx = self.context(user_id)
            home = ctx.get("district") if ctx.get("district") not in (None, "Maharashtra") else None
        return {
            "institute_code": code,
            "website": directory.get("website") or None,
            "phone": directory.get("phone") or None,
            "email": directory.get("email") or None,
            "taluka": directory.get("taluka") or None,
            "district": district,
            "hostel_documents": _hostel_docs().get(code, []),
            "home_district": home,
            "distance_km": distance_km(home, district) if home else None,
            "distance_note": "straight-line distance between district headquarters",
        }
