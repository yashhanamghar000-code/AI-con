# -*- coding: utf-8 -*-
"""
Chat localisation (English / मराठी / हिंदी).

* ``normalize_query`` maps Marathi/Hindi admission vocabulary (Devanagari or romanised) and
  Devanagari digits onto the English keywords the CAP pipeline understands, so
  "पुण्यातील कॉम्प्युटर कॉलेज ९५ पर्सेंटाइल ओबीसी" is answered like
  "Pune Computer Engineering colleges 95 percentile OBC". The original wording is kept for display.
* ``t`` returns the fixed strings of a ``StructuredAnswer`` (titles, summaries, headings,
  follow-ups, disclaimer) in the selected language. College names, institute codes and 9-digit DTE
  choice codes are never translated, so students can match them on the CAP portal.
"""

from __future__ import annotations

import re
from typing import Dict, Iterable, List

from admiro_backend.services.chat.i18n_answers import (  # noqa: F401  (re-exported helpers)
    LINES as _LINES, localize_category_meaning, localize_evidence_line, localize_fee, localize_label,
    localize_pdf_summary, localize_reason, localize_roi, term)

SUPPORTED = ("en", "mr", "hi")
_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_DEVANAGARI_RE = re.compile(r"[ऀ-ॿ]")


def normalize_language(lang: str | None) -> str:
    lang = (lang or "en").strip().lower()[:2]
    return lang if lang in SUPPORTED else "en"


# Longest phrases first so "नवी मुंबई" wins over "मुंबई".
_TERMS: Dict[str, str] = {
    # cities
    "नवी मुंबई": "Navi Mumbai", "छत्रपती संभाजीनगर": "Aurangabad", "संभाजीनगर": "Aurangabad",
    "पुण्यातील": "Pune", "पुण्यात": "Pune", "पुण्याच्या": "Pune", "पुणे": "Pune", "पुना": "Pune",
    "मुंबईतील": "Mumbai", "मुंबईत": "Mumbai", "मुंबई": "Mumbai", "नागपूर": "Nagpur", "नागपुर": "Nagpur",
    "नाशिक": "Nashik", "नासिक": "Nashik", "औरंगाबाद": "Aurangabad", "कोल्हापूर": "Kolhapur", "ठाणे": "Thane",
    "सांगली": "Sangli", "सातारा": "Satara", "अमरावती": "Amravati", "सोलापूर": "Solapur", "लातूर": "Latur",
    "जळगाव": "Jalgaon", "अहमदनगर": "Ahmednagar", "नांदेड": "Nanded",
    # branches
    "माहिती तंत्रज्ञान": "Information Technology", "सूचना प्रौद्योगिकी": "Information Technology",
    "इन्फॉर्मेशन टेक्नॉलॉजी": "Information Technology", "इंफॉर्मेशन टेक्नोलॉजी": "Information Technology",
    "इन्फॉर्मेशन टेक्नोलॉजी": "Information Technology", "इंफॉर्मेशन टेक्नॉलॉजी": "Information Technology",
    # trend wording, so "how did it change over the years" reaches the trend answer
    "वर्षानुसार कसा बदलला": "changed over the years", "सालों में कैसे बदला": "changed over the years",
    "कृत्रिम बुद्धिमत्ता": "Artificial Intelligence and Data Science", "आर्टिफिशियल इंटेलिजेंस": "Artificial Intelligence",
    "डेटा सायन्स": "Data Science", "डेटा साइंस": "Data Science",
    "कॉम्प्युटर": "Computer Engineering", "कम्प्युटर": "Computer Engineering", "कंप्यूटर": "Computer Engineering",
    "कम्प्यूटर": "Computer Engineering", "संगणक": "Computer Engineering",
    "आयटी": "Information Technology", "मेकॅनिकल": "Mechanical", "मैकेनिकल": "Mechanical", "मेकेनिकल": "Mechanical", "मकैनिकल": "Mechanical", "यांत्रिकी": "Mechanical",
    "सिव्हिल": "Civil", "सिविल": "Civil", "स्थापत्य": "Civil", "इलेक्ट्रिकल": "Electrical", "विद्युत": "Electrical",
    "इलेक्ट्रॉनिक्स": "Electronics and Telecommunication", "इलेक्ट्रोनिक्स": "Electronics and Telecommunication", "केमिकल": "Chemical",
    # categories
    "खुल्या प्रवर्गात": "OPEN", "खुला": "OPEN", "खुल्या": "OPEN", "ओपन": "OPEN", "सामान्य": "OPEN",
    "ओबीसी": "OBC", "एससी": "SC", "एसटी": "ST", "ईडब्ल्यूएस": "EWS", "टीएफडब्ल्यूएस": "TFWS",
    "एसईबीसी": "SEBC", "अनुसूचित जाती": "SC", "अनुसूचित जमाती": "ST", "अनुसूचित जाति": "SC",
    "अनुसूचित जनजाति": "ST",
    # admission vocabulary
    "कॉलेजेस": "colleges", "कॉलेज": "colleges", "महाविद्यालये": "colleges", "महाविद्यालय": "college",
    "पर्सेंटाइल": "percentile", "पर्सेंटाईल": "percentile", "परसेंटाइल": "percentile", "परसेंटाईल": "percentile",
    "पर्सेन्टाइल": "percentile", "परसेन्टाइल": "percentile", "पर्सेंटाइल्स": "percentile", "पर्सेंटाईल्स": "percentile", "टक्केवारी": "percentile", "प्रतिशत": "percent",
    "कट ऑफ": "cutoff", "कटऑफ": "cutoff", "शुल्क": "fees", "फीस": "fees", "फी": "fees",
    "प्रवेश": "admission", "ॲडमिशन": "admission", "एडमिशन": "admission", "दाखिला": "admission",
    "तुलना": "compare", "कागदपत्रे": "documents", "कागदपत्र": "documents", "दस्तावेज़": "documents",
    "दस्तावेज": "documents", "शिष्यवृत्ती": "scholarship", "छात्रवृत्ति": "scholarship", "प्लेसमेंट": "placement",
    "वसतिगृह": "hostel", "हॉस्टल": "hostel", "फेरी": "round", "राउंड": "round", "शाखा": "branch",
    "ब्रांच": "branch", "इंजिनिअरिंग": "engineering", "इंजीनियरिंग": "engineering", "अभियांत्रिकी": "engineering",
    "सुचवा": "suggest", "सांगा": "suggest", "बताइए": "suggest", "बताओ": "suggest", "बताएं": "suggest",
    "समजावून सांगा": "explain", "समजावून सांग": "explain", "समझाइए": "explain", "समझाएं": "explain",
    "समझाओ": "explain", "प्रक्रिया": "process", "प्रोसेस": "process",
    "ऑप्शन फॉर्म": "option form", "पसंतीक्रम": "option form", "मेरिट": "merit", "गुणवत्ता यादी": "merit list",
    # CAP rules vocabulary
    "फ्रीझ": "freeze", "फ्रीज": "freeze", "फ़्रीज़": "freeze", "फ़्रीज": "freeze", "फ्लोट": "float", "फ़्लोट": "float",
    "स्लाइड": "slide", "स्लाईड": "slide", "बेटरमेंट": "betterment",
    "पहिली पसंती": "first preference", "पहली पसंद": "first preference",
    "होम युनिव्हर्सिटी": "home university", "होम यूनिवर्सिटी": "home university",
    "पात्र": "eligible", "किती CAP फेऱ्या": "how many CAP rounds", "किती फेऱ्या": "how many rounds",
    "कितने CAP राउंड": "how many CAP rounds", "कितने राउंड": "how many rounds", "फेऱ्या": "rounds",
    "म्हणजे काय": "what is", "क्या होती है": "what is", "क्या होता है": "what happens", "काय होते": "what happens",
    # romanised Marathi / Hindi glue words that otherwise confuse the parser
    "madhe": "in", "madhye": "in", "madhil": "in", "mein": "in",
}
_TERM_PATTERNS = [(re.compile(re.escape(k) if _DEVANAGARI_RE.search(k) else rf"\b{re.escape(k.strip())}\b",
                              re.IGNORECASE), v)
                  for k, v in sorted(_TERMS.items(), key=lambda kv: -len(kv[0]))]


def _chip_key(text: str) -> str:
    return re.sub(r"[\s?!।.]+", " ", (text or "").translate(_DEVANAGARI_DIGITS)).strip().lower()


def normalize_query(query: str) -> str:
    """English-keyword version of a Marathi/Hindi/Hinglish query (unchanged for plain English)."""
    # A tapped follow-up chip is answered exactly like its English original.
    chip = _CHIP_TO_EN.get(_chip_key(query))
    if chip:
        return chip
    out = (query or "").translate(_DEVANAGARI_DIGITS)
    if not _DEVANAGARI_RE.search(out) and not re.search(r"\b(madhe|madhye|madhil|mein)\b", out, re.I):
        return out
    for rx, repl in _TERM_PATTERNS:
        out = rx.sub(f" {repl} ", out)
    # Leftover Devanagari is conversational glue ("मला", "आहे", "के लिए"): drop it for the parser.
    out = re.sub(r"[ऀ-ॿ]+", " ", out)
    out = re.sub(r"\s+([,.?!%])", r"\1", out)
    return re.sub(r"\s{2,}", " ", out).strip()


def is_indic(text: str) -> bool:
    return bool(_DEVANAGARI_RE.search(text or ""))


_STRINGS: Dict[str, Dict[str, str]] = {
    "guidance_title": {"en": "Admiro Guidance", "mr": "Admiro मार्गदर्शन", "hi": "Admiro मार्गदर्शन"},
    "cut_headline": {"en": "Latest {cat} cutoff: {pct} percentile ({year}, Round {rnd}).",
                     "mr": "{cat} चा नवीनतम कटऑफ: {pct} पर्सेंटाइल ({year}, फेरी {rnd}).",
                     "hi": "{cat} का नवीनतम कटऑफ़: {pct} पर्सेंटाइल ({year}, राउंड {rnd})।"},
    "cut_above": {"en": "Your {mine} is above it, so this looks like a safe choice.",
                  "mr": "तुमचे {mine} त्यापेक्षा जास्त आहेत, त्यामुळे हा सुरक्षित पर्याय दिसतो.",
                  "hi": "आपका {mine} इससे ज़्यादा है, इसलिए यह सुरक्षित विकल्प लगता है।"},
    "cut_near": {"en": "Your {mine} is close to it, so keep it as a target choice.",
                 "mr": "तुमचे {mine} त्याच्या जवळ आहेत, त्यामुळे हा टार्गेट पर्याय ठेवा.",
                 "hi": "आपका {mine} इसके क़रीब है, इसलिए इसे टारगेट विकल्प रखें।"},
    "cut_below": {"en": "Your {mine} is below it, so treat this as a dream choice and keep safer options too.",
                  "mr": "तुमचे {mine} त्यापेक्षा कमी आहेत, त्यामुळे हा ड्रीम पर्याय समजा आणि सुरक्षित पर्यायही ठेवा.",
                  "hi": "आपका {mine} इससे कम है, इसलिए इसे ड्रीम विकल्प मानें और सुरक्षित विकल्प भी रखें।"},
    "key_facts": {"en": "Key facts", "mr": "मुख्य माहिती", "hi": "मुख्य जानकारी"},
    "guidance_summary": {"en": "Here it is in simple steps.", "mr": "खाली सोप्या टप्प्यांत माहिती दिली आहे.",
                         "hi": "नीचे आसान चरणों में जानकारी दी गई है।"},
    "shortlist_title": {"en": "Verified Shortlist ({n} Institutes)", "mr": "पडताळलेली यादी ({n} संस्था)",
                        "hi": "सत्यापित सूची ({n} संस्थान)"},
    "shortlist_summary": {
        "en": "Found {n} matching institutes{loc}{pct}{cat} — {reach} Reach, {target} Target, {safety} Safety.",
        "mr": "{n} जुळणाऱ्या संस्था सापडल्या{loc}{pct}{cat} — {reach} रीच, {target} टार्गेट, {safety} सेफ.",
        "hi": "{n} मिलते-जुलते संस्थान मिले{loc}{pct}{cat} — {reach} रीच, {target} टारगेट, {safety} सेफ।",
    },
    "in_loc": {"en": " in {loc}", "mr": " ({loc} मध्ये)", "hi": " ({loc} में)"},
    "for_pct": {"en": " for {pct}%ile", "mr": " {pct} पर्सेंटाइलसाठी", "hi": " {pct} पर्सेंटाइल के लिए"},
    "response_ready": {"en": "Response ready.", "mr": "उत्तर तयार आहे.", "hi": "जवाब तैयार है।"},
    "pdf_title": {"en": "Answer from your uploaded PDF", "mr": "तुमच्या अपलोड केलेल्या PDF मधून उत्तर",
                  "hi": "आपकी अपलोड की गई PDF से जवाब"},
    "pdf_heading": {"en": "From your uploaded PDF: {name}", "mr": "तुमच्या PDF मधून: {name}",
                    "hi": "आपकी PDF से: {name}"},
    "pdf_facts": {"en": "Key facts found in the PDF", "mr": "PDF मधील मुख्य माहिती", "hi": "PDF में मिली मुख्य जानकारी"},
    "pdf_lines": {"en": "Relevant lines from the PDF", "mr": "PDF मधील संबंधित ओळी", "hi": "PDF की संबंधित पंक्तियाँ"},
    "pdf_none": {
        "en": "I could not find lines in {name} that match your question. Try asking with words used in the PDF "
              "(for example a college name, branch or code).",
        "mr": "{name} मध्ये तुमच्या प्रश्नाशी जुळणाऱ्या ओळी सापडल्या नाहीत. PDF मधील शब्द वापरून विचारा "
              "(उदा. कॉलेजचे नाव, शाखा किंवा कोड).",
        "hi": "{name} में आपके सवाल से मिलती पंक्तियाँ नहीं मिलीं। PDF में इस्तेमाल हुए शब्दों से पूछें "
              "(जैसे कॉलेज का नाम, ब्रांच या कोड)।",
    },
    "cap_heading": {"en": "Verified CAP records", "mr": "पडताळलेल्या CAP नोंदी", "hi": "सत्यापित CAP रिकॉर्ड"},
    "fact_percentile": {"en": "Percentile", "mr": "पर्सेंटाइल", "hi": "पर्सेंटाइल"},
    "fact_category": {"en": "Category", "mr": "प्रवर्ग", "hi": "कैटेगरी"},
    "fact_merit_number": {"en": "Merit number", "mr": "मेरिट क्रमांक", "hi": "मेरिट नंबर"},
    "fact_exam": {"en": "Exam", "mr": "परीक्षा", "hi": "परीक्षा"},
    "fact_choice_codes": {"en": "DTE choice codes", "mr": "DTE चॉइस कोड", "hi": "DTE चॉइस कोड"},
    "fact_institute_codes": {"en": "Institute codes", "mr": "संस्था कोड", "hi": "संस्थान कोड"},
    "fact_fee_amounts": {"en": "Fee amounts", "mr": "फी रक्कम", "hi": "फीस राशि"},
    "pdf_applied": {
        "en": "Using the percentile/category from your PDF for this answer.",
        "mr": "या उत्तरासाठी तुमच्या PDF मधील पर्सेंटाइल/प्रवर्ग वापरला आहे.",
        "hi": "इस जवाब के लिए आपकी PDF का पर्सेंटाइल/कैटेगरी इस्तेमाल किया गया है।",
    },
    "disclaimer": {
        "en": "Decision-support estimates grounded in historical CAP records; not an admission guarantee.",
        "mr": "हे अंदाज मागील CAP नोंदींवर आधारित निर्णय-सहाय्य आहेत; प्रवेशाची हमी नाही.",
        "hi": "ये अनुमान पिछले CAP रिकॉर्ड पर आधारित निर्णय-सहायता हैं; एडमिशन की गारंटी नहीं।",
    },
    # Shown only when part of the answer is quoted source text that could not be translated
    # (e.g. college-profile passages or lines quoted from an uploaded PDF).
    "translation_note": {
        "en": "",
        "mr": "टीप: मूळ स्रोतांतील काही मजकूर (उदा. कॉलेज प्रोफाइल किंवा PDF मधील उद्धृत ओळी) मूळ इंग्रजीतच ठेवला आहे.",
        "hi": "नोट: मूल स्रोतों का कुछ पाठ (जैसे कॉलेज प्रोफ़ाइल या PDF की उद्धृत पंक्तियाँ) मूल अंग्रेज़ी में ही रखा गया है।",
    },
}

_HEADINGS: Dict[str, Dict[str, str]] = {
    "Overview": {"mr": "आढावा", "hi": "सारांश"},
    "Verified Facts & Cutoffs": {"mr": "पडताळलेली माहिती आणि कटऑफ", "hi": "सत्यापित तथ्य और कटऑफ"},
    "Your Applied Profile": {"mr": "वापरलेली तुमची प्रोफाइल", "hi": "इस्तेमाल की गई आपकी प्रोफ़ाइल"},
    "Official Source References": {"mr": "अधिकृत स्रोत संदर्भ", "hi": "आधिकारिक स्रोत संदर्भ"},
}

_FOLLOW_UPS: Dict[str, Dict[str, List[str]]] = {
    "shortlist": {
        "en": ["Show 6-year cutoff trends", "Rank these by ROI", "Compare top 2 options", "Audit my option form"],
        "mr": ["6 वर्षांचा कटऑफ ट्रेंड दाखवा", "ROI नुसार क्रम लावा", "पहिल्या 2 पर्यायांची तुलना करा",
               "माझा ऑप्शन फॉर्म तपासा"],
        "hi": ["6 साल का कटऑफ ट्रेंड दिखाइए", "ROI के हिसाब से रैंक कीजिए", "टॉप 2 विकल्पों की तुलना कीजिए",
               "मेरा ऑप्शन फॉर्म जाँचिए"],
    },
    # Added after a shortlist: these two run the planner tools on the student's saved option form.
    "shortlist_tools": {
        "en": ["Simulate my CAP rounds", "4-year cost of my option form colleges"],
        "mr": ["माझ्या CAP फेऱ्या सिम्युलेट करा", "माझ्या ऑप्शन फॉर्ममधील कॉलेजांचा 4 वर्षांचा खर्च"],
        "hi": ["मेरे CAP राउंड सिम्युलेट करें", "मेरे ऑप्शन फॉर्म के कॉलेजों का 4 साल का खर्च"],
    },
    "clarify": {
        "en": ["Suggest Pune Computer colleges for my percentile", "Compare COEP vs PICT for Computer Engineering",
               "Explain CAP Round 1 Freeze vs Float rules"],
        "mr": ["माझ्या पर्सेंटाइलसाठी पुण्यातील कॉम्प्युटर कॉलेज सुचवा", "COEP आणि PICT ची कॉम्प्युटरसाठी तुलना करा",
               "CAP फेरी 1 फ्रीझ आणि फ्लोट नियम समजावून सांगा"],
        "hi": ["मेरे पर्सेंटाइल के लिए पुणे के कंप्यूटर कॉलेज बताइए", "कंप्यूटर के लिए COEP और PICT की तुलना कीजिए",
               "CAP राउंड 1 फ्रीज़ और फ्लोट नियम समझाइए"],
    },
    "default": {
        "en": ["Show multi-year cutoff trend", "Suggest similar colleges in my percentile range",
               "Show fee concessions and documents needed"],
        "mr": ["अनेक वर्षांचा कटऑफ ट्रेंड दाखवा", "माझ्या पर्सेंटाइलमधील तत्सम कॉलेज सुचवा",
               "फी सवलती आणि लागणारी कागदपत्रे दाखवा"],
        "hi": ["कई सालों का कटऑफ ट्रेंड दिखाइए", "मेरे पर्सेंटाइल रेंज में मिलते-जुलते कॉलेज बताइए",
               "फीस छूट और ज़रूरी दस्तावेज़ दिखाइए"],
    },
    "pdf": {
        "en": ["Summarise this PDF", "Which colleges fit the percentile in this PDF?",
               "Check the choice codes in this PDF"],
        "mr": ["या PDF चा सारांश द्या", "या PDF मधील पर्सेंटाइलसाठी कोणती कॉलेज योग्य आहेत?",
               "या PDF मधील चॉइस कोड तपासा"],
        "hi": ["इस PDF का सारांश दीजिए", "इस PDF के पर्सेंटाइल के लिए कौन-से कॉलेज सही हैं?",
               "इस PDF के चॉइस कोड जाँचिए"],
    },
    "guardrail": {
        "en": ["Suggest colleges for my percentile", "Explain the CAP round process", "Which documents do I need for CAP?"],
        "mr": ["माझ्या पर्सेंटाइलसाठी कॉलेज सुचवा", "CAP फेरी प्रक्रिया समजावून सांगा", "CAP साठी कोणती कागदपत्रे लागतात?"],
        "hi": ["मेरे पर्सेंटाइल के लिए कॉलेज बताइए", "CAP राउंड प्रक्रिया समझाइए", "CAP के लिए कौन-से दस्तावेज़ चाहिए?"],
    },
}

# Localised follow-up chip text -> the English chip it stands for (see normalize_query).
_CHIP_TO_EN: Dict[str, str] = {
    _chip_key(local): en
    for table in _FOLLOW_UPS.values()
    for lang in ("mr", "hi")
    for local, en in zip(table[lang], table["en"])
}

_CITATIONS = {
    "en": ["Maharashtra State CET Cell Official CAP Cutoff Bulletins",
           "Fee Regulating Authority (FRA) Maharashtra & NIRF Disclosures"],
    "mr": ["महाराष्ट्र राज्य CET सेल — अधिकृत CAP कटऑफ (Maharashtra State CET Cell)",
           "शुल्क नियामक प्राधिकरण (FRA) महाराष्ट्र व NIRF माहिती"],
    "hi": ["महाराष्ट्र राज्य CET सेल — आधिकारिक CAP कटऑफ (Maharashtra State CET Cell)",
           "शुल्क नियामक प्राधिकरण (FRA) महाराष्ट्र और NIRF जानकारी"],
}


def t(key: str, lang: str = "en", **kw) -> str:
    table = _STRINGS.get(key) or _LINES.get(key, {})
    s = table.get(lang) or table.get("en") or key
    return s.format(**kw) if kw else s


def heading(text: str, lang: str) -> str:
    if lang == "en":
        return text
    return _HEADINGS.get(text, {}).get(lang, text)


def follow_ups(kind: str, lang: str) -> List[str]:
    table = _FOLLOW_UPS.get(kind) or _FOLLOW_UPS["default"]
    return list(table.get(lang) or table["en"])


def default_citations(lang: str) -> List[str]:
    return list(_CITATIONS.get(lang) or _CITATIONS["en"])


# Words that are not a sign of untranslated prose: acronyms and tokens kept on purpose.
_PROSE_WORD = re.compile(r"(?<![\w'’.-])[a-z][a-z'’]{3,}(?![\w'’-])")
_KEEP_SPANS = re.compile(r"`[^`]*`|\[[^\]]*\]|https?://\S+|\S*[\d_/\\]\S*|\S+\.(?:pdf|py|json)\b")


def untranslated_lines(lines: Iterable[str]) -> List[str]:
    """Lines of a non-English answer that still read as English prose.

    College/branch names are Title Case and survive; code spans, citation tags, URLs, file names and
    tokens with digits are ignored. A line counts as untranslated when it has no Devanagari and at
    least one lower-case English word, or has Devanagari but three or more such words (quoted text).
    """
    out = []
    for line in lines:
        text = _KEEP_SPANS.sub(" ", line or "")
        words = _PROSE_WORD.findall(text)
        if (not is_indic(text) and words) or len(words) >= 3:
            out.append(line)
    return out


def needs_translation_note(sections: Iterable[Dict]) -> bool:
    lines: List[str] = []
    for sec in sections or []:
        lines.append(str(sec.get("heading") or ""))
        lines.extend(str(i) for i in sec.get("items") or [])
    return bool(untranslated_lines(lines))
