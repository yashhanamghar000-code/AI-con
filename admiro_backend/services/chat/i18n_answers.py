# -*- coding: utf-8 -*-
"""
Answer-line templates for Marathi / Hindi chat answers.

The CAP pipeline (orchestrator, agents, chat service) builds its answer text from fixed templates.
Every template that reaches a student lives here as ``{"en": ..., "mr": ..., "hi": ...}`` and is
rendered with ``i18n.t(key, lang, **fields)`` at the point the line is generated. The English text is
the exact wording the pipeline always produced, so English answers do not change.

A few lines are not built by the answer code itself but come from shared data producers whose English
text must stay as-is for other consumers (the LLM prompt, ``raw_evidence``, PDF reports): cutoff
evidence rows, trend rows, ROI summaries, fee strings and forecaster reasons. Those are rendered for
display by the small, explicit pattern functions at the bottom of this module; each pattern mirrors one
producer template. Anything that matches no pattern (e.g. free text quoted from a college profile or an
uploaded PDF) is returned unchanged, and the chat service then shows the translation note.

Proper nouns stay as they are: college and branch names, institute/choice codes, category tokens
(GOPENS, TFWS ...), numbers, ₹ amounts, URLs and citation source names.
"""

from __future__ import annotations

import re
from typing import Dict, Optional

LINES: Dict[str, Dict[str, str]] = {
    # ------------------------------------------------------------------ shared fragments
    "code_paren": {"en": " (Code: `{code}`)", "mr": " (कोड: `{code}`)", "hi": " (कोड: `{code}`)"},
    "code_paren_plain": {"en": " (Code: {code})", "mr": " (कोड: {code})", "hi": " (कोड: {code})"},
    "data_unavailable": {"en": "Data unavailable", "mr": "माहिती उपलब्ध नाही", "hi": "जानकारी उपलब्ध नहीं"},
    "unavailable": {"en": "Unavailable", "mr": "उपलब्ध नाही", "hi": "उपलब्ध नहीं"},
    "pending": {"en": "Pending", "mr": "प्रलंबित", "hi": "लंबित"},
    "unspecified": {"en": "unspecified", "mr": "नमूद नाही", "hi": "निर्दिष्ट नहीं"},
    "student": {"en": "Student", "mr": "विद्यार्थी", "hi": "छात्र"},
    "tier_reach": {"en": "Reach", "mr": "रीच", "hi": "रीच"},
    "tier_target": {"en": "Target", "mr": "टार्गेट", "hi": "टारगेट"},
    "tier_safety": {"en": "Safety", "mr": "सेफ", "hi": "सेफ"},
    "tier_match": {"en": "Match", "mr": "मॅच", "hi": "मैच"},
    "tier_safe": {"en": "Safe", "mr": "सेफ", "hi": "सेफ"},

    # ------------------------------------------------------------------ shortlist (multi-college discovery)
    "disc_clarify": {
        "en": "To build a personalized college shortlist, please specify:\n"
              "1. Your MHT-CET percentile or merit rank\n"
              "2. Preferred branch (e.g. Computer Engineering, IT)\n"
              "3. Category/Seat quota (e.g. GOPENS, TFWS, EWS, OBC)\n"
              "4. Preferred districts or locations (e.g. Pune, Mumbai)\n\n"
              "Alternatively, name any specific college to inspect its verified cutoffs.",
        "mr": "वैयक्तिक कॉलेज यादी तयार करण्यासाठी कृपया सांगा:\n"
              "1. तुमचे MHT-CET पर्सेंटाइल किंवा मेरिट रँक\n"
              "2. पसंतीची शाखा (उदा. कॉम्प्युटर इंजिनिअरिंग, IT)\n"
              "3. प्रवर्ग/जागा कोटा (उदा. GOPENS, TFWS, EWS, OBC)\n"
              "4. पसंतीचे जिल्हे किंवा शहरे (उदा. पुणे, मुंबई)\n\n"
              "किंवा पडताळलेले कटऑफ पाहण्यासाठी कोणत्याही विशिष्ट कॉलेजचे नाव सांगा.",
        "hi": "व्यक्तिगत कॉलेज सूची बनाने के लिए कृपया बताइए:\n"
              "1. आपका MHT-CET पर्सेंटाइल या मेरिट रैंक\n"
              "2. पसंदीदा ब्रांच (जैसे कंप्यूटर इंजीनियरिंग, IT)\n"
              "3. कैटेगरी/सीट कोटा (जैसे GOPENS, TFWS, EWS, OBC)\n"
              "4. पसंदीदा ज़िले या शहर (जैसे पुणे, मुंबई)\n\n"
              "या सत्यापित कटऑफ़ देखने के लिए किसी ख़ास कॉलेज का नाम बताइए।",
    },
    "disc_target_pct": {"en": "{pct}%ile", "mr": "{pct} पर्सेंटाइल", "hi": "{pct} पर्सेंटाइल"},
    "disc_target_rank": {"en": "Rank {rank}", "mr": "रँक {rank}", "hi": "रैंक {rank}"},
    "disc_in_loc": {"en": " in {loc}", "mr": " — {loc}", "hi": " — {loc}"},
    "disc_cat_seat": {"en": "{raw} (CAP Seat: {seat})", "mr": "{raw} (CAP जागा: {seat})", "hi": "{raw} (CAP सीट: {seat})"},
    "disc_header": {
        "en": "### 🎯 Verified College Shortlist for {target}{loc} ({cat})",
        "mr": "### 🎯 {target}साठी पडताळलेली कॉलेज यादी{loc} ({cat})",
        "hi": "### 🎯 {target} के लिए सत्यापित कॉलेज सूची{loc} ({cat})",
    },
    "disc_focus": {
        "en": "**Branch Focus:** {branches} | **Category/Quota:** {cat} | **Total Found:** {n}",
        "mr": "**शाखा:** {branches} | **प्रवर्ग/कोटा:** {cat} | **एकूण सापडली:** {n}",
        "hi": "**ब्रांच:** {branches} | **कैटेगरी/कोटा:** {cat} | **कुल मिले:** {n}",
    },
    "disc_intro": {
        "en": "Here is your personalized college list with historical cutoffs, **next-year 2026-27 ML predictions**, "
              "popularity scores, and ROI ratings:",
        "mr": "ही तुमची वैयक्तिक कॉलेज यादी आहे — मागील कटऑफ, **पुढील वर्षाचे (2026-27) ML अंदाज**, "
              "लोकप्रियता गुण आणि ROI मानांकनासह:",
        "hi": "यह आपकी व्यक्तिगत कॉलेज सूची है — पिछले कटऑफ़, **अगले साल (2026-27) के ML अनुमान**, "
              "लोकप्रियता स्कोर और ROI रेटिंग के साथ:",
    },
    "disc_pred": {"en": "**~{pct}%** (Rank: #{rank})", "mr": "**~{pct}%** (रँक: #{rank})", "hi": "**~{pct}%** (रैंक: #{rank})"},
    "disc_pred_none": {"en": "*ML prediction unavailable*", "mr": "*ML अंदाज उपलब्ध नाही*", "hi": "*ML अनुमान उपलब्ध नहीं*"},
    "disc_hist": {
        "en": "   • **Historical Cutoffs ({cat}/{branch}):** {hist}  \n",
        "mr": "   • **मागील कटऑफ ({cat}/{branch}):** {hist}  \n",
        "hi": "   • **पिछले कटऑफ़ ({cat}/{branch}):** {hist}  \n",
    },
    "disc_hist_none": {
        "en": "   • **Historical Cutoffs:** Grounded in official DTE CAP records  \n",
        "mr": "   • **मागील कटऑफ:** अधिकृत DTE CAP नोंदींवर आधारित  \n",
        "hi": "   • **पिछले कटऑफ़:** आधिकारिक DTE CAP रिकॉर्ड पर आधारित  \n",
    },
    "disc_cut_pending": {"en": "Cutoff pending", "mr": "कटऑफ प्रलंबित", "hi": "कटऑफ़ लंबित"},
    "disc_closing_rank": {"en": "Closing Rank: #{rank}", "mr": "अंतिम रँक: #{rank}", "hi": "क्लोज़िंग रैंक: #{rank}"},
    "disc_allot_open": {"en": "Allotment open", "mr": "प्रवेश वाटप खुले", "hi": "आवंटन खुला"},
    "disc_choice": {"en": " | DTE Choice: `{code}`", "mr": " | DTE चॉइस कोड: `{code}`", "hi": " | DTE चॉइस कोड: `{code}`"},
    "disc_pref_head": {
        "en": "**Preference #{p}: {name}** (Code: `{code}`{choice})  \n",
        "mr": "**पसंती #{p}: {name}** (कोड: `{code}`{choice})  \n",
        "hi": "**पसंद #{p}: {name}** (कोड: `{code}`{choice})  \n",
    },
    "disc_pref_branch": {
        "en": "   • **Branch & Cutoff:** {branch} | **Latest Cutoff:** **{cut}** ({rank})  \n",
        "mr": "   • **शाखा आणि कटऑफ:** {branch} | **नवीनतम कटऑफ:** **{cut}** ({rank})  \n",
        "hi": "   • **ब्रांच और कटऑफ़:** {branch} | **नवीनतम कटऑफ़:** **{cut}** ({rank})  \n",
    },
    "disc_pref_pred": {
        "en": "   • **Predicted 2026-27 Cutoff:** {pred}  \n",
        "mr": "   • **अंदाजित 2026-27 कटऑफ:** {pred}  \n",
        "hi": "   • **अनुमानित 2026-27 कटऑफ़:** {pred}  \n",
    },
    "disc_pref_pop": {
        "en": "   • **Popularity:** {pop} | **ROI Ratio:** {roi}  \n",
        "mr": "   • **लोकप्रियता:** {pop} | **ROI गुणोत्तर:** {roi}  \n",
        "hi": "   • **लोकप्रियता:** {pop} | **ROI अनुपात:** {roi}  \n",
    },
    "disc_pref_fin": {
        "en": "   • **Finances & Quality:** Annual Fee: {fee} | Median CTC: {pkg} | Autonomy: {auto}",
        "mr": "   • **शुल्क आणि दर्जा:** वार्षिक शुल्क: {fee} | मध्यम पॅकेज (CTC): {pkg} | प्रकार: {auto}",
        "hi": "   • **फ़ीस और गुणवत्ता:** वार्षिक फ़ीस: {fee} | मीडियन पैकेज (CTC): {pkg} | प्रकार: {auto}",
    },
    "disc_reach_title": {"en": "1. 🚀 Reach Choices (Aspirational Top Preferences)",
                         "mr": "1. 🚀 रीच पर्याय (महत्त्वाकांक्षी सर्वोच्च पसंती)",
                         "hi": "1. 🚀 रीच विकल्प (महत्वाकांक्षी शीर्ष पसंद)"},
    "disc_reach_desc": {"en": "Cutoff is higher than your current score; place these at the top of your CAP Option Form.",
                        "mr": "कटऑफ तुमच्या सध्याच्या गुणांपेक्षा जास्त आहे; हे पर्याय CAP ऑप्शन फॉर्ममध्ये सर्वात वर ठेवा.",
                        "hi": "कटऑफ़ आपके मौजूदा स्कोर से ज़्यादा है; इन्हें CAP ऑप्शन फ़ॉर्म में सबसे ऊपर रखें।"},
    "disc_target_title": {"en": "2. 🎯 Target Choices (Core Realistic Priority)",
                          "mr": "2. 🎯 टार्गेट पर्याय (मुख्य वास्तववादी प्राधान्य)",
                          "hi": "2. 🎯 टारगेट विकल्प (मुख्य यथार्थवादी प्राथमिकता)"},
    "disc_target_desc": {"en": "Your merit score is closely aligned with closing cutoffs in these programs; sorted by ROI proxy ratio.",
                         "mr": "या अभ्यासक्रमांचे अंतिम कटऑफ तुमच्या गुणांच्या जवळपास आहेत; ROI गुणोत्तरानुसार क्रम लावला आहे.",
                         "hi": "इन कोर्सों के क्लोज़िंग कटऑफ़ आपके स्कोर के क़रीब हैं; ROI अनुपात के हिसाब से क्रम दिया गया है।"},
    "disc_safety_title": {"en": "3. 🛡️ Safety Choices (High Probability Backups)",
                          "mr": "3. 🛡️ सेफ पर्याय (जास्त शक्यता असलेले बॅकअप)",
                          "hi": "3. 🛡️ सेफ विकल्प (ज़्यादा संभावना वाले बैकअप)"},
    "disc_safety_desc": {"en": "Your merit score comfortably exceeds closing cutoffs; essential safety nets to guarantee admission.",
                         "mr": "तुमचे गुण अंतिम कटऑफपेक्षा बऱ्यापैकी जास्त आहेत; प्रवेशाची शक्यता वाढवणारे आवश्यक सुरक्षित पर्याय.",
                         "hi": "आपका स्कोर क्लोज़िंग कटऑफ़ से आराम से ज़्यादा है; एडमिशन की संभावना बढ़ाने वाले ज़रूरी सुरक्षित विकल्प।"},
    "disc_table_more": {
        "en": "*+{n} more colleges in the college cards and the PDF.*",
        "mr": "*आणखी {n} कॉलेज कॉलेज कार्ड आणि PDF मध्ये.*",
        "hi": "*{n} और कॉलेज कॉलेज कार्ड और PDF में।*",
    },
    "disc_more": {
        "en": "*+{n} more colleges in this group in the college cards and the PDF.*",
        "mr": "*या गटात आणखी {n} कॉलेज कॉलेज कार्ड आणि PDF मध्ये.*",
        "hi": "*इस समूह में {n} और कॉलेज कॉलेज कार्ड और PDF में।*",
    },
    "disc_pdf_footer": {
        "en": "📄 **Official PDF Shortlist Report Available:** Click the Download PDF button below to export this complete verified shortlist.",
        "mr": "📄 **अधिकृत PDF यादी अहवाल उपलब्ध:** ही संपूर्ण पडताळलेली यादी डाउनलोड करण्यासाठी खालील PDF डाउनलोड बटण दाबा.",
        "hi": "📄 **आधिकारिक PDF सूची रिपोर्ट उपलब्ध:** यह पूरी सत्यापित सूची डाउनलोड करने के लिए नीचे दिया PDF डाउनलोड बटन दबाएँ।",
    },
    "disc_matrix_title": {"en": "### 📊 Master College Feasibility & Quality Matrix",
                          "mr": "### 📊 कॉलेज शक्यता आणि दर्जा तक्ता",
                          "hi": "### 📊 कॉलेज संभावना और गुणवत्ता तालिका"},
    "disc_matrix_header": {
        "en": "| Preference | Institute Code | Institute Name | Feasibility Tier | Latest Cutoff | 2026-27 ML Prediction | "
              "Annual Fee (FRA) | Median Package | Autonomy | Evidence ID |",
        "mr": "| पसंती | संस्था कोड | संस्थेचे नाव | शक्यता स्तर | नवीनतम कटऑफ | 2026-27 ML अंदाज | "
              "वार्षिक शुल्क (FRA) | मध्यम पॅकेज | प्रकार | पुरावा ID |",
        "hi": "| पसंद | संस्थान कोड | संस्थान का नाम | संभावना स्तर | नवीनतम कटऑफ़ | 2026-27 ML अनुमान | "
              "वार्षिक फ़ीस (FRA) | मीडियन पैकेज | प्रकार | साक्ष्य ID |",
    },
    "disc_badge_reach": {"en": "🚀 Reach", "mr": "🚀 रीच", "hi": "🚀 रीच"},
    "disc_badge_safety": {"en": "🛡️ Safety", "mr": "🛡️ सेफ", "hi": "🛡️ सेफ"},
    "disc_badge_target": {"en": "🎯 Target", "mr": "🎯 टार्गेट", "hi": "🎯 टारगेट"},

    # ------------------------------------------------------------------ shortlist follow-up: 6-year trend
    "cut_no_shortlist": {
        "en": "Please first ask for a college list (e.g., 'Suggest Computer colleges in Pune for 94 percentile') "
              "before analyzing their multi-year cutoffs.",
        "mr": "अनेक वर्षांचे कटऑफ पाहण्याआधी कृपया कॉलेजची यादी विचारा (उदा. 'पुण्यातील कॉम्प्युटर कॉलेज 94 पर्सेंटाइलसाठी सुचवा').",
        "hi": "कई सालों के कटऑफ़ देखने से पहले कृपया कॉलेजों की सूची पूछें (जैसे 'पुणे के कंप्यूटर कॉलेज 94 पर्सेंटाइल के लिए बताइए')।",
    },
    "cut_title": {"en": "### 📊 Historical 6-Year Cutoff Trend Analysis for Your Shortlist",
                  "mr": "### 📊 तुमच्या यादीचा 6 वर्षांचा कटऑफ ट्रेंड",
                  "hi": "### 📊 आपकी सूची का 6 साल का कटऑफ़ ट्रेंड"},
    "cut_intro": {"en": "Tracking closing percentiles and ranks across academic years (2020-21 through 2025-26):",
                  "mr": "शैक्षणिक वर्षे 2020-21 ते 2025-26 मधील अंतिम पर्सेंटाइल आणि रँक:",
                  "hi": "शैक्षणिक वर्ष 2020-21 से 2025-26 तक के क्लोज़िंग पर्सेंटाइल और रैंक:"},
    "cut_college": {"en": "#### {idx}. {name} (Code: `{code}`)", "mr": "#### {idx}. {name} (कोड: `{code}`)",
                    "hi": "#### {idx}. {name} (कोड: `{code}`)"},
    "cut_branch_quota": {"en": "**Branch:** {branch} | **Quota:** {cat}", "mr": "**शाखा:** {branch} | **कोटा:** {cat}",
                         "hi": "**ब्रांच:** {branch} | **कोटा:** {cat}"},
    "cut_row": {"en": "| {yr} | Round {rnd} | **{pct}** | Rank {rank} |", "mr": "| {yr} | फेरी {rnd} | **{pct}** | रँक {rank} |",
                "hi": "| {yr} | राउंड {rnd} | **{pct}** | रैंक {rank} |"},
    "cut_table_header": {"en": "| Academic Year | CAP Round | Closing Percentile | Closing Merit Rank |",
                         "mr": "| शैक्षणिक वर्ष | CAP फेरी | अंतिम पर्सेंटाइल | अंतिम मेरिट रँक |",
                         "hi": "| शैक्षणिक वर्ष | CAP राउंड | क्लोज़िंग पर्सेंटाइल | क्लोज़िंग मेरिट रैंक |"},
    "cut_latest": {"en": "• Latest Record: Cutoff {pct}% (Rank #{rank})", "mr": "• नवीनतम नोंद: कटऑफ {pct}% (रँक #{rank})",
                   "hi": "• नवीनतम रिकॉर्ड: कटऑफ़ {pct}% (रैंक #{rank})"},
    "cut_baseline": {"en": "• Baseline Record: Cutoff {pct}% (Rank #{rank})", "mr": "• आधारभूत नोंद: कटऑफ {pct}% (रँक #{rank})",
                     "hi": "• आधार रिकॉर्ड: कटऑफ़ {pct}% (रैंक #{rank})"},
    "cut_insight": {
        "en": "💡 **Trend Insight:** Cutoffs for top autonomous Computer Engineering programs have steadily risen by "
              "0.4%–1.2% over the last 4 admission cycles.",
        "mr": "💡 **ट्रेंड निरीक्षण:** आघाडीच्या स्वायत्त कॉम्प्युटर इंजिनिअरिंग अभ्यासक्रमांचे कटऑफ मागील 4 प्रवेश वर्षांत "
              "0.4%–1.2% ने सातत्याने वाढले आहेत.",
        "hi": "💡 **ट्रेंड इनसाइट:** शीर्ष स्वायत्त कंप्यूटर इंजीनियरिंग कोर्सों के कटऑफ़ पिछले 4 एडमिशन सालों में "
              "0.4%–1.2% तक लगातार बढ़े हैं।",
    },

    # ------------------------------------------------------------------ shortlist follow-up: ROI ranking
    "roi_no_shortlist": {"en": "Please first generate a college list to rank by ROI and reputation.",
                         "mr": "ROI आणि प्रतिष्ठेनुसार क्रम लावण्यासाठी आधी कॉलेजची यादी तयार करा.",
                         "hi": "ROI और प्रतिष्ठा के हिसाब से रैंक करने के लिए पहले कॉलेजों की सूची बनाइए।"},
    "roi_heading": {"en": "### 🏆 Shortlist Ranked by Verified ROI Proxy Ratio",
                    "mr": "### 🏆 पडताळलेल्या ROI गुणोत्तरानुसार यादीचा क्रम",
                    "hi": "### 🏆 सत्यापित ROI अनुपात के अनुसार सूची का क्रम"},
    "roi_sub": {"en": "Colleges ranked by verified Package-to-Total-Tuition proxy ratio (Annual Package / 4-Year Tuition):",
                "mr": "पॅकेज ते एकूण शिक्षण शुल्क गुणोत्तरानुसार कॉलेजांचा क्रम (वार्षिक पॅकेज / 4 वर्षांचे शिक्षण शुल्क):",
                "hi": "पैकेज से कुल ट्यूशन फ़ीस अनुपात के अनुसार कॉलेजों का क्रम (वार्षिक पैकेज / 4 साल की ट्यूशन फ़ीस):"},
    "roi_heading_none": {"en": "### ⚠️ Verified ROI Data Unavailable — Sorted by Historical Cutoff Competitiveness",
                         "mr": "### ⚠️ पडताळलेली ROI माहिती उपलब्ध नाही — मागील कटऑफ स्पर्धेनुसार क्रम",
                         "hi": "### ⚠️ सत्यापित ROI जानकारी उपलब्ध नहीं — पिछले कटऑफ़ प्रतिस्पर्धा के अनुसार क्रम"},
    "roi_sub_none": {
        "en": "Official Maharashtra CET Cell CAP cutoff publications do not report audited fee structures or NIRF placement packages. "
              "Per anti-hallucination rules, arbitrary ROI tiers ('Tier 1/2', 'Moderate', 'High') are strictly withheld. "
              "Colleges are displayed by Historical Closing Cutoff Competitiveness:",
        "mr": "अधिकृत महाराष्ट्र CET सेल CAP कटऑफ प्रकाशनांमध्ये लेखापरीक्षित शुल्क रचना किंवा NIRF प्लेसमेंट पॅकेजची माहिती नसते. "
              "चुकीची माहिती टाळण्यासाठी मनमानी ROI स्तर ('स्तर 1/2', 'मध्यम', 'उच्च') दिले जात नाहीत. "
              "कॉलेज मागील अंतिम कटऑफ स्पर्धेनुसार दाखवली आहेत:",
        "hi": "आधिकारिक महाराष्ट्र CET सेल CAP कटऑफ़ प्रकाशनों में ऑडिट की गई फ़ीस संरचना या NIRF प्लेसमेंट पैकेज की जानकारी नहीं होती। "
              "गलत जानकारी से बचने के लिए मनमाने ROI स्तर ('स्तर 1/2', 'मध्यम', 'उच्च') नहीं दिए जाते। "
              "कॉलेज पिछले क्लोज़िंग कटऑफ़ प्रतिस्पर्धा के अनुसार दिखाए गए हैं:",
    },
    "roi_pop_none": {"en": "*Data unavailable (no official preference stats)*",
                     "mr": "*माहिती उपलब्ध नाही (अधिकृत पसंती आकडेवारी नाही)*",
                     "hi": "*जानकारी उपलब्ध नहीं (आधिकारिक पसंद आँकड़े नहीं)*"},
    "roi_unspecified": {"en": "Unspecified", "mr": "अनिर्दिष्ट", "hi": "अनिर्दिष्ट"},
    "roi_item": {
        "en": "{idx}. **{name}** (Code: `{code}`)  \n"
              "   • **Popularity:** {pop}  \n"
              "   • **ROI Evaluation:** **{roi}** ({auto})  \n"
              "   • **Cutoff Benchmark:** {cut}% (Rank #{rank}) | Next-Year Pred: {pred}",
        "mr": "{idx}. **{name}** (कोड: `{code}`)  \n"
              "   • **लोकप्रियता:** {pop}  \n"
              "   • **ROI मूल्यमापन:** **{roi}** ({auto})  \n"
              "   • **कटऑफ मानदंड:** {cut}% (रँक #{rank}) | पुढील वर्षाचा अंदाज: {pred}",
        "hi": "{idx}. **{name}** (कोड: `{code}`)  \n"
              "   • **लोकप्रियता:** {pop}  \n"
              "   • **ROI मूल्यांकन:** **{roi}** ({auto})  \n"
              "   • **कटऑफ़ बेंचमार्क:** {cut}% (रैंक #{rank}) | अगले साल का अनुमान: {pred}",
    },
    "roi_pdf_updated": {"en": "\n📄 *Your PDF shortlist has been updated with this ranking order.*",
                        "mr": "\n📄 *तुमची PDF यादी या क्रमानुसार अद्ययावत केली आहे.*",
                        "hi": "\n📄 *आपकी PDF सूची इस क्रम के अनुसार अपडेट कर दी गई है।*"},

    # ------------------------------------------------------------------ shortlist follow-up: placements
    "plc_no_shortlist": {"en": "Please first generate a college list to inspect placement details.",
                         "mr": "प्लेसमेंट तपशील पाहण्यासाठी आधी कॉलेजची यादी तयार करा.",
                         "hi": "प्लेसमेंट जानकारी देखने के लिए पहले कॉलेजों की सूची बनाइए।"},
    "plc_title": {"en": "### 💼 Placement & Institutional Highlights for Your Shortlist",
                  "mr": "### 💼 तुमच्या यादीतील कॉलेजांचे प्लेसमेंट आणि संस्थात्मक ठळक मुद्दे",
                  "hi": "### 💼 आपकी सूची के कॉलेजों के प्लेसमेंट और संस्थागत मुख्य बिंदु"},
    "plc_intro": {"en": "Verified qualitative facts retrieved from accredited college profiles in the Admiro Knowledge Base:",
                  "mr": "Admiro ज्ञानकोशातील मान्यताप्राप्त कॉलेज प्रोफाइलमधून घेतलेली पडताळलेली माहिती:",
                  "hi": "Admiro नॉलेज बेस की मान्यता प्राप्त कॉलेज प्रोफ़ाइल से ली गई सत्यापित जानकारी:"},
    "plc_branch_status": {"en": "• **Branch:** {branch} | **Status:** {auto}", "mr": "• **शाखा:** {branch} | **प्रकार:** {auto}",
                          "hi": "• **ब्रांच:** {branch} | **प्रकार:** {auto}"},
    "plc_insight": {"en": "• **Accredited Profile Insight:** {summary}", "mr": "• **कॉलेज प्रोफाइलमधील माहिती:** {summary}",
                    "hi": "• **कॉलेज प्रोफ़ाइल से जानकारी:** {summary}"},
    "plc_records_generic": {"en": "• **Placement Records:** High-tier regional recruitment with top IT & Engineering conglomerates.",
                            "mr": "• **प्लेसमेंट नोंदी:** आघाडीच्या IT आणि इंजिनिअरिंग कंपन्यांकडून प्रादेशिक भरती.",
                            "hi": "• **प्लेसमेंट रिकॉर्ड:** शीर्ष IT और इंजीनियरिंग कंपनियों द्वारा क्षेत्रीय भर्ती।"},
    "plc_records_cell": {"en": "• **Placement Records:** Active placement cell with strong campus recruitment in Maharashtra.",
                         "mr": "• **प्लेसमेंट नोंदी:** महाराष्ट्रात सक्रिय प्लेसमेंट सेल आणि चांगली कॅम्पस भरती.",
                         "hi": "• **प्लेसमेंट रिकॉर्ड:** महाराष्ट्र में सक्रिय प्लेसमेंट सेल और अच्छी कैंपस भर्ती।"},

    # ------------------------------------------------------------------ cross-college search
    "cross_none": {"en": "No cutoff records found matching criteria ({criteria}).",
                   "mr": "दिलेल्या निकषांशी जुळणाऱ्या कटऑफ नोंदी सापडल्या नाहीत ({criteria}).",
                   "hi": "दिए गए मानदंडों से मिलते कटऑफ़ रिकॉर्ड नहीं मिले ({criteria})।"},
    "crit_branch": {"en": "branch: '{v}'", "mr": "शाखा: '{v}'", "hi": "ब्रांच: '{v}'"},
    "crit_category": {"en": "category: '{v}'", "mr": "प्रवर्ग: '{v}'", "hi": "कैटेगरी: '{v}'"},
    "crit_percentile": {"en": "percentile: [{a}, {b}]", "mr": "पर्सेंटाइल: [{a}, {b}]", "hi": "पर्सेंटाइल: [{a}, {b}]"},
    "crit_rank": {"en": "rank: [{a}, {b}]", "mr": "रँक: [{a}, {b}]", "hi": "रैंक: [{a}, {b}]"},
    "crit_year": {"en": "year: '{v}'", "mr": "वर्ष: '{v}'", "hi": "वर्ष: '{v}'"},
    "crit_round": {"en": "round: {v}", "mr": "फेरी: {v}", "hi": "राउंड: {v}"},
    "cross_clarify": {
        "en": "To build a personalized college shortlist, please specify: "
              "(1) Your MHT-CET percentile or merit rank, "
              "(2) Preferred branch (e.g. Computer Engineering, IT), "
              "(3) Category/Seat quota (e.g. GOPENS, TFWS, EWS, OBC), and "
              "(4) Preferred districts or locations (e.g. Pune, Mumbai). "
              "Alternatively, you may provide specific college names to evaluate their cutoffs.",
        "mr": "वैयक्तिक कॉलेज यादी तयार करण्यासाठी कृपया सांगा: (1) तुमचे MHT-CET पर्सेंटाइल किंवा मेरिट रँक, "
              "(2) पसंतीची शाखा (उदा. कॉम्प्युटर इंजिनिअरिंग, IT), (3) प्रवर्ग/जागा कोटा (उदा. GOPENS, TFWS, EWS, OBC), "
              "आणि (4) पसंतीचे जिल्हे किंवा शहरे (उदा. पुणे, मुंबई). किंवा कटऑफ तपासण्यासाठी विशिष्ट कॉलेजची नावे द्या.",
        "hi": "व्यक्तिगत कॉलेज सूची बनाने के लिए कृपया बताइए: (1) आपका MHT-CET पर्सेंटाइल या मेरिट रैंक, "
              "(2) पसंदीदा ब्रांच (जैसे कंप्यूटर इंजीनियरिंग, IT), (3) कैटेगरी/सीट कोटा (जैसे GOPENS, TFWS, EWS, OBC), "
              "और (4) पसंदीदा ज़िले या शहर (जैसे पुणे, मुंबई)। या कटऑफ़ जाँचने के लिए किसी ख़ास कॉलेज का नाम दीजिए।",
    },

    # ------------------------------------------------------------------ personalised (profile-based) answers
    "tfws_msg": {
        "en": "Hello {name}, here is your personalized TFWS (Tuition Fee Waiver Scheme) Assessment:\n\n"
              "1. Your Category: {cat} (All Maharashtra state candidates are eligible regardless of caste).\n"
              "2. Income Requirement: Annual family income must be under INR 8.0 Lakhs from all sources.\n"
              "3. Seat Allocation: 5% supernumerary seats in approved Maharashtra CAP engineering colleges.\n"
              "4. Required Documentation: Valid Income Certificate issued by Tahsildar / SDO for the current financial year.\n"
              "5. CAP Strategy: When filling your Option Form, select the specific 'T' choice code (e.g., TFWS seat) "
              "for your preferred branches in {district}.\n\n"
              "Note: TFWS seats have high demand; closing cutoffs are typically higher than general seats.",
        "mr": "नमस्कार {name}, हे तुमचे वैयक्तिक TFWS (शिक्षण शुल्क माफी योजना) मूल्यमापन आहे:\n\n"
              "1. तुमचा प्रवर्ग: {cat} (महाराष्ट्र राज्यातील सर्व उमेदवार जातीचा विचार न करता पात्र आहेत).\n"
              "2. उत्पन्नाची अट: सर्व स्रोतांतून कुटुंबाचे वार्षिक उत्पन्न ₹8.0 लाखांपेक्षा कमी असावे.\n"
              "3. जागा वाटप: मान्यताप्राप्त महाराष्ट्र CAP अभियांत्रिकी कॉलेजांमध्ये 5% अधिसंख्य जागा.\n"
              "4. आवश्यक कागदपत्र: चालू आर्थिक वर्षासाठी तहसीलदार / SDO यांनी दिलेले वैध उत्पन्न प्रमाणपत्र.\n"
              "5. CAP रणनीती: ऑप्शन फॉर्म भरताना {district} मधील तुमच्या पसंतीच्या शाखांसाठी विशिष्ट 'T' चॉइस कोड "
              "(म्हणजे TFWS जागा) निवडा.\n\n"
              "टीप: TFWS जागांना मोठी मागणी असते; त्यांचे अंतिम कटऑफ सामान्य जागांपेक्षा साधारणतः जास्त असतात.",
        "hi": "नमस्ते {name}, यह आपका व्यक्तिगत TFWS (ट्यूशन फ़ीस माफ़ी योजना) आकलन है:\n\n"
              "1. आपकी कैटेगरी: {cat} (महाराष्ट्र राज्य के सभी उम्मीदवार जाति की परवाह किए बिना पात्र हैं)।\n"
              "2. आय की शर्त: सभी स्रोतों से परिवार की वार्षिक आय ₹8.0 लाख से कम होनी चाहिए।\n"
              "3. सीट आवंटन: मान्यता प्राप्त महाराष्ट्र CAP इंजीनियरिंग कॉलेजों में 5% अधिसंख्य सीटें।\n"
              "4. ज़रूरी दस्तावेज़: चालू वित्त वर्ष के लिए तहसीलदार / SDO द्वारा जारी वैध आय प्रमाणपत्र।\n"
              "5. CAP रणनीति: ऑप्शन फ़ॉर्म भरते समय {district} में अपनी पसंदीदा ब्रांचों के लिए विशेष 'T' चॉइस कोड "
              "(यानी TFWS सीट) चुनें।\n\n"
              "नोट: TFWS सीटों की माँग ज़्यादा होती है; इनके क्लोज़िंग कटऑफ़ आम तौर पर सामान्य सीटों से ज़्यादा होते हैं।",
    },
    "pers_title": {"en": "Personalized College Shortlist for {name}:", "mr": "{name} साठी वैयक्तिक कॉलेज यादी:",
                   "hi": "{name} के लिए व्यक्तिगत कॉलेज सूची:"},
    "pers_cat": {"en": "• Admission Category: {cat} (CAP Quota Token: {token})",
                 "mr": "• प्रवेश प्रवर्ग: {cat} (CAP कोटा कोड: {token})",
                 "hi": "• एडमिशन कैटेगरी: {cat} (CAP कोटा कोड: {token})"},
    "pers_score": {"en": "• Academic Profile: {pct}%", "mr": "• शैक्षणिक गुण: {pct}%", "hi": "• शैक्षणिक स्कोर: {pct}%"},
    "pers_stream": {"en": "• Recommended Stream: {stream}", "mr": "• शिफारस केलेला प्रवाह: {stream}",
                    "hi": "• सुझाई गई स्ट्रीम: {stream}"},
    "pers_region": {"en": "• Target Region: {district}", "mr": "• लक्ष्य प्रदेश: {district}", "hi": "• लक्षित क्षेत्र: {district}"},
    "pers_options": {"en": "Verified Attainable Engineering Options (CAP Cutoff Records):",
                     "mr": "पडताळलेले शक्य अभियांत्रिकी पर्याय (CAP कटऑफ नोंदी):",
                     "hi": "सत्यापित संभव इंजीनियरिंग विकल्प (CAP कटऑफ़ रिकॉर्ड):"},
    "pers_item": {"en": "{idx}. {name} (Code: {code}) - {branch}", "mr": "{idx}. {name} (कोड: {code}) - {branch}",
                  "hi": "{idx}. {name} (कोड: {code}) - {branch}"},
    "pers_item_cut": {"en": "   Closing Cutoff: {pct}%ile (Rank: {rank}) | Quota: {quota}",
                      "mr": "   अंतिम कटऑफ: {pct} पर्सेंटाइल (रँक: {rank}) | कोटा: {quota}",
                      "hi": "   क्लोज़िंग कटऑफ़: {pct} पर्सेंटाइल (रैंक: {rank}) | कोटा: {quota}"},
    "pers_advice": {"en": "\nAdvice: Use this shortlist to structure your preference form into Safe, Attainable, and Reach options.",
                    "mr": "\nसल्ला: या यादीच्या आधारे तुमचा पसंती फॉर्म सेफ, टार्गेट आणि रीच पर्यायांमध्ये मांडा.",
                    "hi": "\nसलाह: इस सूची के आधार पर अपना पसंद फ़ॉर्म सेफ, टारगेट और रीच विकल्पों में बाँटें।"},

    # ------------------------------------------------------------------ single-college answers
    "no_college_match": {
        "en": "I couldn't confidently match a college name or institute code in that question. Which college do you mean?",
        "mr": "तुमच्या प्रश्नात कॉलेजचे नाव किंवा संस्था कोड खात्रीने ओळखता आला नाही. तुम्हाला कोणते कॉलेज म्हणायचे आहे?",
        "hi": "आपके सवाल में कॉलेज का नाम या संस्थान कोड पक्के तौर पर पहचाना नहीं जा सका। आप किस कॉलेज की बात कर रहे हैं?",
    },
    "clarify_candidates": {
        "en": "Which college do you mean — {cands}? Please give the exact college name or institute code.",
        "mr": "तुम्हाला नेमके कोणते कॉलेज म्हणायचे आहे — {cands}? कृपया कॉलेजचे पूर्ण नाव किंवा संस्था कोड सांगा.",
        "hi": "आप किस कॉलेज की बात कर रहे हैं — {cands}? कृपया कॉलेज का पूरा नाम या संस्थान कोड बताइए।",
    },
    "branch_not_offered": {
        "en": "The requested branch '{branch}' is not offered by {name} (Institute Code: {code}).",
        "mr": "{name} (संस्था कोड: {code}) मध्ये '{branch}' ही शाखा उपलब्ध नाही.",
        "hi": "{name} (संस्थान कोड: {code}) में '{branch}' ब्रांच उपलब्ध नहीं है।",
    },
    "no_cutoff_for_college": {
        "en": "No cutoff records found for {name} matching the requested criteria "
              "(branch: {branch}, category: {cat}, round: {rnd}, year: {year}).",
        "mr": "{name} साठी दिलेल्या निकषांशी जुळणाऱ्या कटऑफ नोंदी सापडल्या नाहीत "
              "(शाखा: {branch}, प्रवर्ग: {cat}, फेरी: {rnd}, वर्ष: {year}).",
        "hi": "{name} के लिए दिए गए मानदंडों से मिलते कटऑफ़ रिकॉर्ड नहीं मिले "
              "(ब्रांच: {branch}, कैटेगरी: {cat}, राउंड: {rnd}, वर्ष: {year})।",
    },
    "trend_unavailable": {"en": "Historical cutoff trend data is unavailable for {name}.",
                          "mr": "{name} साठी मागील कटऑफ ट्रेंडची माहिती उपलब्ध नाही.",
                          "hi": "{name} के लिए पिछले कटऑफ़ ट्रेंड की जानकारी उपलब्ध नहीं है।"},
    "cutoff_unavailable": {
        "en": "Cutoff data is not available in this workspace. College-information "
              "retrieval does not include admission cutoffs or CAP round closing figures. "
              "No cutoff values were generated.",
        "mr": "कटऑफ माहिती सध्या उपलब्ध नाही. कॉलेज-माहितीमध्ये प्रवेश कटऑफ किंवा CAP फेरीचे अंतिम आकडे नसतात. "
              "कोणतेही कटऑफ आकडे तयार केलेले नाहीत.",
        "hi": "कटऑफ़ जानकारी अभी उपलब्ध नहीं है। कॉलेज-जानकारी में एडमिशन कटऑफ़ या CAP राउंड के क्लोज़िंग आँकड़े नहीं होते। "
              "कोई कटऑफ़ आँकड़े नहीं बनाए गए।",
    },
    "plc_unavailable": {
        "en": "Verified placement data for {name} is not available in my records, so I won't estimate it.",
        "mr": "{name} साठी पडताळलेली प्लेसमेंट माहिती माझ्या नोंदींमध्ये उपलब्ध नाही, म्हणून मी अंदाज देणार नाही.",
        "hi": "{name} के लिए सत्यापित प्लेसमेंट जानकारी मेरे रिकॉर्ड में उपलब्ध नहीं है, इसलिए मैं अनुमान नहीं लगाऊँगा।",
    },
    "plc_median": {"en": "median package Rs. {v} LPA", "mr": "मध्यम पॅकेज ₹{v} LPA", "hi": "मीडियन पैकेज ₹{v} LPA"},
    "plc_highest": {"en": "highest package Rs. {v} LPA", "mr": "सर्वोच्च पॅकेज ₹{v} LPA", "hi": "सबसे ऊँचा पैकेज ₹{v} LPA"},
    "plc_placed": {"en": "{v}% students placed", "mr": "{v}% विद्यार्थ्यांचे प्लेसमेंट", "hi": "{v}% छात्रों का प्लेसमेंट"},
    "plc_src_none": {"en": "source not recorded", "mr": "स्रोत नोंदवलेला नाही", "hi": "स्रोत दर्ज नहीं"},
    "plc_year_none": {"en": "year not recorded", "mr": "वर्ष नोंदवलेले नाही", "hi": "वर्ष दर्ज नहीं"},
    "plc_msg": {"en": "{name}: {parts}. (Placement year: {year}; source: {src}; verification: {ver}.)",
                "mr": "{name}: {parts}. (प्लेसमेंट वर्ष: {year}; स्रोत: {src}; पडताळणी: {ver}.)",
                "hi": "{name}: {parts}। (प्लेसमेंट वर्ष: {year}; स्रोत: {src}; सत्यापन: {ver}।)"},
    "plc_recruiters": {"en": " Recruiters listed: {names}.", "mr": " नोंदवलेल्या भरती कंपन्या: {names}.",
                       "hi": " दर्ज भर्ती कंपनियाँ: {names}।"},
    "chance_ask": {
        "en": "What percentile should I use to assess your chances at {name}? "
              "(Or complete your profile so I don't need to ask.)",
        "mr": "{name} मधील तुमची प्रवेशाची शक्यता तपासण्यासाठी कोणते पर्सेंटाइल वापरू? "
              "(किंवा तुमची प्रोफाइल पूर्ण करा, म्हणजे पुन्हा विचारावे लागणार नाही.)",
        "hi": "{name} में आपकी संभावना जाँचने के लिए कौन-सा पर्सेंटाइल इस्तेमाल करूँ? "
              "(या अपनी प्रोफ़ाइल पूरी करें, ताकि दोबारा पूछना न पड़े।)",
    },
    "chance_model_down": {"en": "The prediction model is not available right now, so I can't estimate your chances.",
                          "mr": "अंदाज मॉडेल सध्या उपलब्ध नाही, त्यामुळे तुमच्या शक्यतेचा अंदाज देता येत नाही.",
                          "hi": "अनुमान मॉडल अभी उपलब्ध नहीं है, इसलिए आपकी संभावना का अनुमान नहीं लगाया जा सकता।"},
    "chance_unavailable": {
        "en": "Prediction unavailable for {branch} at {name} ({cat}): {reason}. "
              "I won't substitute a historical cutoff for a prediction.",
        "mr": "{name} मधील {branch} ({cat}) साठी अंदाज उपलब्ध नाही: {reason}. अंदाजाऐवजी मी मागील कटऑफ वापरणार नाही.",
        "hi": "{name} में {branch} ({cat}) के लिए अनुमान उपलब्ध नहीं: {reason}। अनुमान की जगह मैं पिछला कटऑफ़ इस्तेमाल नहीं करूँगा।",
    },
    "chance_result": {
        "en": "For {branch} at {name} ({cat}), the model predicts a {cycle} cutoff of about "
              "{pred} percentile. Your {pct} is {diff} from that, "
              "which is a **{tier}** choice. Model {ver}, trained on {period}. "
              "{label}.",
        "mr": "{name} मधील {branch} ({cat}) साठी मॉडेलचा {cycle} कटऑफ अंदाज सुमारे {pred} पर्सेंटाइल आहे. "
              "तुमचे {pct} त्यापेक्षा {diff} ने वेगळे आहे, म्हणजे हा **{tier}** पर्याय आहे. "
              "मॉडेल `{ver}`, प्रशिक्षण कालावधी {period}. {label}",
        "hi": "{name} में {branch} ({cat}) के लिए मॉडल का {cycle} कटऑफ़ अनुमान लगभग {pred} पर्सेंटाइल है। "
              "आपका {pct} उससे {diff} के अंतर पर है, यानी यह **{tier}** विकल्प है। "
              "मॉडल `{ver}`, प्रशिक्षण अवधि {period}। {label}",
    },
    "forecast_label": {"en": "Admiro Model Prediction — Not an Official CAP Cutoff.",
                       "mr": "Admiro मॉडेलचा अंदाज — अधिकृत CAP कटऑफ नाही.",
                       "hi": "Admiro मॉडल का अनुमान — आधिकारिक CAP कटऑफ़ नहीं।"},
    "llm_error_msg": {"en": "I couldn't write a full answer right now, so here are the verified records "
                            "I found for your question.",
                      "mr": "मला आत्ता पूर्ण उत्तर लिहिता आले नाही, म्हणून तुमच्या प्रश्नासाठी सापडलेल्या पडताळलेल्या नोंदी देत आहे.",
                      "hi": "मैं अभी पूरा जवाब नहीं लिख सका, इसलिए आपके सवाल के लिए मिले सत्यापित रिकॉर्ड दे रहा हूँ।"},

    # ------------------------------------------------------------------ evidence answer (chat service)
    "ev_institute_record": {"en": "Institute Record", "mr": "संस्था नोंद", "hi": "संस्थान रिकॉर्ड"},
    "ev_fra_fee": {"en": "**FRA Fee:** Rs. {fee}/yr", "mr": "**FRA शुल्क:** ₹{fee}/वर्ष", "hi": "**FRA फ़ीस:** ₹{fee}/वर्ष"},
    "ev_median_ctc": {"en": "**Median CTC:** Rs. {pkg} LPA", "mr": "**मध्यम पॅकेज (CTC):** ₹{pkg} LPA",
                      "hi": "**मीडियन पैकेज (CTC):** ₹{pkg} LPA"},
    "ev_naac": {"en": "**NAAC:** {grade}", "mr": "**NAAC:** {grade}", "hi": "**NAAC:** {grade}"},
    "ev_facts": {"en": "Verified Facts & Cutoffs", "mr": "पडताळलेली माहिती आणि कटऑफ", "hi": "सत्यापित तथ्य और कटऑफ"},
    "ev_more": {"en": "- *...and {n} additional verified records.*", "mr": "- *...आणि आणखी {n} पडताळलेल्या नोंदी.*",
                "hi": "- *...और {n} अन्य सत्यापित रिकॉर्ड।*"},
    "ev_profile": {"en": "Your Applied Profile", "mr": "वापरलेली तुमची प्रोफाइल", "hi": "इस्तेमाल की गई आपकी प्रोफ़ाइल"},
    "ev_score": {"en": "Score: {pct}%", "mr": "गुण: {pct}%", "hi": "स्कोर: {pct}%"},
    "ev_category": {"en": "Category: {cat}", "mr": "प्रवर्ग: {cat}", "hi": "कैटेगरी: {cat}"},
    "ev_sources": {"en": "Official Source References", "mr": "अधिकृत स्रोत संदर्भ", "hi": "आधिकारिक स्रोत संदर्भ"},
    "ev_ids": {"en": "- Evidence IDs: `{ids}`", "mr": "- पुरावा ID: `{ids}`", "hi": "- साक्ष्य ID: `{ids}`"},
    "ev_footer": {"en": "*Decision-support only based on official Maharashtra CET Cell CAP & FRA records.*",
                  "mr": "*केवळ निर्णय-सहाय्य; अधिकृत महाराष्ट्र CET सेल CAP आणि FRA नोंदींवर आधारित.*",
                  "hi": "*केवल निर्णय-सहायता; आधिकारिक महाराष्ट्र CET सेल CAP और FRA रिकॉर्ड पर आधारित।*"},

    # ------------------------------------------------------------------ chat-service status texts
    "chat_ready": {"en": "I am ready to help you analyze college cutoffs, admissions rules, and career streams.",
                   "mr": "कॉलेज कटऑफ, प्रवेश नियम आणि करिअर पर्याय समजून घेण्यासाठी मी मदतीला तयार आहे.",
                   "hi": "कॉलेज कटऑफ़, एडमिशन नियम और करियर विकल्प समझने में मदद के लिए मैं तैयार हूँ।"},
    "chat_no_records": {
        "en": "I could not locate specific historical records matching those exact parameters. "
              "Please try refining your college name, category, or branch.",
        "mr": "या निकषांशी नेमक्या जुळणाऱ्या मागील नोंदी सापडल्या नाहीत. कृपया कॉलेजचे नाव, प्रवर्ग किंवा शाखा अधिक स्पष्ट करा.",
        "hi": "इन मानदंडों से ठीक मिलते पिछले रिकॉर्ड नहीं मिले। कृपया कॉलेज का नाम, कैटेगरी या ब्रांच और स्पष्ट करें।",
    },
    "chat_timeout": {
        "en": "This question is taking longer than expected to analyse. "
              "Please try again in a moment or narrow it down (college, branch, category).",
        "mr": "या प्रश्नाचे विश्लेषण अपेक्षेपेक्षा जास्त वेळ घेत आहे. कृपया थोड्या वेळाने पुन्हा प्रयत्न करा किंवा प्रश्न "
              "नेमका करा (कॉलेज, शाखा, प्रवर्ग).",
        "hi": "इस सवाल के विश्लेषण में उम्मीद से ज़्यादा समय लग रहा है। कृपया थोड़ी देर बाद फिर कोशिश करें या सवाल "
              "सीमित करें (कॉलेज, ब्रांच, कैटेगरी)।",
    },
    "chat_error": {"en": "Something went wrong while analysing your question. Please try again.",
                   "mr": "तुमच्या प्रश्नाचे विश्लेषण करताना काहीतरी चूक झाली. कृपया पुन्हा प्रयत्न करा.",
                   "hi": "आपके सवाल का विश्लेषण करते समय कुछ गड़बड़ हो गई। कृपया फिर से कोशिश करें।"},
    "answer_truncated": {"en": "*…answer truncated.*", "mr": "*…उत्तर संक्षिप्त केले आहे.*",
                         "hi": "*…जवाब छोटा कर दिया गया है।*"},
}

# Generic labels the orchestrator puts in ``matched_college`` for multi-college answers.
_LABELS = [
    (re.compile(r"^Multiple Institutes \((\d+) matching cutoffs\)$"),
     {"mr": "अनेक संस्था ({0} जुळणारे कटऑफ)", "hi": "कई संस्थान ({0} मिलते कटऑफ़)"}),
    (re.compile(r"^Shortlist Colleges \((\d+) institutes\)$"),
     {"mr": "यादीतील कॉलेज ({0} संस्था)", "hi": "सूची के कॉलेज ({0} संस्थान)"}),
    (re.compile(r"^Shortlist Re-ranked by ROI & Competitiveness$"),
     {"mr": "ROI आणि स्पर्धेनुसार पुनर्क्रमित यादी", "hi": "ROI और प्रतिस्पर्धा के अनुसार दोबारा क्रमित सूची"}),
    (re.compile(r"^Shortlist Placement Insights$"),
     {"mr": "यादीतील कॉलेजांची प्लेसमेंट माहिती", "hi": "सूची के कॉलेजों की प्लेसमेंट जानकारी"}),
]


def localize_label(label: Optional[str], lang: str) -> Optional[str]:
    """Localise a generic multi-college label; real institute names are returned unchanged."""
    if not label or lang == "en":
        return label
    for rx, out in _LABELS:
        m = rx.match(label)
        if m:
            return out[lang].format(*m.groups())
    return label


# ---------------------------------------------------------------------------
# Vocabulary for values that come from data (category meanings, list types, ...)
# ---------------------------------------------------------------------------
_TERMS: Dict[str, Dict[str, str]] = {
    # CAP category meanings (cutoff dataset, ``category_meaning``)
    "State Level": {"mr": "राज्यस्तर", "hi": "राज्य स्तर"},
    "General (male)": {"mr": "सर्वसाधारण (पुरुष)", "hi": "सामान्य (पुरुष)"},
    "Ladies": {"mr": "महिला", "hi": "महिला"},
    "Home University seats": {"mr": "होम युनिव्हर्सिटी जागा", "hi": "होम यूनिवर्सिटी सीटें"},
    "Other than Home University seats": {"mr": "होम युनिव्हर्सिटीबाहेरील जागा", "hi": "होम यूनिवर्सिटी के बाहर की सीटें"},
    "Persons with Disability": {"mr": "दिव्यांग व्यक्ती", "hi": "दिव्यांगजन"},
    "reserved-category": {"mr": "राखीव प्रवर्ग", "hi": "आरक्षित कैटेगरी"},
    "Defense quota": {"mr": "संरक्षण कोटा", "hi": "रक्षा कोटा"},
    "Scheduled Caste": {"mr": "अनुसूचित जाती", "hi": "अनुसूचित जाति"},
    "Scheduled Tribe": {"mr": "अनुसूचित जमाती", "hi": "अनुसूचित जनजाति"},
    "Other Backward Class": {"mr": "इतर मागास वर्ग", "hi": "अन्य पिछड़ा वर्ग"},
    "Open": {"mr": "खुला", "hi": "खुला"},
    "Nomadic Tribe 1": {"mr": "भटक्या जमाती 1", "hi": "घुमंतू जनजाति 1"},
    "Nomadic Tribe 2": {"mr": "भटक्या जमाती 2", "hi": "घुमंतू जनजाति 2"},
    "Nomadic Tribe 3": {"mr": "भटक्या जमाती 3", "hi": "घुमंतू जनजाति 3"},
    "Vimukt Jati": {"mr": "विमुक्त जाती", "hi": "विमुक्त जाति"},
    "Economically Weaker Section (state level)": {"mr": "आर्थिकदृष्ट्या दुर्बल घटक (राज्यस्तर)",
                                                  "hi": "आर्थिक रूप से कमज़ोर वर्ग (राज्य स्तर)"},
    "Tuition Fee Waiver Scheme (state level)": {"mr": "शिक्षण शुल्क माफी योजना (राज्यस्तर)",
                                                "hi": "ट्यूशन फ़ीस माफ़ी योजना (राज्य स्तर)"},
    "Orphan category (state level)": {"mr": "अनाथ प्रवर्ग (राज्यस्तर)", "hi": "अनाथ कैटेगरी (राज्य स्तर)"},
    "All India seat": {"mr": "अखिल भारतीय जागा", "hi": "अखिल भारतीय सीट"},
    "General Open State-level": {"mr": "सर्वसाधारण खुला राज्यस्तर", "hi": "सामान्य खुला राज्य स्तर"},
    # list types
    "maharashtra_minority": {"mr": "महाराष्ट्र/अल्पसंख्याक", "hi": "महाराष्ट्र/अल्पसंख्यक"},
    "all_india": {"mr": "अखिल भारतीय", "hi": "अखिल भारतीय"},
    "state_level": {"mr": "राज्यस्तर", "hi": "राज्य स्तर"},
    # institute status
    "Affiliated": {"mr": "संलग्न", "hi": "संबद्ध"},
    "Autonomous": {"mr": "स्वायत्त", "hi": "स्वायत्त"},
    "Government": {"mr": "शासकीय", "hi": "सरकारी"},
    "Unspecified": {"mr": "अनिर्दिष्ट", "hi": "अनिर्दिष्ट"},
    # student stream
    "Science (PCM)": {"mr": "विज्ञान (PCM)", "hi": "विज्ञान (PCM)"},
    "Science (PCB)": {"mr": "विज्ञान (PCB)", "hi": "विज्ञान (PCB)"},
    "Science": {"mr": "विज्ञान", "hi": "विज्ञान"},
    "Commerce": {"mr": "वाणिज्य", "hi": "वाणिज्य"},
    "Arts": {"mr": "कला", "hi": "कला"},
    # places (location filters / profile district)
    "Maharashtra": {"mr": "महाराष्ट्र", "hi": "महाराष्ट्र"},
    "Pune": {"mr": "पुणे", "hi": "पुणे"},
    "Mumbai": {"mr": "मुंबई", "hi": "मुंबई"},
    "Navi Mumbai": {"mr": "नवी मुंबई", "hi": "नवी मुंबई"},
    "Thane": {"mr": "ठाणे", "hi": "ठाणे"},
    "Nagpur": {"mr": "नागपूर", "hi": "नागपुर"},
    "Nashik": {"mr": "नाशिक", "hi": "नासिक"},
    "Aurangabad": {"mr": "औरंगाबाद", "hi": "औरंगाबाद"},
    "Chhatrapati Sambhajinagar": {"mr": "छत्रपती संभाजीनगर", "hi": "छत्रपति संभाजीनगर"},
    "Kolhapur": {"mr": "कोल्हापूर", "hi": "कोल्हापुर"},
    "Sangli": {"mr": "सांगली", "hi": "सांगली"},
    "Satara": {"mr": "सातारा", "hi": "सातारा"},
    "Amravati": {"mr": "अमरावती", "hi": "अमरावती"},
    "Solapur": {"mr": "सोलापूर", "hi": "सोलापुर"},
    "Latur": {"mr": "लातूर", "hi": "लातूर"},
    "Jalgaon": {"mr": "जळगाव", "hi": "जलगाँव"},
    "Ahmednagar": {"mr": "अहमदनगर", "hi": "अहमदनगर"},
    "Nanded": {"mr": "नांदेड", "hi": "नांदेड़"},
    # data-quality words
    "verified": {"mr": "पडताळलेले", "hi": "सत्यापित"},
    "unverified": {"mr": "न पडताळलेले", "hi": "असत्यापित"},
    "verified_official": {"mr": "अधिकृतरीत्या पडताळलेले", "hi": "आधिकारिक रूप से सत्यापित"},
    "unknown": {"mr": "अज्ञात", "hi": "अज्ञात"},
    # college-profile chunk types
    "passage": {"mr": "उतारा", "hi": "अंश"},
    "college profile": {"mr": "कॉलेज प्रोफाइल", "hi": "कॉलेज प्रोफ़ाइल"},
}


def term(value, lang: str) -> str:
    """Localise a known data value (category meaning, list type, status ...); unknown values are kept."""
    s = "" if value is None else str(value)
    if lang == "en":
        return s
    return (_TERMS.get(s) or _TERMS.get(s.strip()) or {}).get(lang, s)


def localize_category_meaning(meaning: str, lang: str) -> str:
    if lang == "en" or not meaning:
        return meaning
    whole = term(meaning, lang)
    if whole != meaning:
        return whole
    parts = re.split(r",\s*(?![^()]*\))", meaning)
    return ", ".join(term(p.strip(), lang) for p in parts)


def localize_fee(text, lang: str) -> str:
    """'₹90,600/yr (40% MahaDBT waiver)', 'FRA Slabs', 'Audited T&P' ... for display."""
    s = "" if text is None else str(text)
    if lang == "en" or not s:
        return s
    yr = "वर्ष"
    s = s.replace("/yr", f"/{yr}")
    s = re.sub(r"\((\d+)% MahaDBT waiver\)", (r"(\1% MahaDBT सवलत)" if lang == "mr" else r"(\1% MahaDBT छूट)"), s)
    fixed = {
        "FRA Slabs": {"mr": "FRA शुल्क टप्पे", "hi": "FRA फ़ीस स्लैब"},
        "FRA Approved": {"mr": "FRA मंजूर", "hi": "FRA स्वीकृत"},
        "Audited T&P": {"mr": "T&P लेखापरीक्षित", "hi": "T&P ऑडिटेड"},
        "Not available": {"mr": "उपलब्ध नाही", "hi": "उपलब्ध नहीं"},
    }
    return fixed.get(s, {}).get(lang, s)


def localize_roi(text, lang: str) -> str:
    """ROIService.display_summary values for display."""
    s = "" if text is None else str(text)
    if lang == "en" or not s:
        return s
    m = re.match(r"^(\d+(?:\.\d+)?)x \((Median|Average) Pkg / 4-Yr Tuition\)$", s)
    if m:
        metric = {"Median": {"mr": "मध्यम", "hi": "मीडियन"}, "Average": {"mr": "सरासरी", "hi": "औसत"}}[m.group(2)][lang]
        return (f"{m.group(1)}x ({metric} पॅकेज / 4 वर्षांचे शिक्षण शुल्क)" if lang == "mr"
                else f"{m.group(1)}x ({metric} पैकेज / 4 साल की ट्यूशन फ़ीस)")
    if s.startswith("Not computable") or s.startswith("Not Computable"):
        return "गणना शक्य नाही (माहिती अपुरी)" if lang == "mr" else "गणना संभव नहीं (अपर्याप्त जानकारी)"
    return s


_REASONS = [
    (re.compile(r"^No historical cutoff series for this institute, branch and category\.?$"),
     {"mr": "या संस्था, शाखा आणि प्रवर्गासाठी मागील कटऑफची मालिका उपलब्ध नाही",
      "hi": "इस संस्थान, ब्रांच और कैटेगरी के लिए पिछले कटऑफ़ की शृंखला उपलब्ध नहीं है"}),
    (re.compile(r"^Programme has no (\S+) cutoff \(latest data (\d+)\); it may have been discontinued or restructured\.?$"),
     {"mr": "या अभ्यासक्रमाचा {0} चा कटऑफ नाही (नवीनतम माहिती {1}); तो बंद किंवा पुनर्रचित झाला असू शकतो",
      "hi": "इस कोर्स का {0} का कटऑफ़ नहीं है (नवीनतम जानकारी {1}); हो सकता है यह बंद या पुनर्गठित हो गया हो"}),
    (re.compile(r"^Only (\d+) year of history; at least (\d+) are required\.?$"),
     {"mr": "फक्त {0} वर्षांचा इतिहास आहे; किमान {1} वर्षे आवश्यक आहेत",
      "hi": "सिर्फ़ {0} साल का इतिहास है; कम से कम {1} साल ज़रूरी हैं"}),
    (re.compile(r"^Could not build features for this series\.?$"),
     {"mr": "या मालिकेसाठी अंदाज तयार करता आला नाही", "hi": "इस शृंखला के लिए अनुमान तैयार नहीं हो सका"}),
    (re.compile(r"^Historical cutoffs for this series are too volatile \(σ=(\S+)\) for a reliable prediction\.?$"),
     {"mr": "या मालिकेचे मागील कटऑफ खूप अस्थिर आहेत (σ={0}), त्यामुळे विश्वासार्ह अंदाज देता येत नाही",
      "hi": "इस शृंखला के पिछले कटऑफ़ बहुत अस्थिर हैं (σ={0}), इसलिए भरोसेमंद अनुमान नहीं दिया जा सकता"}),
    (re.compile(r"^Predictions in this cutoff range \(around (\d+)%ile\) are not reliable enough: backtest error "
                r"(?:unknown|(\S+) pts) for similar programmes\. See the historical cutoffs instead\.?$"),
     {"mr": "या कटऑफ श्रेणीतील (सुमारे {0} पर्सेंटाइल) अंदाज पुरेसे विश्वासार्ह नाहीत; त्याऐवजी मागील कटऑफ पाहा",
      "hi": "इस कटऑफ़ रेंज (लगभग {0} पर्सेंटाइल) के अनुमान पर्याप्त भरोसेमंद नहीं हैं; इसकी जगह पिछले कटऑफ़ देखें"}),
    (re.compile(r"^forecast model not (?:loaded|available).*$"),
     {"mr": "अंदाज मॉडेल उपलब्ध नाही", "hi": "अनुमान मॉडल उपलब्ध नहीं है"}),
    (re.compile(r"^Prediction unavailable\.?$"), {"mr": "अंदाज उपलब्ध नाही", "hi": "अनुमान उपलब्ध नहीं"}),
]


def localize_reason(reason, lang: str) -> Optional[str]:
    """Forecaster ``reason`` text (no trailing full stop) or None when unknown."""
    s = "" if reason is None else str(reason).strip()
    for rx, out in _REASONS:
        m = rx.match(s)
        if m:
            return out[lang].format(*[g or "" for g in m.groups()])
    return None


# ---------------------------------------------------------------------------
# Evidence rows (CutoffAgent / CutoffAnalyzer / CollegeInfoAgent / orchestrator evidence notes)
# ---------------------------------------------------------------------------
_CUTOFF_ROW = re.compile(
    r"^(?P<year>\d{4}-\d{2}) (?P<inst>.+?) - (?P<branch>.+) - (?P<cat>[A-Z0-9_]+)(?: \((?P<meaning>.+)\))?: "
    r"round (?P<rnd>\S+) stage (?P<stage>\S+), closing rank (?P<rank>\S+), percentile (?P<pct>\S+), "
    r"list type (?P<lt>\S+)(?: \(source: (?P<src>.+?)(?:, page (?P<page>\d+))?\))?$")
_TREND_HEAD = re.compile(r"^HISTORICAL CUTOFF TREND \((?P<body>.+), Round (?P<rnd>\S+)\):$")
_TREND_ROW = re.compile(r"^(?P<yr>\d{4}-\d{2}): Closing Rank = (?P<rank>\S+), Closing Percentile = (?P<pct>\S+)$")
_TREND_SHIFT = re.compile(r"^Shift \((?P<a>\S+) -> (?P<b>\S+)\): Rank Delta = (?P<dr>\S+), Percentile Delta = (?P<dp>\S+)$")
_PERS_NOTE = re.compile(r"^Candidate Category: (?P<cat>.+?) \| Academic Score: (?P<score>.+)$")
_INFO_HEAD = re.compile(r"^\((?P<kind>[^,]+), source: (?P<src>.+)\):$")
_BRANCH_MISSING = re.compile(r"^The requested branch '(?P<branch>.+)' is not offered by (?P<name>.+)\.$")
_NO_TREND = re.compile(r"^No matching historical records found for (?P<code>\S+) - (?P<rest>.+) \(Round (?P<rnd>\S+)\)\.$")

_EV_FIXED: Dict[str, Dict[str, str]] = {
    "RAW EVIDENCE RECORDS:": {"mr": "मूळ पुरावा नोंदी:", "hi": "मूल साक्ष्य रिकॉर्ड:"},
    "No matching cutoff records found.": {"mr": "जुळणाऱ्या कटऑफ नोंदी सापडल्या नाहीत.", "hi": "मिलते कटऑफ़ रिकॉर्ड नहीं मिले।"},
    "No matching cutoff records found across colleges.": {"mr": "कोणत्याही कॉलेजमध्ये जुळणाऱ्या कटऑफ नोंदी सापडल्या नाहीत.",
                                                         "hi": "किसी भी कॉलेज में मिलते कटऑफ़ रिकॉर्ड नहीं मिले।"},
    "No relevant information found in the college dataset.": {"mr": "कॉलेज माहितीसंग्रहात संबंधित माहिती सापडली नाही.",
                                                             "hi": "कॉलेज डेटासेट में संबंधित जानकारी नहीं मिली।"},
    "Detailed college profile information is not available right now.": {
        "mr": "कॉलेजची सविस्तर माहिती (प्रोफाइल) सध्या उपलब्ध नाही.",
        "hi": "कॉलेज की विस्तृत जानकारी (प्रोफ़ाइल) अभी उपलब्ध नहीं है।"},
    "Recommendation: Review this institute's category cutoff against your option form priority.": {
        "mr": "शिफारस: तुमच्या ऑप्शन फॉर्ममधील प्राधान्यक्रमाशी या संस्थेचा तुमच्या प्रवर्गाचा कटऑफ ताडून पाहा.",
        "hi": "सुझाव: अपने ऑप्शन फ़ॉर्म की प्राथमिकता से इस संस्थान का आपकी कैटेगरी का कटऑफ़ मिलाकर देखें।"},
    "Historical observations describe past CAP rounds only. Cutoff shifts reflect previous batch competition and "
    "do not guarantee future round outcomes.": {
        "mr": "ही निरीक्षणे केवळ मागील CAP फेऱ्यांची आहेत. कटऑफमधील बदल मागील तुकडीतील स्पर्धा दर्शवतात; "
              "पुढील फेऱ्यांच्या निकालाची हमी देत नाहीत.",
        "hi": "ये अवलोकन केवल पिछले CAP राउंड के हैं। कटऑफ़ में बदलाव पिछले बैच की प्रतिस्पर्धा दिखाते हैं; "
              "आगे के राउंड के नतीजों की गारंटी नहीं देते।"},
    "Requested branch is not offered at this institute.": {"mr": "विचारलेली शाखा या संस्थेत उपलब्ध नाही.",
                                                          "hi": "पूछी गई ब्रांच इस संस्थान में उपलब्ध नहीं है।"},
    "Trend analysis unavailable.": {"mr": "ट्रेंड विश्लेषण उपलब्ध नाही.", "hi": "ट्रेंड विश्लेषण उपलब्ध नहीं।"},
    "No trend data available.": {"mr": "ट्रेंडची माहिती उपलब्ध नाही.", "hi": "ट्रेंड की जानकारी उपलब्ध नहीं।"},
    "No evidence retrieved.": {"mr": "कोणताही पुरावा मिळाला नाही.", "hi": "कोई साक्ष्य नहीं मिला।"},
    "No institute_code is stored for this college, so cutoff records cannot be looked up. No cutoff values were generated.": {
        "mr": "या कॉलेजचा संस्था कोड नोंदवलेला नाही, त्यामुळे कटऑफ नोंदी शोधता आल्या नाहीत. कोणतेही कटऑफ आकडे तयार केलेले नाहीत.",
        "hi": "इस कॉलेज का संस्थान कोड दर्ज नहीं है, इसलिए कटऑफ़ रिकॉर्ड नहीं खोजे जा सके। कोई कटऑफ़ आँकड़े नहीं बनाए गए।"},
    "No institute_code is stored for this college, so cutoff trend records cannot be looked up. No cutoff values were generated.": {
        "mr": "या कॉलेजचा संस्था कोड नोंदवलेला नाही, त्यामुळे कटऑफ ट्रेंड नोंदी शोधता आल्या नाहीत. कोणतेही कटऑफ आकडे तयार केलेले नाहीत.",
        "hi": "इस कॉलेज का संस्थान कोड दर्ज नहीं है, इसलिए कटऑफ़ ट्रेंड रिकॉर्ड नहीं खोजे जा सके। कोई कटऑफ़ आँकड़े नहीं बनाए गए।"},
}


_CAT_CODE = re.compile(r"^(?P<pre>DEFR|PWDR|DEF|PWD)?(?P<gl>[GL])?(?P<base>OPEN|OBC|SEBC|SC|ST|VJ|NT1|NT2|NT3|EWS|TFWS|ORPHAN|MI)?(?P<suf>[SHO])?$")


def _category_base(cat: Optional[str]) -> str:
    """'GOPENS' / 'OPEN' / 'obc' -> 'OPEN' / 'OPEN' / 'OBC' (the caste/quota part only)."""
    c = re.sub(r"[^A-Z0-9]", "", str(cat or "").upper())
    m = _CAT_CODE.match(c)
    return (m.group("base") if m and m.group("base") else c) or "OPEN"


def cutoff_row_rank(body: str, student_category: Optional[str]) -> tuple:
    """Sort key that puts the rows a student cares about first.

    Order: the student's own category on a general (G) or ladies (L) seat, then other general
    seats, then other ordinary categories, then special quotas (defence, PWD, orphan, minority institute quota);
    within each group the newest year and earliest round first. Rows that are not cutoff rows keep
    their place after the cutoff rows.
    """
    m = _CUTOFF_ROW.match((body or "").strip())
    if not m:
        return (9, 0, 0)
    code = m.group("cat")
    cm = _CAT_CODE.match(code)
    pre, gl, base = (cm.group("pre"), cm.group("gl"), cm.group("base")) if cm else (None, None, None)
    special = bool(pre) or base in ("ORPHAN", "MI")
    mine = base == _category_base(student_category)
    if mine and not special and gl == "G":
        group = 0
    elif mine and not special:
        group = 1
    elif not special and gl == "G":
        group = 2
    elif not special:
        group = 3
    else:
        group = 4
    year = int(m.group("year")[:4])
    try:
        rnd = int(m.group("rnd"))
    except ValueError:
        rnd = 9
    return (group, -year, rnd)


def split_cutoff_row(body: str, lang: str) -> Optional[tuple]:
    """(group label, short line) for a cutoff evidence row, or None if it is not one.

    Rows of one branch and category share the label, so it is said once (as a heading) instead of on
    every line: ('Computer Engineering — GOPENS (Open, State Level)', '2024-25 Round 1: 99.56 percentile, rank #1,112').
    """
    m = _CUTOFF_ROW.match((body or "").strip())
    if not m:
        return None
    g = m.groupdict()
    try:
        pct = f"{float(g['pct'].rstrip('%')):.2f}"
    except ValueError:
        pct = g["pct"].rstrip("%")
    meaning = localize_category_meaning(g["meaning"], lang) if g["meaning"] and lang != "en" else g["meaning"]
    label = f"{g['branch']} — {g['cat']} ({meaning})" if meaning else f"{g['branch']} — {g['cat']}"
    if lang == "mr":
        return label, f"{g['year']} फेरी {g['rnd']}: पर्सेंटाइल {pct}, अंतिम रँक {g['rank']}"
    if lang == "hi":
        return label, f"{g['year']} राउंड {g['rnd']}: पर्सेंटाइल {pct}, क्लोज़िंग रैंक {g['rank']}"
    return label, f"{g['year']} Round {g['rnd']}: {pct} percentile, rank {g['rank']}"


def localize_evidence_line(body: str, lang: str) -> Optional[str]:
    """Display form of one evidence row in ``lang``; None when the row is not a known template.

    Institute and branch names, category tokens, evidence/source file names and numbers are kept.
    """
    s = (body or "").strip()
    if lang == "en" or not s:
        return s
    mr = lang == "mr"
    fixed = _EV_FIXED.get(s)
    if fixed:
        return fixed[lang]
    if s == LINES["cutoff_unavailable"]["en"]:
        return LINES["cutoff_unavailable"][lang]
    m = _CUTOFF_ROW.match(s)
    if m:
        g = m.groupdict()
        meaning = f" ({localize_category_meaning(g['meaning'], lang)})" if g["meaning"] else ""
        lt = term(g["lt"], lang)
        src = ""
        if g["src"]:
            page = (f", पान {g['page']}" if mr else f", पेज {g['page']}") if g["page"] else ""
            src = f" (स्रोत: {g['src']}{page})"
        if mr:
            return (f"{g['year']} {g['inst']} - {g['branch']} - {g['cat']}{meaning}: फेरी {g['rnd']} टप्पा {g['stage']}, "
                    f"अंतिम रँक {g['rank']}, पर्सेंटाइल {g['pct']}, यादी प्रकार {lt}{src}")
        return (f"{g['year']} {g['inst']} - {g['branch']} - {g['cat']}{meaning}: राउंड {g['rnd']} चरण {g['stage']}, "
                f"क्लोज़िंग रैंक {g['rank']}, पर्सेंटाइल {g['pct']}, सूची प्रकार {lt}{src}")
    m = _TREND_HEAD.match(s)
    if m:
        return (f"मागील कटऑफ ट्रेंड ({m['body']}, फेरी {m['rnd']}):" if mr
                else f"पिछला कटऑफ़ ट्रेंड ({m['body']}, राउंड {m['rnd']}):")
    m = _TREND_ROW.match(s)
    if m:
        return (f"{m['yr']}: अंतिम रँक = {m['rank']}, अंतिम पर्सेंटाइल = {m['pct']}" if mr
                else f"{m['yr']}: क्लोज़िंग रैंक = {m['rank']}, क्लोज़िंग पर्सेंटाइल = {m['pct']}")
    m = _TREND_SHIFT.match(s)
    if m:
        return (f"बदल ({m['a']} → {m['b']}): रँक बदल = {m['dr']}, पर्सेंटाइल बदल = {m['dp']}" if mr
                else f"बदलाव ({m['a']} → {m['b']}): रैंक बदलाव = {m['dr']}, पर्सेंटाइल बदलाव = {m['dp']}")
    m = _PERS_NOTE.match(s)
    if m:
        score = m["score"]
        if score == "Declared":
            score = "नोंदवलेले" if mr else "दर्ज"
        return (f"उमेदवाराचा प्रवर्ग: {m['cat']} | शैक्षणिक गुण: {score}" if mr
                else f"उम्मीदवार की कैटेगरी: {m['cat']} | शैक्षणिक स्कोर: {score}")
    m = _INFO_HEAD.match(s)
    if m:
        return f"({term(m['kind'], lang)}, स्रोत: {term(m['src'], lang)}):"
    m = _BRANCH_MISSING.match(s)
    if m:
        return (f"{m['name']} मध्ये '{m['branch']}' ही शाखा उपलब्ध नाही." if mr
                else f"{m['name']} में '{m['branch']}' ब्रांच उपलब्ध नहीं है।")
    m = _NO_TREND.match(s)
    if m:
        return (f"{m['code']} - {m['rest']} (फेरी {m['rnd']}) साठी मागील नोंदी सापडल्या नाहीत." if mr
                else f"{m['code']} - {m['rest']} (राउंड {m['rnd']}) के लिए पिछले रिकॉर्ड नहीं मिले।")
    return None


# ---------------------------------------------------------------------------
# Uploaded-PDF summary (pdf_service.summarize) for display
# ---------------------------------------------------------------------------
_DOC_LABELS = {
    "MHT-CET / JEE scorecard": {"mr": "MHT-CET / JEE गुणपत्रक", "hi": "MHT-CET / JEE स्कोरकार्ड"},
    "CAP option form": {"mr": "CAP ऑप्शन फॉर्म", "hi": "CAP ऑप्शन फ़ॉर्म"},
    "Seat matrix": {"mr": "जागांचा तक्ता", "hi": "सीट मैट्रिक्स"},
    "Merit list": {"mr": "गुणवत्ता यादी", "hi": "मेरिट सूची"},
    "CAP cutoff list": {"mr": "CAP कटऑफ यादी", "hi": "CAP कटऑफ़ सूची"},
    "Fee structure": {"mr": "शुल्क रचना", "hi": "फ़ीस संरचना"},
    "CAP allotment letter": {"mr": "CAP प्रवेश वाटप पत्र", "hi": "CAP आवंटन पत्र"},
    "PDF document": {"mr": "PDF दस्तऐवज", "hi": "PDF दस्तावेज़"},
}


def localize_pdf_summary(summary: str, lang: str) -> str:
    if lang == "en" or not summary:
        return summary
    mr = lang == "mr"
    out = []
    for bit in summary.split(" · "):
        if bit in _DOC_LABELS:
            out.append(_DOC_LABELS[bit][lang])
            continue
        m = re.match(r"^(\d+) pages?$", bit)
        if m:
            out.append(f"{m[1]} पाने" if mr else f"{m[1]} पेज")
            continue
        m = re.match(r"^(percentile|category|merit no\.|allotted:) (.+)$", bit)
        if m:
            label = {"percentile": ("पर्सेंटाइल", "पर्सेंटाइल"), "category": ("प्रवर्ग", "कैटेगरी"),
                     "merit no.": ("मेरिट क्रमांक", "मेरिट नंबर"), "allotted:": ("वाटप:", "आवंटित:")}[m[1]]
            out.append(f"{label[0] if mr else label[1]} {m[2]}")
            continue
        m = re.match(r"^(\d+) DTE choice codes$", bit)
        if m:
            out.append(f"{m[1]} DTE चॉइस कोड")
            continue
        m = re.match(r"^first (\d+) pages read$", bit)
        if m:
            out.append(f"पहिली {m[1]} पाने वाचली" if mr else f"पहले {m[1]} पेज पढ़े गए")
            continue
        out.append(bit)  # e.g. the exam name ("MHT-CET 2026")
    return " · ".join(out)
