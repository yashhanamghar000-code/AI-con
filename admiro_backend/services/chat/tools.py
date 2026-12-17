# -*- coding: utf-8 -*-
"""Chat answers that run the admission tools: CAP round simulator, true 4-year cost, allotment advice.

The chat never calculates anything itself: it reads the question (English, Marathi, Hindi, Hinglish),
fills in what the student said (percentile, year, ladies seats, income, colleges, preference number)
and calls the same AdmissionService methods as the Tools pages, so the numbers are identical.
Anything the question does not say comes from the student's profile and saved option form; nothing is
guessed. The answer carries an additive `tool` field in StructuredAnswer 2.0:

    {"type": "simulator" | "cost" | "allotment", "needs": None | "login" | "subscription" | "option_form"
     | "percentile" | "colleges" | "income" | "preference", "data": {...}, "params": {...}, "link": "/app/tools/..."}
"""
from __future__ import annotations

import re
from typing import Any, Callable, Dict, List, Optional

from admiro_backend.core.exceptions import ValidationError
from admiro_backend.services.admission.messages import m

FOLLOW_TTL = 1800
_I = re.I

SIM_RE = re.compile(
    r"simulat|which seat (?:will|would|can|do) i get|what seat (?:will|would|can) i get|seat (?:will|would) i get"
    r"|which (?:college|choice) (?:will|would) i get|replay my (?:option )?form|my cap rounds|round[- ]by[- ]round"
    r"|कोणती जागा मिळेल|कोणती सीट मिळेल|फेरीनिहाय|सिम्युले|कौन ?सी सीट मिलेगी|कौन सा कॉलेज मिलेगा|राउंड[- ]दर[- ]राउंड"
    r"|kaunsi seat milegi|konti jaga milel", _I)
COST_RE = re.compile(
    r"\b(?:4|four)[- ]?(?:year|yr)s?\b[^?]{0,30}\b(?:cost|expense|kharcha)|\btotal (?:cost|expense|kharcha)"
    r"|\bhow much (?:will|would|does|do) [^?]{0,50}\bcost\b|\bcost of (?:studying|study|engineering)\b|\bkharch"
    r"|खर्च|खर्चा", _I)
ALLOT_RE = re.compile(
    r"should i (?:freeze|float|slide)|freeze or (?:float|slide)|float or freeze"
    r"|\bi (?:got|was allotted|have been allotted|am allotted)\b|\ballotted (?:my )?(?:choice|preference|option)"
    r"|(?:फ्रीझ|फ्लोट|स्लाइड|स्लाईड) करू|(?:फ़्रीज़|फ्रीज|फ़्लोट|फ्लोट|स्लाइड) कर(?:ूँ|ूं|ु)"
    r"|मला[^?]{0,40}मिळाली|मुझे[^?]{0,40}मिली|freeze karu|float karu", _I)
PCT_RE = re.compile(r"(?<![\d.-])(100|\d{1,2}(?:\.\d{1,4})?)\s*(?:%ile|percentile|pct|पर्सेंटाइल|परसेंटाइल|टक्के)", _I)
WHATIF_RE = re.compile(r"(?:what if|if i (?:get|got|score)|with)\s+(?:i get\s+)?(100|\d{1,2}(?:\.\d{1,4})?)(?![\d-])"
                       r"|(?<![\d.])(100|\d{1,2}(?:\.\d{1,4})?)\s*(?:मिळाले तर|आले तर|आए तो|मिले तो)", _I)
YEAR_RE = re.compile(r"\b(20\d\d)-(\d\d)\b")
FEMALE_RE = re.compile(r"\b(?:girl|girls|ladies|female|woman|women)\b|मुलगी|मुलींच्या|महिला|लड़की|लड़कियों|लडकी", _I)
MALE_RE = re.compile(r"\b(?:boy|male|without ladies)\b|मुलगा|लड़का", _I)
INCOME_RE = re.compile(r"(\d{1,2}(?:\.\d{1,2})?)\s*(?:lakhs?|lacs?|लाख)", _I)
TFWS_RE = re.compile(r"\btfws\b", _I)
PREF_RE = re.compile(
    r"(?:choice|preference|option|pref)\s*(?:no\.?|number|#)?\s*(\d{1,3})\b|\b(\d{1,3})(?:st|nd|rd|th)\s*(?:choice|preference|option)"
    r"|(?:पसंती|पर्याय|पसंद|विकल्प)\s*(?:क्र\.?|क्रमांक|नंबर|नं\.?|#)?\s*(\d{1,3})", _I)
ROUND_RE = re.compile(r"(?:round|फेरी|राउंड)\s*(\d)", _I)
LAST_ROUND_RE = re.compile(r"\b(?:last|final) round\b|शेवटची फेरी|आखिरी राउंड|अंतिम राउंड", _I)
NOT_ALLOTTED_RE = re.compile(r"\bno seat\b|\bnot allotted\b|\bdid not get\b|\bdidn'?t get\b|जागा मिळाली नाही|सीट नहीं मिली", _I)
FOLLOW_MARK = re.compile(r"^\s*(?:what if|and if|if i|with|without|add|also|include|now|and|then|try|use"
                         r"|मग|आणि|जर|समजा|और|अगर|तो)(?=\s|$)", _I)
BLOCK_RE = re.compile(r"cutoff|कटऑफ|placement|प्लेसमेंट|college list|colleges in|कॉलेज कोणती|कॉलेज बताइए|rank\b", _I)
ADD_RE = re.compile(r"^\s*(?:add|also add|include|आणि|और)\s+(.+)$", _I)
SPLIT_RE = re.compile(r"\s*(?:,|/|\band\b|\bvs\.?\b|\bversus\b|आणि|और|व(?=\s))\s*", _I)
TOOL_WORDS = re.compile(
    r"\b(?:how much|will|would|does|cost|costs|total|expense|for|years?|4|four|of|the|me|my|at|in|to|study|studying|engineering|kharcha|fees?)\b"
    r"|खर्च\w*|किती|येईल|कितना|होगा|का|ची|चा|मध्ये|में|साल|वर्षांचा|वर्ष", _I)
_AMT = r"[^\d\n]{0,20}?(?:₹|rs\.?\s*)?(\d{1,2},\d{2},\d{3}|\d{1,3}(?:,\d{3})+|\d{4,7})"
LIVING_RE = {"hostel_mess": re.compile(r"(?:hostel|mess|वसतिगृह|हॉस्टल|होस्टल)" + _AMT, _I),
             "travel": re.compile(r"(?:travel|bus|train|प्रवास|यात्रा)" + _AMT, _I),
             "books_other": re.compile(r"(?:books?|पुस्तक|किताब)" + _AMT, _I)}
NO_LIVING_RE = {"hostel_mess": re.compile(r"(?:no hostel|hostel not needed|without hostel|वसतिगृह नको|हॉस्टल नहीं)", _I),
                "travel": re.compile(r"(?:no travel)", _I), "books_other": re.compile(r"(?:no books)", _I)}
LINKS = {"simulator": "/app/tools/simulator", "cost": "/app/tools/costs", "allotment": "/app/tools/allotment"}


def rupees(n: Any) -> str:
    """₹ with Indian digit grouping: 432000 -> ₹4,32,000."""
    if n is None:
        return "—"
    v = str(int(round(float(n))))
    head, tail = v[:-3], v[-3:]
    if head:
        head = ",".join([head[max(0, i - 2):i] for i in range(len(head), 0, -2)][::-1])
        return f"₹{head},{tail}"
    return f"₹{tail}"


def detect(text: str) -> Optional[str]:
    if ALLOT_RE.search(text) and (PREF_RE.search(text) or NOT_ALLOTTED_RE.search(text) or re.search(r"freeze|float|slide|फ्रीझ|फ़्रीज़|फ्रीज|फ्लोट|फ़्लोट", text, _I)):
        return "allotment"
    if SIM_RE.search(text):
        return "simulator"
    if COST_RE.search(text):
        return "cost"
    return None


def income_band(text: str) -> Optional[str]:
    vals = [float(v) for v in INCOME_RE.findall(text)]
    if not vals:
        return None
    top = max(vals)
    return "upto_2_5" if top <= 2.5 else ("upto_8" if top <= 8 else "above_8")


def extract(text: str) -> Dict[str, Any]:
    """Everything the student stated in this message (keys only for what was said)."""
    p: Dict[str, Any] = {}
    w = WHATIF_RE.search(text)
    pct = PCT_RE.search(text)
    val = (w.group(1) or w.group(2)) if w else (pct.group(1) if pct else None)
    if val is not None and 0 < float(val) <= 100:
        p["percentile"] = float(val)
    y = YEAR_RE.search(text)
    if y:
        p["year"] = f"{y.group(1)}-{y.group(2)}"
    if FEMALE_RE.search(text):
        p["female"] = True
    elif MALE_RE.search(text):
        p["female"] = False
    band = income_band(text)
    if band:
        p["income_band"] = band
    if TFWS_RE.search(text):
        p["tfws_seat"] = True
    pref = PREF_RE.search(text)
    if pref:
        p["preference_no"] = int(next(g for g in pref.groups() if g))
    rnd = ROUND_RE.search(text)
    if rnd:
        p["cap_round"] = int(rnd.group(1))
    if LAST_ROUND_RE.search(text):
        p["last_round"] = True
    if NOT_ALLOTTED_RE.search(text):
        p["allotted"] = False
    for key, rx in LIVING_RE.items():
        hit = rx.search(text)
        if hit:
            p[key] = min(1_000_000, int(hit.group(1).replace(",", "")))
        elif NO_LIVING_RE[key].search(text):
            p[key] = 0
    return p


def is_follow_up(text: str, params: Dict[str, Any], kind: str) -> bool:
    if BLOCK_RE.search(text) or not params:
        return False
    relevant = {"simulator": {"percentile", "year", "female"},
                "cost": {"income_band", "female", "tfws_seat", "colleges", "hostel_mess", "travel", "books_other"},
                "allotment": {"preference_no", "cap_round", "last_round", "allotted"}}[kind]
    hits = relevant & set(params)
    if not hits:
        return False
    return bool(FOLLOW_MARK.search(text)) or len(text.strip()) <= 45 or len(hits) >= 2


class ChatTools:
    def __init__(self, admission_getter: Callable[[], Any], subscription_getter: Callable[[], Any],
                 cache_getter: Callable[[], Any], resolver_getter: Callable[[], Any]):
        self._admission = admission_getter
        self._subs = subscription_getter
        self._cache = cache_getter
        self._resolver = resolver_getter

    # ------------------------------------------------------------------ entry
    def answer(self, raw: str, normalized: str, lang: str, user_id: str, authenticated: bool,
               memory_sid: str) -> Optional[Dict[str, Any]]:
        text = f"{raw} {normalized}" if normalized and normalized != raw else raw
        kind = detect(text)
        params = extract(text)
        last = self._last(memory_sid) if authenticated else None
        if kind is None and last and is_follow_up(raw, {**params, **self._colleges_param(raw, follow=True)}, last["type"]):
            kind = last["type"]
            merged = dict(last.get("params") or {})
            extra = self._colleges_param(raw, follow=True)
            if extra.get("colleges"):
                merged["colleges"] = list(dict.fromkeys((merged.get("colleges") or []) + extra["colleges"]))
                merged["college_names"] = {**(merged.get("college_names") or {}), **extra.get("college_names", {})}
            merged.update({k: v for k, v in params.items()})
            params = merged
        elif kind is None:
            return None
        elif kind == "cost":
            params.update(self._colleges_param(raw))
        if not authenticated:
            return self._needs(kind, "login", lang, params)
        subs = self._subs()
        if subs is not None and not subs.is_active(user_id):
            return self._needs(kind, "subscription", lang, params)
        admission = self._admission()
        if admission is None:
            return None
        result = {"simulator": self._simulate, "cost": self._cost, "allotment": self._allot}[kind](
            admission, user_id, params, lang)
        if result.get("tool", {}).get("needs") in (None, "income"):
            self._remember(memory_sid, kind, params)
        return result

    # ------------------------------------------------------------------ memory
    def _key(self, sid: str) -> str:
        return f"chat_tool:{sid}"

    def _last(self, sid: str) -> Optional[Dict[str, Any]]:
        try:
            v = self._cache().get(self._key(sid))
        except Exception:
            return None
        return v if isinstance(v, dict) else None

    def _remember(self, sid: str, kind: str, params: Dict[str, Any]) -> None:
        try:
            self._cache().set(self._key(sid), {"type": kind, "params": params}, ttl_seconds=FOLLOW_TTL)
        except Exception:
            pass

    # ------------------------------------------------------------------ colleges named in the question
    def _colleges_param(self, raw: str, follow: bool = False) -> Dict[str, Any]:
        resolver = self._resolver()
        body = raw
        if follow:
            mt = ADD_RE.match(raw)
            if not mt:
                return {}
            body = mt.group(1)
        codes = re.findall(r"\b\d{5}\b", body)
        names: Dict[str, str] = {}
        if resolver is not None:
            for piece in SPLIT_RE.split(body):
                piece = TOOL_WORDS.sub(" ", piece)
                piece = re.sub(r"[?.!₹]", " ", piece).strip()
                if len(piece) < 3:
                    continue
                try:
                    r = resolver.resolve(piece)
                except Exception:
                    continue
                if getattr(r, "status", "") == "resolved" and r.institute_code:
                    code = self._fee_code(resolver, str(r.institute_code).zfill(5))
                    codes.append(code)
                    names[code] = r.institute_name
        codes = list(dict.fromkeys(codes))
        out: Dict[str, Any] = {"colleges": codes} if codes else {}
        if names:
            out["college_names"] = names
        return out

    @staticmethod
    def _fee_code(resolver: Any, code: str) -> str:
        """A college can have two codes (COEP: 16006 in 2025-26, 06006 before). Use the one with the FRA record."""
        from admiro_backend.services.admission import costs as cost_calc
        if cost_calc.fee_record(code):
            return code
        variants = getattr(resolver, "code_variants", {}) or {}
        for v, c in variants.items():
            if c == code and v != code and cost_calc.fee_record(v):
                return v
        return code

    # ------------------------------------------------------------------ simulator
    def _simulate(self, adm: Any, uid: str, params: Dict[str, Any], lang: str) -> Dict[str, Any]:
        body = {k: params[k] for k in ("percentile", "year", "female") if k in params}
        try:
            res = adm.simulate(uid, body, lang)
        except ValidationError as e:
            return self._needs("simulator", self._why(str(e), lang), lang, params, message=str(e))
        rounds = [ln["text"] for ln in res["lines"] if ln["kind"] == "round"]
        final = next((ln["text"] for ln in res["lines"] if ln["kind"] == "final"), None)
        notes = [ln["text"] for ln in res["lines"] if ln["kind"] not in ("round", "final")]
        if final is None and notes:
            final = notes.pop(0)
        chips = []
        if not res.get("female"):
            chips.append(m("chip.ladies", lang))
        older = [y for y in res.get("years") or [] if y < res["year"]]
        if older:
            chips.append(m("chip.year", lang, year=older[0]))
        chips.append(m("chip.cost", lang))
        evidence = sorted({r.get("evidence_id") for r in res["simulation"]["rounds"] if r.get("evidence_id")})
        return self._envelope(
            "simulator", lang, m("chat.sim_title", lang, year=res["year"]), final,
            [{"heading": m("chat.rounds", lang), "items": rounds}, {"heading": m("chat.meaning", lang), "items": notes}],
            chips, res["disclaimer"], data=res, params=params, evidence=evidence)

    # ------------------------------------------------------------------ cost
    def _cost(self, adm: Any, uid: str, params: Dict[str, Any], lang: str) -> Dict[str, Any]:
        body = {k: params[k] for k in ("income_band", "female", "tfws_seat", "hostel_mess", "travel", "books_other")
                if k in params}
        if params.get("colleges"):
            body["institute_codes"] = params["colleges"][:12]
        try:
            res = adm.costs(uid, body, lang)
        except ValidationError as e:
            return self._needs("cost", self._why(str(e), lang), lang, params, message=str(e))

        names = params.get("college_names") or {}
        rows, cheapest = [], None
        for c in res["colleges"]:
            name = c.get("institute_name") or names.get(c["institute_code"]) or c["institute_code"]
            if not c["fee_available"]:
                rows.append(m("chat.cost_nofee", lang, name=name))
                continue
            scheme = m("chat.cost_scheme", lang, name=c["scheme"]["name"]) if c.get("scheme") else ""
            key = "chat.cost_row" if c.get("living_per_year") else "chat.cost_row_fees"
            rows.append(m(key, lang, name=name, total=rupees(c["total_4_years"]), pay=rupees(c["fees_you_pay_per_year"]),
                          scheme=scheme, living=rupees(c["living_per_year"]), year=c.get("fee_year") or ""))
            if c.get("cheapest"):
                cheapest = name
        notes = [res["headline"]] + ([m("chat.cost_cheapest", lang, name=cheapest)] if cheapest and len(res["colleges"]) > 1 else [])
        schemes = [f"{s['name']}: {s['rule']}" for s in res["schemes"]]
        chips = []
        if not res.get("income_band"):
            chips += [m("chip.inc_low", lang), m("chip.inc_mid", lang)]
        if not res.get("female"):
            chips.append(m("chip.girl", lang))
        chips.append(m("chip.sim", lang))
        sections = [{"heading": m("chat.per_college", lang), "items": rows}]
        if schemes:
            sections.append({"heading": m("chat.schemes", lang), "items": schemes})
        return self._envelope("cost", lang, m("chat.cost_title", lang), " ".join(notes), sections, chips,
                              res["disclaimer"], data=res, params=params,
                              needs=None if res.get("income_band") else "income",
                              evidence=[c["fee_source"] for c in res["colleges"] if c.get("fee_source")])

    # ------------------------------------------------------------------ allotment
    def _allot(self, adm: Any, uid: str, params: Dict[str, Any], lang: str) -> Dict[str, Any]:
        allotted = params.get("allotted", True)
        pref = params.get("preference_no")
        if allotted and not pref:
            return self._needs("allotment", "preference", lang, params, message=m("chat.need_pref", lang))
        payload: Dict[str, Any] = {"cap_round": int(params.get("cap_round") or 1), "allotted": allotted,
                                   "preference_no": pref, "last_round": bool(params.get("last_round"))}
        if allotted:
            form = adm.get_option_form(uid, lang)
            choices = form.get("choices") or []
            if not choices:
                return self._needs("allotment", "option_form", lang, params, message=m("sim.no_form", lang))
            if pref > len(choices):
                return self._needs("allotment", "preference", lang, params, message=m("chat.pref_missing", lang, n=pref))
            c = choices[pref - 1]
            payload.update({"institute_code": c.get("institute_code"), "institute_name": c.get("institute_name"),
                            "branch": c.get("branch"), "choice_code": c.get("choice_code")})
        advice = adm.advise(uid, payload, lang)
        sections = [{"heading": m("chat.allot_title", lang), "items": [advice["explanation"]]},
                    {"heading": m("chat.steps", lang), "items": list(advice.get("steps") or [])}]
        return self._envelope("allotment", lang, m("chat.allot_title", lang), advice["title"], sections,
                              [m("chip.sim", lang)], advice.get("disclaimer") or "",
                              data={"allotment": payload, "advice": advice}, params=params)

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _why(msg: str, lang: str) -> str:
        """Which missing input a tool error is about (the tools raise their own localised messages)."""
        from admiro_backend.services.admission.messages import MSG
        for key, need in (("sim.no_form", "option_form"), ("sim.no_percentile", "percentile"),
                          ("cost.no_colleges", "colleges"), ("sim.no_year", "year")):
            template = MSG[key].get(lang) or MSG[key]["en"]
            pattern = re.escape(template)
            pattern = re.sub(r"\\\{\w+\\\}", ".*", pattern)
            if re.fullmatch(pattern, msg, re.S):
                return need
        return "input"

    def _needs(self, kind: str, need: str, lang: str, params: Dict[str, Any], message: Optional[str] = None) -> Dict[str, Any]:
        text = message or m({"login": "chat.need_login", "subscription": "chat.need_sub"}.get(need, "chat.open_tool"), lang)
        title = {"simulator": m("chat.sim_name", lang), "cost": m("chat.cost_title", lang),
                 "allotment": m("chat.allot_title", lang)}[kind]
        return self._envelope(kind, lang, title, text, [], [], "", data=None, params=params, needs=need)

    def _envelope(self, kind: str, lang: str, title: str, summary: str, sections: List[Dict[str, Any]],
                  chips: List[str], disclaimer: str, data: Any, params: Dict[str, Any],
                  needs: Optional[str] = None, evidence: Optional[List[str]] = None) -> Dict[str, Any]:
        sections = [s for s in sections if s.get("items")]
        message = "\n\n".join([summary] + [f"**{s['heading']}**\n" + "\n".join(f"- {i}" for i in s["items"]) for s in sections])
        sa = {
            "format_version": "2.0", "language": lang, "intent": f"tool_{kind}", "status": "answered",
            "title": title, "summary": summary, "sections": sections, "follow_ups": chips,
            "disclaimer": disclaimer, "citations": [], "profile_applied": {}, "tier_summary": {},
            "tool": {"type": kind, "needs": needs, "data": data, "params": params, "link": LINKS[kind],
                     "lines": [summary] + [i for s in sections for i in s["items"]]},
        }
        return {"structured_answer": sa, "message": message, "intent": f"tool_{kind}", "query_type": "tool",
                "status": "answered", "evidence": "\n".join(evidence or [])}

