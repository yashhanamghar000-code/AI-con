# -*- coding: utf-8 -*-
"""
CAP document checker: looks at an uploaded certificate (PDF or photo) before document verification.

Checks, in the student's language (en / mr / hi):
  * what the document is (caste certificate, caste validity, non-creamy layer, income, EWS,
    domicile / nationality, HSC / SSC marksheet, scorecard, allotment letter);
  * whether the name on it matches the profile name;
  * dates: expired, expiring soon, or issued before the current financial year (NCL / income / EWS);
  * whether the photo/scan was readable;
  * which documents the student's category usually needs for CAP.

It is an aid, not an official verification: every result says to confirm with the
facilitation centre / CET Cell.
"""

from __future__ import annotations

import datetime as dt
import re
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

DOC_TYPES: Dict[str, Dict[str, Any]] = {
    "caste_validity": {
        "keywords": ["caste validity", "validity certificate", "जात वैधता", "जात पडताळणी", "वैधता प्रमाणपत्र",
                     "जाति वैधता"],
        "label": {"en": "Caste validity certificate", "mr": "जात वैधता प्रमाणपत्र", "hi": "जाति वैधता प्रमाणपत्र"},
        "annual": False,
    },
    "non_creamy_layer": {
        "keywords": ["non creamy", "non-creamy", "noncreamy", "creamy layer", "नॉन क्रिमी", "नॉन-क्रिमी",
                     "उन्नत व प्रगत", "क्रीमी लेयर", "नॉन क्रीमी"],
        "label": {"en": "Non-creamy layer certificate", "mr": "नॉन-क्रिमी लेयर प्रमाणपत्र",
                  "hi": "नॉन-क्रीमी लेयर प्रमाणपत्र"},
        "annual": True,
    },
    "ews": {
        "keywords": ["economically weaker", "ews certificate", "आर्थिकदृष्ट्या दुर्बल", "आर्थिक दृष्ट्या दुर्बल",
                     "आर्थिक रूप से कमजोर"],
        "label": {"en": "EWS certificate", "mr": "ईडब्ल्यूएस प्रमाणपत्र", "hi": "ईडब्ल्यूएस प्रमाणपत्र"},
        "annual": True,
    },
    "caste_certificate": {
        "keywords": ["caste certificate", "certificate of caste", "जातीचे प्रमाणपत्र", "जातीचा दाखला",
                     "जाति प्रमाण पत्र", "जाति प्रमाणपत्र"],
        "label": {"en": "Caste certificate", "mr": "जातीचे प्रमाणपत्र", "hi": "जाति प्रमाणपत्र"},
        "annual": False,
    },
    "income": {
        "keywords": ["income certificate", "annual income", "उत्पन्नाचा दाखला", "उत्पन्नाचे प्रमाणपत्र",
                     "वार्षिक उत्पन्न", "आय प्रमाण पत्र", "आय प्रमाणपत्र"],
        "label": {"en": "Income certificate", "mr": "उत्पन्नाचा दाखला", "hi": "आय प्रमाणपत्र"},
        "annual": True,
    },
    "domicile": {
        "keywords": ["domicile", "nationality", "अधिवास", "राष्ट्रीयत्व", "डोमिसाइल", "निवास प्रमाण"],
        "label": {"en": "Domicile / nationality certificate", "mr": "अधिवास / राष्ट्रीयत्व प्रमाणपत्र",
                  "hi": "अधिवास / राष्ट्रीयता प्रमाणपत्र"},
        "annual": False,
    },
    "marksheet": {
        "keywords": ["statement of marks", "marksheet", "mark sheet", "higher secondary", "secondary school",
                     "hsc", "ssc", "गुणपत्रक", "अंकपत्र", "उच्च माध्यमिक"],
        "label": {"en": "HSC / SSC marksheet", "mr": "बारावी / दहावी गुणपत्रक", "hi": "12वीं / 10वीं अंकपत्र"},
        "annual": False,
    },
    "scorecard": {
        "keywords": ["score card", "scorecard", "mht-cet", "mht cet", "percentile"],
        "label": {"en": "MHT-CET scorecard", "mr": "एमएचटी-सीईटी स्कोअरकार्ड", "hi": "एमएचटी-सीईटी स्कोरकार्ड"},
        "annual": False,
    },
    "allotment": {
        "keywords": ["allotment", "allotted", "seat acceptance"],
        "label": {"en": "CAP allotment letter", "mr": "कॅप अलॉटमेंट पत्र", "hi": "कैप अलॉटमेंट पत्र"},
        "annual": False,
    },
}

# Documents usually needed at CAP verification, by category (in addition to scorecard, HSC/SSC, domicile).
_CATEGORY_NEEDS = {
    "OBC": ["caste_certificate", "caste_validity", "non_creamy_layer"],
    "SEBC": ["caste_certificate", "caste_validity", "non_creamy_layer"],
    "NT": ["caste_certificate", "caste_validity", "non_creamy_layer"],
    "VJ": ["caste_certificate", "caste_validity", "non_creamy_layer"],
    "SBC": ["caste_certificate", "caste_validity", "non_creamy_layer"],
    "SC": ["caste_certificate", "caste_validity"],
    "ST": ["caste_certificate", "caste_validity"],
    "EWS": ["ews", "income"],
    "TFWS": ["income"],
    "OPEN": [],
}
_COMMON_NEEDS = ["scorecard", "marksheet", "domicile"]

_MSG = {
    "type_ok": {"en": "Looks like: {label}.", "mr": "हे दिसते: {label}.", "hi": "यह लगता है: {label}."},
    "type_unknown": {"en": "We could not tell which certificate this is. Check that the full page is visible.",
                     "mr": "हे कोणते प्रमाणपत्र आहे ते ओळखता आले नाही. संपूर्ण पान दिसत आहे का ते तपासा.",
                     "hi": "यह कौन-सा प्रमाणपत्र है, पहचान नहीं सके। जाँचें कि पूरा पेज दिख रहा है।"},
    "name_ok": {"en": "Name matches your profile ({name}).", "mr": "नाव तुमच्या प्रोफाइलशी जुळते ({name}).",
                "hi": "नाम आपकी प्रोफ़ाइल से मेल खाता है ({name})।"},
    "name_mismatch": {"en": "Name on the document ({found}) does not match your profile ({name}). A mismatch can stop verification; carry a gazette / affidavit if your name changed.",
                      "mr": "कागदपत्रावरील नाव ({found}) तुमच्या प्रोफाइलशी ({name}) जुळत नाही. यामुळे पडताळणी अडू शकते; नाव बदलले असल्यास गॅझेट / प्रतिज्ञापत्र सोबत ठेवा.",
                      "hi": "दस्तावेज़ पर नाम ({found}) आपकी प्रोफ़ाइल ({name}) से मेल नहीं खाता। इससे सत्यापन रुक सकता है; नाम बदला हो तो गजट / शपथपत्र साथ रखें।"},
    "name_not_checked": {"en": "Your name was not found in the document text, so it was not compared. Check it yourself.",
                         "mr": "कागदपत्रात तुमचे नाव सापडले नाही, त्यामुळे तुलना केली नाही. स्वतः तपासा.",
                         "hi": "दस्तावेज़ में आपका नाम नहीं मिला, इसलिए तुलना नहीं की। खुद जाँच लें।"},
    "name_profile_missing": {"en": "Add your full name in Profile to compare it with your documents.",
                             "mr": "कागदपत्रांशी तुलना करण्यासाठी प्रोफाइलमध्ये पूर्ण नाव भरा.",
                             "hi": "दस्तावेज़ों से मिलान के लिए प्रोफ़ाइल में पूरा नाम भरें।"},
    "expired": {"en": "Expired on {date}. Get a fresh certificate before CAP verification.",
                "mr": "{date} रोजी मुदत संपली. कॅप पडताळणीपूर्वी नवीन प्रमाणपत्र घ्या.",
                "hi": "{date} को समाप्त हो गया। कैप सत्यापन से पहले नया प्रमाणपत्र बनवाएँ।"},
    "expiring": {"en": "Valid until {date} — renew soon if CAP verification is after this date.",
                 "mr": "{date} पर्यंत वैध — कॅप पडताळणी यानंतर असल्यास लवकर नूतनीकरण करा.",
                 "hi": "{date} तक मान्य — कैप सत्यापन इसके बाद हो तो जल्दी नवीनीकरण कराएँ।"},
    "valid_until": {"en": "Valid until {date}.", "mr": "{date} पर्यंत वैध.", "hi": "{date} तक मान्य।"},
    "old_fy": {"en": "Issued on {date}, before the current financial year (from {fy}). CAP usually needs a certificate valid for the current year.",
               "mr": "{date} रोजी दिलेले, चालू आर्थिक वर्षापूर्वीचे ({fy} पासून). कॅपसाठी सहसा चालू वर्षासाठी वैध प्रमाणपत्र लागते.",
               "hi": "{date} को जारी, चालू वित्त वर्ष ({fy} से) से पहले का। कैप के लिए आमतौर पर चालू वर्ष का मान्य प्रमाणपत्र चाहिए।"},
    "issued_ok": {"en": "Issued on {date} (current financial year).", "mr": "{date} रोजी दिलेले (चालू आर्थिक वर्ष).",
                  "hi": "{date} को जारी (चालू वित्त वर्ष)।"},
    "no_date": {"en": "No issue or validity date found. Check the date on the certificate yourself.",
                "mr": "दिलेली किंवा वैधतेची तारीख सापडली नाही. प्रमाणपत्रावरील तारीख स्वतः तपासा.",
                "hi": "जारी या वैधता की तारीख नहीं मिली। प्रमाणपत्र पर तारीख खुद जाँचें।"},
    "ocr_low": {"en": "The photo/scan was hard to read. Upload a clearer copy for a reliable check.",
                "mr": "फोटो/स्कॅन वाचणे अवघड होते. अचूक तपासणीसाठी स्पष्ट प्रत अपलोड करा.",
                "hi": "फ़ोटो/स्कैन पढ़ना मुश्किल था। सही जाँच के लिए साफ़ कॉपी अपलोड करें।"},
    "ocr_ok": {"en": "Read from a photo/scan — small details may be missed.",
               "mr": "फोटो/स्कॅनमधून वाचले — छोटे तपशील सुटू शकतात.",
               "hi": "फ़ोटो/स्कैन से पढ़ा गया — छोटी जानकारी छूट सकती है।"},
    "category_need": {"en": "Needed for your category ({category}).", "mr": "तुमच्या प्रवर्गासाठी ({category}) आवश्यक.",
                      "hi": "आपकी कैटेगरी ({category}) के लिए आवश्यक।"},
    "category_not_needed": {"en": "Not usually required for your category ({category}).",
                            "mr": "तुमच्या प्रवर्गासाठी ({category}) सहसा आवश्यक नाही.",
                            "hi": "आपकी कैटेगरी ({category}) के लिए आमतौर पर ज़रूरी नहीं।"},
    "disclaimer": {"en": "This is an automatic pre-check, not official verification. Confirm at your facilitation centre.",
                   "mr": "ही स्वयंचलित पूर्व-तपासणी आहे, अधिकृत पडताळणी नाही. सुविधा केंद्रावर खात्री करा.",
                   "hi": "यह स्वचालित पूर्व-जाँच है, आधिकारिक सत्यापन नहीं। सुविधा केंद्र पर पुष्टि करें।"},
}

_DATE_RX = re.compile(r"\b(\d{1,2})[./\-](\d{1,2})[./\-](\d{4})\b")
_VALID_RX = re.compile(r"(valid\s*(?:up\s*to|upto|till|until)|validity|पर्यंत\s*वैध|वैध\s*राहील|तक\s*मान्य|मान्य\s*रहेगा)",
                       re.I)


def _m(key: str, lang: str, **kw) -> str:
    entry = _MSG[key]
    return (entry.get(lang) or entry["en"]).format(**kw)


def detect_type(text: str) -> Optional[str]:
    low = text.lower()
    best, best_score = None, 0
    for key, spec in DOC_TYPES.items():
        score = sum(low.count(k.lower()) for k in spec["keywords"])
        if score > best_score:
            best, best_score = key, score
    return best


def _dates(text: str) -> List[Dict[str, Any]]:
    out = []
    for m in _DATE_RX.finditer(text):
        d, mth, y = (int(x) for x in m.groups())
        try:
            date = dt.date(y, mth, d)
        except ValueError:
            continue
        if not (2000 <= y <= 2100):
            continue
        window = text[max(0, m.start() - 60): m.start()]
        out.append({"date": date, "validity": bool(_VALID_RX.search(window))})
    return out


def _fy_start(today: dt.date) -> dt.date:
    return dt.date(today.year if today.month >= 4 else today.year - 1, 4, 1)


def _name_tokens(name: str) -> List[str]:
    return [t for t in re.findall(r"[a-zऀ-ॿ]+", (name or "").lower()) if len(t) > 1]


def _name_check(text: str, profile_name: Optional[str], found_name: Optional[str]) -> Dict[str, Any]:
    if not profile_name or profile_name.strip().lower() in ("student", ""):
        return {"status": "info", "key": "name_profile_missing", "params": {}}
    want = _name_tokens(profile_name)
    low = text.lower()
    present = [t for t in want if t in low]
    if found_name:
        ratio = SequenceMatcher(None, " ".join(sorted(_name_tokens(found_name))), " ".join(sorted(want))).ratio()
        if ratio >= 0.8 or (want and len(present) == len(want)):
            return {"status": "ok", "key": "name_ok", "params": {"name": profile_name}}
        return {"status": "warn", "key": "name_mismatch", "params": {"found": found_name, "name": profile_name}}
    if want and len(present) >= max(1, len(want) - 1):
        return {"status": "ok", "key": "name_ok", "params": {"name": profile_name}}
    return {"status": "info", "key": "name_not_checked", "params": {}}


def check_document(doc: Dict[str, Any], profile: Optional[Dict[str, Any]] = None, lang: str = "en",
                   today: Optional[dt.date] = None) -> Dict[str, Any]:
    """Run the checks on an ingested document (as stored by DocumentService)."""
    lang = lang if lang in ("en", "mr", "hi") else "en"
    today = today or dt.date.today()
    profile = profile or {}
    pages = doc.get("pages") or []
    text = "\n".join(p.get("text") or "" for p in pages).translate(_DEVANAGARI_DIGITS)
    facts = doc.get("facts") or {}
    checks: List[Dict[str, Any]] = []

    doc_type = detect_type(text)
    if doc_type:
        checks.append({"id": "type", "status": "ok", "key": "type_ok",
                       "params": {"label": DOC_TYPES[doc_type]["label"][lang]}})
    else:
        checks.append({"id": "type", "status": "warn", "key": "type_unknown", "params": {}})

    nc = _name_check(text, profile.get("name"), facts.get("candidate_name"))
    checks.append({"id": "name", **nc})

    dates = _dates(text)
    validity = [d["date"] for d in dates if d["validity"]]
    issued = [d["date"] for d in dates if not d["validity"] and d["date"] <= today]
    detected: Dict[str, Any] = {}
    if validity:
        until = max(validity)
        detected["valid_until"] = until.isoformat()
        if until < today:
            checks.append({"id": "date", "status": "fail", "key": "expired", "params": {"date": until.strftime("%d/%m/%Y")}})
        elif (until - today).days <= 60:
            checks.append({"id": "date", "status": "warn", "key": "expiring", "params": {"date": until.strftime("%d/%m/%Y")}})
        else:
            checks.append({"id": "date", "status": "ok", "key": "valid_until", "params": {"date": until.strftime("%d/%m/%Y")}})
    elif issued:
        issue = max(issued)
        detected["issued_on"] = issue.isoformat()
        if doc_type and DOC_TYPES[doc_type]["annual"]:
            fy = _fy_start(today)
            if issue < fy:
                checks.append({"id": "date", "status": "warn", "key": "old_fy",
                               "params": {"date": issue.strftime("%d/%m/%Y"), "fy": fy.strftime("%d/%m/%Y")}})
            else:
                checks.append({"id": "date", "status": "ok", "key": "issued_ok",
                               "params": {"date": issue.strftime("%d/%m/%Y")}})
    elif doc_type and doc_type not in ("scorecard", "allotment", "marksheet"):
        checks.append({"id": "date", "status": "warn", "key": "no_date", "params": {}})

    if any(p.get("ocr") for p in pages) or facts.get("_ocr"):
        readable = len(text.strip()) >= 200
        checks.append({"id": "readability", "status": "ok" if readable else "warn",
                       "key": "ocr_ok" if readable else "ocr_low", "params": {}})

    category = (profile.get("category") or "OPEN").upper()
    cat_key = next((k for k in _CATEGORY_NEEDS if category.startswith(k)), "OPEN")
    needed = _COMMON_NEEDS + _CATEGORY_NEEDS[cat_key]
    if doc_type and doc_type not in _COMMON_NEEDS and doc_type not in ("allotment",):
        if doc_type in needed:
            checks.append({"id": "category", "status": "ok", "key": "category_need", "params": {"category": category}})
        else:
            checks.append({"id": "category", "status": "info", "key": "category_not_needed",
                           "params": {"category": category}})

    for c in checks:
        c["message"] = _m(c["key"], lang, **c["params"])
    worst = "fail" if any(c["status"] == "fail" for c in checks) else (
        "warn" if any(c["status"] == "warn" for c in checks) else "ok")
    return {
        "doc_type": doc_type or "unknown",
        "doc_type_label": DOC_TYPES[doc_type]["label"][lang] if doc_type else None,
        "overall": worst,
        "checks": checks,
        "detected": detected,
        "required_for_category": [{"id": k, "label": DOC_TYPES[k]["label"][lang]} for k in needed],
        "disclaimer": _m("disclaimer", lang),
    }
