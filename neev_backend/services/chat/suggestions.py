# -*- coding: utf-8 -*-
"""Personalised quick-question chips for the chat screen (en / mr / hi)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

_T = {
    "colleges_full": {"en": "Colleges for {branch} at {pct} percentile in {city}",
                      "mr": "{city} मध्ये {pct} पर्सेंटाइलवर {branch} साठी कॉलेज सुचवा",
                      "hi": "{city} में {pct} परसेंटाइल पर {branch} के लिए कॉलेज बताइए"},
    "colleges_pct": {"en": "Colleges for {branch} at {pct} percentile",
                     "mr": "{pct} पर्सेंटाइलवर {branch} साठी कॉलेज सुचवा",
                     "hi": "{pct} परसेंटाइल पर {branch} के लिए कॉलेज बताइए"},
    "category_pct": {"en": "Best colleges for {category} category at {pct} percentile",
                     "mr": "{category} प्रवर्गासाठी {pct} पर्सेंटाइलवर सर्वोत्तम कॉलेज",
                     "hi": "{category} कैटेगरी के लिए {pct} परसेंटाइल पर सबसे अच्छे कॉलेज"},
    "aptitude_branch": {"en": "Colleges for {branch} at my percentile",
                        "mr": "माझ्या पर्सेंटाइलवर {branch} साठी कॉलेज",
                        "hi": "मेरे परसेंटाइल पर {branch} के लिए कॉलेज"},
    "docs_category": {"en": "Documents needed for {category} category at CAP",
                      "mr": "कॅपसाठी {category} प्रवर्गाला कोणती कागदपत्रे लागतात?",
                      "hi": "कैप के लिए {category} कैटेगरी को कौन-से दस्तावेज़ चाहिए?"},
    "docs": {"en": "What documents are needed for CAP?", "mr": "कॅपसाठी कोणती कागदपत्रे लागतात?",
             "hi": "कैप के लिए कौन-से दस्तावेज़ चाहिए?"},
    "compare": {"en": "Compare COEP and PICT for Computer Engineering",
                "mr": "कॉम्प्युटर इंजिनिअरिंगसाठी COEP आणि PICT ची तुलना करा",
                "hi": "कंप्यूटर इंजीनियरिंग के लिए COEP और PICT की तुलना कीजिए"},
    "cap_rounds": {"en": "How do CAP rounds work?", "mr": "कॅप फेऱ्या कशा चालतात?", "hi": "कैप राउंड कैसे काम करते हैं?"},
    "set_pct": {"en": "My percentile is 90", "mr": "माझा पर्सेंटाइल 90 आहे", "hi": "मेरा परसेंटाइल 90 है"},
    "fees_city": {"en": "Low-fee government colleges in {city}", "mr": "{city} मधील कमी फी असलेली सरकारी कॉलेज",
                  "hi": "{city} में कम फ़ीस वाले सरकारी कॉलेज"},
    "pdf": {"en": "Which colleges suit the percentile in my uploaded scorecard?",
            "mr": "माझ्या अपलोड केलेल्या स्कोअरकार्डमधील पर्सेंटाइलसाठी कोणती कॉलेज योग्य?",
            "hi": "मेरे अपलोड किए स्कोरकार्ड के परसेंटाइल के लिए कौन-से कॉलेज सही हैं?"},
}

_BRANCH_LOCAL = {
    "Computer Engineering": {"mr": "कॉम्प्युटर इंजिनिअरिंग", "hi": "कंप्यूटर इंजीनियरिंग"},
    "Information Technology": {"mr": "माहिती तंत्रज्ञान", "hi": "सूचना प्रौद्योगिकी"},
    "Mechanical Engineering": {"mr": "मेकॅनिकल इंजिनिअरिंग", "hi": "मैकेनिकल इंजीनियरिंग"},
    "Civil Engineering": {"mr": "सिव्हिल इंजिनिअरिंग", "hi": "सिविल इंजीनियरिंग"},
    "Electrical Engineering": {"mr": "इलेक्ट्रिकल इंजिनिअरिंग", "hi": "इलेक्ट्रिकल इंजीनियरिंग"},
}


def _branch(name: str, lang: str) -> str:
    return _BRANCH_LOCAL.get(name, {}).get(lang, name)


def _fmt_pct(v: Any) -> str:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    return f"{f:.2f}".rstrip("0").rstrip(".")


def build_suggestions(ctx: Optional[Dict[str, Any]], lang: str = "en", has_documents: bool = False,
                      aptitude_branch: Optional[str] = None, limit: int = 6) -> List[str]:
    lang = lang if lang in ("en", "mr", "hi") else "en"
    ctx = ctx or {}
    out: List[str] = []

    def add(key: str, **kw):
        text = _T[key].get(lang) or _T[key]["en"]
        try:
            text = text.format(**kw)
        except KeyError:
            return
        if text not in out:
            out.append(text)

    pct = ctx.get("percentile")
    branches = ctx.get("preferred_branches") or []
    branch = _branch(branches[0], lang) if branches else None
    locations = ctx.get("locations") or []
    city = locations[0] if locations else (ctx.get("district") if ctx.get("district") not in (None, "Maharashtra") else None)
    category = (ctx.get("category") or "OPEN").upper()

    if pct is not None:
        if branch and city:
            add("colleges_full", branch=branch, pct=_fmt_pct(pct), city=city)
        add("colleges_pct", branch=branch or _branch("Computer Engineering", lang), pct=_fmt_pct(pct))
        if aptitude_branch:
            add("aptitude_branch", branch=aptitude_branch)
        if category != "OPEN":
            add("category_pct", category=category, pct=_fmt_pct(pct))
    else:
        add("set_pct")
    if has_documents:
        add("pdf")
    add("docs_category", category=category) if category != "OPEN" else add("docs")
    if city:
        add("fees_city", city=city)
    add("compare")
    add("cap_rounds")
    return out[:limit]
