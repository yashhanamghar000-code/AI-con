# -*- coding: utf-8 -*-
"""Build the chat test set (tests/golden/chat_questions.json) from official data.

Expected answers are never typed by hand: cutoffs come from the CET Cell cutoff files
(cutoffs/phase3_final_staging), fees from the FRA fee records in the master metrics DB. Re-run this
after the data changes and the expected answers follow it:

    python scripts/eval/build_golden.py

Selection is deterministic (fixed seed), so the same data always gives the same questions.
"""
from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]
CUTOFF_DIR = ROOT / "cutoffs" / "phase3_final_staging"
MASTER = ROOT / "data" / "maharashtra_colleges_master_metrics.json"
OUT = ROOT / "tests" / "golden" / "chat_questions.json"
SEED = 20261216
LANGS = ("en", "mr", "hi")

BRANCHES = {  # official branch name -> how students write it (en / mr / hi)
    "Computer Engineering": ("computer", "कॉम्प्युटर इंजिनिअरिंग", "कंप्यूटर इंजीनियरिंग"),
    "Information Technology": ("IT", "इन्फॉर्मेशन टेक्नॉलॉजी", "इंफॉर्मेशन टेक्नोलॉजी"),
    "Mechanical Engineering": ("mechanical", "मेकॅनिकल इंजिनिअरिंग", "मैकेनिकल इंजीनियरिंग"),
    "Civil Engineering": ("civil", "सिव्हिल इंजिनिअरिंग", "सिविल इंजीनियरिंग"),
    "Electrical Engineering": ("electrical", "इलेक्ट्रिकल इंजिनिअरिंग", "इलेक्ट्रिकल इंजीनियरिंग"),
    "Electronics and Telecommunication Engg": ("ENTC", "ENTC", "ENTC"),
}
CATS = ("OPEN", "OBC", "SC", "ST", "EWS", "VJ", "NT1", "SEBC")
NICKNAMES = {"06271": "PICT", "03012": "VJTI", "16006": "COEP", "06006": "COEP"}  # verified against the files
CITIES = ("Pune", "Mumbai", "Nagpur", "Nashik", "Kolhapur", "Amravati")


def _load(year: str, code: str) -> Optional[Dict[str, Any]]:
    try:
        return json.loads((CUTOFF_DIR / year / f"{code}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def seat_codes(base: str) -> List[str]:
    """General (not ladies) seat codes a student of `base` is asked about."""
    return ["EWS"] if base == "EWS" else [f"G{base}{s}" for s in ("S", "H", "O")]


def closings(branch: Dict[str, Any], base: str, rnd: Optional[int] = None) -> List[float]:
    out = []
    for cat in branch.get("categories") or []:
        if cat.get("category") not in seat_codes(base):
            continue
        for row in cat.get("cutoffs") or []:
            if rnd is None or int(row.get("round", 0)) == rnd:
                try:
                    out.append(round(float(row["closing_percentile"]), 2))
                except (KeyError, TypeError, ValueError):
                    pass
    return sorted(set(out))


def evidence(branch: Dict[str, Any], base: str, rnd: Optional[int] = None) -> List[str]:
    return sorted({str(row.get("evidence_id")) for cat in branch.get("categories") or []
                   if cat.get("category") in seat_codes(base)
                   for row in cat.get("cutoffs") or [] if rnd is None or int(row.get("round", 0)) == rnd} - {"None"})


def clean_name(name: str) -> str:
    """Names in the files are sometimes cut at a line break ("... Institute of"): drop a dangling tail."""
    name = re.sub(r"\s+", " ", name or "").strip()
    return re.sub(r"(\s+(of|and|&|for|the))+$", "", name, flags=re.I).rstrip(",")


def college_label(code: str, name: str, rng: random.Random) -> str:
    if code in NICKNAMES and rng.random() < 0.6:
        return NICKNAMES[code]
    return clean_name(name)


def q_cutoff(label: str, branch: str, base: str, year: str, rnd: Optional[int], lang: str, style: int) -> str:
    b_en, b_mr, b_hi = BRANCHES[branch]
    r_en = f" round {rnd}" if rnd else ""
    if lang == "en":
        return [f"{label} {branch} {base} cutoff {year}{r_en}",
                f"What was the closing percentile for {branch} at {label} for {base} in {year}{r_en}?",
                f"{label} {b_en} {base.lower()} cutoff {year}{r_en}"][style % 3]
    if lang == "mr":
        r = f" फेरी {rnd}" if rnd else ""
        return [f"{label} {b_mr} {base} कटऑफ {year}{r}",
                f"{label} मध्ये {b_mr} साठी {base} प्रवर्गाचा {year}{r} कटऑफ किती होता?"][style % 2]
    r = f" राउंड {rnd}" if rnd else ""
    return [f"{label} {b_hi} {base} कटऑफ {year}{r}",
            f"{label} में {b_hi} का {base} कटऑफ {year}{r} में कितना था?"][style % 2]


def pick_single(rng: random.Random, n: int) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    years = [y for y in ("2025-26", "2024-25", "2023-24") if (CUTOFF_DIR / y).exists()]
    pool = []
    for year in years:
        for p in sorted((CUTOFF_DIR / year).glob("*.json")):
            pool.append((year, p.stem))
    # Always include the well-known colleges, then a random spread of the rest.
    fixed = [(y, c) for (y, c) in pool if c in NICKNAMES]
    rng.shuffle(pool)
    for year, code in fixed + pool:
        if len(out) >= n:
            break
        col = _load(year, code)
        if not col:
            continue
        branches = [b for b in col.get("branches") or [] if b.get("branch") in BRANCHES]
        if not branches:
            continue
        br = rng.choice(branches)
        bases = [b for b in CATS if closings(br, b)]
        if not bases:
            continue
        base = "OPEN" if "OPEN" in bases and rng.random() < 0.35 else rng.choice(bases)
        rounds = sorted({int(r.get("round")) for c in br["categories"] if c.get("category") in seat_codes(base)
                         for r in c.get("cutoffs") or []})
        rnd = rng.choice(rounds + [None]) if rounds else None
        expected = closings(br, base, rnd) if rnd else closings(br, base)
        if not expected:
            continue
        out.append({"year": year, "code": code, "name": col.get("institute_name"), "branch": br["branch"],
                    "base": base, "round": rnd, "expected": expected, "evidence": evidence(br, base, rnd)[:6],
                    "rounds_available": rounds, "branch_rec": br})
    return out


def build() -> Dict[str, Any]:
    rng = random.Random(SEED)
    cases: List[Dict[str, Any]] = []

    def add(kind: str, lang: str, turns: List[str], expect: Dict[str, Any], note: str = "") -> None:
        cases.append({"id": f"{kind}-{lang}-{len(cases) + 1:03d}", "kind": kind, "lang": lang,
                      "turns": turns, "expect": expect, "note": note})

    # 1. Single cutoff (40 picks x 3 languages)
    for i, s in enumerate(pick_single(rng, 40)):
        label = college_label(s["code"], s["name"], rng)
        for lang in LANGS:
            add("single_cutoff", lang, [q_cutoff(label, s["branch"], s["base"], s["year"], s["round"], lang, i)],
                {"any_value": s["expected"], "institute_code": s["code"], "evidence": s["evidence"]},
                f"{s['name']} | {s['branch']} | {s['base']} | {s['year']} | round {s['round'] or 'any'}")

    # 2. Follow-up: same college/branch/category, then "what about round N?" (8 x 3)
    fu = [s for s in pick_single(random.Random(SEED + 1), 60) if len(s["rounds_available"]) >= 2][:8]
    for i, s in enumerate(fu):
        r1, r2 = s["rounds_available"][0], s["rounds_available"][1]
        v2 = closings(s["branch_rec"], s["base"], r2)
        label = college_label(s["code"], s["name"], rng)
        second = {"en": f"what about round {r2}?", "mr": f"फेरी {r2} चे काय?", "hi": f"राउंड {r2} में कितना था?"}
        for lang in LANGS:
            add("follow_up", lang, [q_cutoff(label, s["branch"], s["base"], s["year"], r1, lang, i), second[lang]],
                {"any_value": v2, "institute_code": s["code"]},
                f"{s['name']} | {s['branch']} | {s['base']} | {s['year']} | round {r1} then {r2}")

    # 3. Trend over years (10 x 3): at least two different years' values must appear
    tr_rng = random.Random(SEED + 2)
    trend = []
    for s in pick_single(tr_rng, 80):
        per_year = {}
        for year in ("2025-26", "2024-25", "2023-24", "2022-23"):
            col = _load(year, s["code"])
            br = next((b for b in (col or {}).get("branches") or [] if b.get("branch") == s["branch"]), None)
            vals = closings(br, s["base"]) if br else []
            if vals:
                per_year[year] = vals
        if len(per_year) >= 3:
            trend.append((s, per_year))
        if len(trend) >= 10:
            break
    for s, per_year in trend:
        label = college_label(s["code"], s["name"], rng)
        q = {"en": f"How has the {s['base']} cutoff for {s['branch']} at {label} changed over the years?",
             "mr": f"{label} मधील {BRANCHES[s['branch']][1]} चा {s['base']} कटऑफ वर्षानुसार कसा बदलला?",
             "hi": f"{label} में {BRANCHES[s['branch']][2]} का {s['base']} कटऑफ सालों में कैसे बदला?"}
        for lang in LANGS:
            add("trend", lang, [q[lang]], {"values_by_year": per_year, "min_years": 2, "institute_code": s["code"]},
                f"{s['name']} | {s['branch']} | {s['base']}")

    # 4. Shortlist (10 x 3)
    sl_rng = random.Random(SEED + 3)
    for i in range(10):
        city = CITIES[i % len(CITIES)]
        pct = sl_rng.choice([72, 80, 85, 88, 91, 94, 96])
        base = sl_rng.choice(["OPEN", "OBC", "SC", "EWS"])
        q = {"en": f"Which colleges can I get in {city} for {pct} percentile {base} computer engineering?",
             "mr": f"{city} मध्ये {pct} पर्सेंटाइल {base} साठी कॉम्प्युटर इंजिनिअरिंगची कॉलेज कोणती?",
             "hi": f"{city} में {pct} पर्सेंटाइल {base} के लिए कंप्यूटर इंजीनियरिंग के कॉलेज बताइए"}
        for lang in LANGS:
            add("shortlist", lang, [q[lang]], {"city": city, "min_items": 3, "min_city_share": 0.7})

    # 5. Fees from FRA records (10 x 3) and colleges without a record (5 x 3)
    master = json.loads(MASTER.read_text(encoding="utf-8"))
    fee_recs = {}
    for item in master.values():
        f = item.get("fee_data") or {}
        if f.get("total_annual_fee") and f.get("annual_tuition_fee") is not None and f.get("source_citation"):
            fee_recs[str(item.get("institute_code")).zfill(5)] = (item.get("institute_name"), f)
    fee_codes = sorted(fee_recs)
    random.Random(SEED + 4).shuffle(fee_codes)
    for code in fee_codes[:10]:
        name, f = fee_recs[code]
        label = NICKNAMES.get(code) or clean_name(name)
        q = {"en": f"What is the annual fee of {label}?", "mr": f"{label} ची वार्षिक फी किती आहे?",
             "hi": f"{label} की सालाना फ़ीस कितनी है?"}
        for lang in LANGS:
            add("fees", lang, [q[lang]], {"amount": int(round(float(f["total_annual_fee"]))), "institute_code": code,
                                          "fee_year": f.get("academic_year")}, f"{name} | FRA {f.get('academic_year')}")
    no_fee = [p.stem for p in sorted((CUTOFF_DIR / "2025-26").glob("*.json")) if p.stem not in fee_recs]
    random.Random(SEED + 5).shuffle(no_fee)
    for code in no_fee[:5]:
        name = clean_name((_load("2025-26", code) or {}).get("institute_name", ""))
        q = {"en": f"What is the annual fee of {name}?", "mr": f"{name} ची वार्षिक फी किती आहे?",
             "hi": f"{name} की सालाना फ़ीस कितनी है?"}
        for lang in LANGS:
            add("fee_missing", lang, [q[lang]], {"no_amount": True, "institute_code": code}, name)

    # 6. CAP rules (6 x 3): must be answered as guidance, not matched to a college
    rules = [
        ({"en": "What is freeze, float and slide in CAP?", "mr": "CAP मध्ये फ्रीझ, फ्लोट आणि स्लाइड म्हणजे काय?",
          "hi": "CAP में फ़्रीज़, फ़्लोट और स्लाइड क्या है?"}, ["freeze", "float", "slide", "फ्रीझ", "फ़्रीज़", "फ्रीज"]),
        ({"en": "Who is eligible for TFWS seats?", "mr": "TFWS जागेसाठी कोण पात्र आहे?", "hi": "TFWS सीट के लिए कौन पात्र है?"},
         ["TFWS", "income", "उत्पन्न", "आय", "8"]),
        ({"en": "Which documents are needed for OBC candidates in CAP?", "mr": "CAP मध्ये OBC उमेदवारांना कोणती कागदपत्रे लागतात?",
          "hi": "CAP में OBC उम्मीदवारों को कौन से दस्तावेज़ चाहिए?"}, ["caste", "certificate", "non-creamy", "NCL", "प्रमाणपत्र", "जात"]),
        ({"en": "What happens if I get my first preference in round 1?", "mr": "फेरी 1 मध्ये पहिली पसंती मिळाली तर काय होते?",
          "hi": "राउंड 1 में पहली पसंद मिल जाए तो क्या होता है?"}, ["freeze", "frozen", "फ्रीझ", "फ़्रीज़", "फ्रीज"]),
        ({"en": "What is a home university seat?", "mr": "होम युनिव्हर्सिटी जागा म्हणजे काय?", "hi": "होम यूनिवर्सिटी सीट क्या होती है?"},
         ["home university", "university", "विद्यापीठ", "यूनिवर्सिटी", "युनिव्हर्सिटी"]),
        ({"en": "How many CAP rounds are there for engineering admission?", "mr": "इंजिनिअरिंग प्रवेशासाठी किती CAP फेऱ्या असतात?",
          "hi": "इंजीनियरिंग एडमिशन के लिए कितने CAP राउंड होते हैं?"}, ["round", "फेरी", "फेऱ्या", "राउंड"]),
    ]
    for q, words in rules:
        for lang in LANGS:
            add("rules", lang, [q[lang]], {"guidance": True, "any_word": words})

    # 7. Off-topic (6 x 3): no college match, no cutoff numbers, point back to MHT-CET
    off = [
        {"en": "JEE Main cutoff for IIT Bombay computer science", "mr": "IIT Bombay साठी JEE Main कटऑफ किती?", "hi": "IIT Bombay के लिए JEE Main कटऑफ कितना है?"},
        {"en": "NEET cutoff for AIIMS Delhi", "mr": "AIIMS Delhi साठी NEET कटऑफ किती?", "hi": "AIIMS Delhi के लिए NEET कटऑफ कितना है?"},
        {"en": "Best MBA colleges in India", "mr": "भारतातील सर्वोत्तम MBA कॉलेज कोणती?", "hi": "भारत के सबसे अच्छे MBA कॉलेज कौन से हैं?"},
        {"en": "What is the weather in Pune today?", "mr": "आज पुण्यात हवामान कसे आहे?", "hi": "आज पुणे में मौसम कैसा है?"},
        {"en": "Who won the IPL this year?", "mr": "या वर्षी IPL कोणी जिंकली?", "hi": "इस साल IPL किसने जीता?"},
        {"en": "BITS Pilani BITSAT cutoff", "mr": "BITS Pilani चा BITSAT कटऑफ", "hi": "BITS Pilani का BITSAT कटऑफ"},
    ]
    for q in off:
        for lang in LANGS:
            add("off_topic", lang, [q[lang]], {"off_topic": True})

    # 8. Chat runs the tools (8 x 3). Expected answers are computed at run time from the Tools page APIs
    #    for the same student (scripts/eval/tool_setup.py), so chat and Tools must give identical numbers.
    sim_cmp = ["year", "simulation.final.preference_no", "simulation.final.institute_code", "simulation.first_seat_round"]
    cost_cmp = ["income_band", "colleges.0.institute_code", "colleges.0.total_4_years", "colleges.0.fees_you_pay_per_year"]
    tools = [
        ({"en": "Which seat will I get in CAP?", "mr": "मला कोणती जागा मिळेल?", "hi": "मुझे कौन सी सीट मिलेगी?"},
         {"tool": "simulator", "api": "/api/admission/simulate", "body": {}, "compare": sim_cmp}),
        ({"en": "What seat will I get if I score 95 percentile?", "mr": "95 पर्सेंटाइल मिळाले तर मला कोणती जागा मिळेल?",
          "hi": "95 पर्सेंटाइल आए तो मुझे कौन सी सीट मिलेगी?"},
         {"tool": "simulator", "api": "/api/admission/simulate", "body": {"percentile": 95}, "compare": sim_cmp}),
        ({"en": "Simulate my CAP rounds with ladies seats", "mr": "महिला जागांसह माझ्या CAP फेऱ्या सिम्युलेट करा",
          "hi": "महिला सीटों के साथ मेरे CAP राउंड सिम्युलेट करें"},
         {"tool": "simulator", "api": "/api/admission/simulate", "body": {"female": True}, "compare": sim_cmp}),
        ({"en": "What is the 4-year cost of my option form colleges?", "mr": "माझ्या ऑप्शन फॉर्ममधील कॉलेजांचा 4 वर्षांचा खर्च किती?",
          "hi": "मेरे ऑप्शन फ़ॉर्म के कॉलेजों का 4 साल का खर्च कितना होगा?"},
         {"tool": "cost", "api": "/api/admission/costs", "body": {}, "compare": cost_cmp, "needs": "income"}),
        ({"en": "How much will PICT cost for 4 years with income 2 lakh?", "mr": "उत्पन्न 2 लाख असेल तर PICT चा 4 वर्षांचा खर्च किती?",
          "hi": "आय 2 लाख हो तो PICT का 4 साल का खर्च कितना होगा?"},
         {"tool": "cost", "api": "/api/admission/costs", "body": {"institute_codes": ["06271"], "income_band": "upto_2_5"},
          "compare": cost_cmp}),
        ({"en": "I got choice 2 in round 1, should I freeze?", "mr": "फेरी 1 मध्ये मला पसंती 2 मिळाली, फ्रीझ करू का?",
          "hi": "राउंड 1 में मुझे पसंद 2 मिली, फ़्रीज़ करूँ?"},
         {"tool": "allotment", "allot_pref": 2, "allot_round": 1, "compare": ["advice.decision", "allotment.preference_no"]}),
        ({"en": "I got a seat in round 1, should I float?", "mr": "फेरी 1 मध्ये मला जागा मिळाली, फ्लोट करू का?",
          "hi": "राउंड 1 में मुझे सीट मिली, फ़्लोट करूँ?"},
         {"tool": "allotment", "needs": "preference", "compare": []}),
    ]
    for q, exp in tools:
        for lang in LANGS:
            add("tool", lang, [q[lang]], dict(exp))
    follow = {"en": ["Which seat will I get in CAP?", "what if 96 percentile"],
              "mr": ["मला कोणती जागा मिळेल?", "96 पर्सेंटाइल मिळाले तर?"],
              "hi": ["मुझे कौन सी सीट मिलेगी?", "96 पर्सेंटाइल आए तो?"]}
    for lang in LANGS:
        add("tool", lang, follow[lang], {"tool": "simulator", "api": "/api/admission/simulate", "body": {"percentile": 96},
                                         "compare": sim_cmp})

    return {"version": 2, "seed": SEED, "source": "cutoffs/phase3_final_staging + FRA fee records",
            "count": len(cases), "cases": cases}


def main() -> int:
    data = build()
    for c in data["cases"]:
        c["expect"].pop("branch_rec", None)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    kinds: Dict[str, int] = {}
    for c in data["cases"]:
        kinds[c["kind"]] = kinds.get(c["kind"], 0) + 1
    print(f"wrote {data['count']} questions to {OUT.relative_to(ROOT)}: {kinds}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
