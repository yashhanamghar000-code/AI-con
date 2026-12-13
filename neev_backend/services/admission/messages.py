# -*- coding: utf-8 -*-
"""User-facing text for the admission tools in English, Marathi and Hindi."""
from typing import Any

MSG = {
    # ----------------------------------------------------------- option form checks
    "of.empty": {
        "en": "Your option form is empty. Build one from your profile or add colleges.",
        "mr": "तुमचा ऑप्शन फॉर्म रिकामा आहे. प्रोफाइलवरून तयार करा किंवा कॉलेज जोडा.",
        "hi": "आपका ऑप्शन फ़ॉर्म खाली है। प्रोफ़ाइल से बनाएँ या कॉलेज जोड़ें।",
    },
    "of.first_safe": {
        "en": "Choice 1 ({name}) is a very likely seat. If you are allotted choice 1 it is frozen automatically and you cannot move up later, so put the college you want most at number 1.",
        "mr": "पर्याय 1 ({name}) मिळण्याची शक्यता खूप जास्त आहे. पर्याय 1 मिळाल्यास तो आपोआप फ्रीझ होतो आणि नंतर वर जाता येत नाही, म्हणून तुम्हाला सर्वात जास्त हवे असलेले कॉलेज 1 नंबरवर ठेवा.",
        "hi": "विकल्प 1 ({name}) मिलने की संभावना बहुत ज़्यादा है। विकल्प 1 मिलने पर वह अपने-आप फ़्रीज़ हो जाता है और बाद में ऊपर नहीं जा सकते, इसलिए सबसे पसंदीदा कॉलेज को 1 नंबर पर रखें।",
    },
    "of.first_ok": {
        "en": "Choice 1 is an ambitious pick — good, because choice 1 is frozen automatically if allotted.",
        "mr": "पर्याय 1 महत्त्वाकांक्षी आहे — चांगले, कारण पर्याय 1 मिळाल्यास तो आपोआप फ्रीझ होतो.",
        "hi": "विकल्प 1 महत्वाकांक्षी है — अच्छा है, क्योंकि विकल्प 1 मिलने पर वह अपने-आप फ़्रीज़ होता है।",
    },
    "of.no_safe": {
        "en": "There is no safe option (80%+ chance). Add 3–5 colleges where your chance is high so you are sure to get a seat.",
        "mr": "एकही सुरक्षित पर्याय (80%+ शक्यता) नाही. सीट नक्की मिळावी म्हणून जास्त शक्यता असलेली 3–5 कॉलेज जोडा.",
        "hi": "कोई सुरक्षित विकल्प (80%+ संभावना) नहीं है। सीट पक्की करने के लिए ज़्यादा संभावना वाले 3–5 कॉलेज जोड़ें।",
    },
    "of.safe_ok": {
        "en": "{n} safe options (80%+ chance) protect you if cutoffs rise.",
        "mr": "{n} सुरक्षित पर्याय (80%+ शक्यता) कटऑफ वाढल्यास तुमचे संरक्षण करतात.",
        "hi": "{n} सुरक्षित विकल्प (80%+ संभावना) कटऑफ़ बढ़ने पर आपको बचाते हैं।",
    },
    "of.all_dream": {
        "en": "Every option is a dream pick (under 40% chance). You risk getting no seat in this round.",
        "mr": "सर्व पर्याय स्वप्नवत आहेत (40% पेक्षा कमी शक्यता). या फेरीत सीट न मिळण्याचा धोका आहे.",
        "hi": "सभी विकल्प सपनों वाले हैं (40% से कम संभावना)। इस राउंड में सीट न मिलने का ख़तरा है।",
    },
    "of.inversion": {
        "en": "{low} (choice {a}) is easier to get than {high} (choice {b}) but sits above it. You may be allotted {low} before your higher choice is even tried — move {high} up.",
        "mr": "{low} (पर्याय {a}) मिळणे {high} (पर्याय {b}) पेक्षा सोपे आहे, पण ते वर आहे. वरचा पर्याय तपासण्याआधीच {low} मिळू शकते — {high} वर हलवा.",
        "hi": "{low} (विकल्प {a}) मिलना {high} (विकल्प {b}) से आसान है, फिर भी वह ऊपर है। ऊँचा विकल्प जाँचने से पहले ही {low} मिल सकता है — {high} को ऊपर ले जाएँ।",
    },
    "of.order_ok": {
        "en": "Your order goes from hardest to easiest — this is the right way to fill the form.",
        "mr": "तुमचा क्रम सर्वात कठीण ते सर्वात सोपा आहे — फॉर्म भरण्याची हीच योग्य पद्धत आहे.",
        "hi": "आपका क्रम सबसे कठिन से सबसे आसान है — फ़ॉर्म भरने का यही सही तरीका है।",
    },
    "of.few": {
        "en": "Only {n} options. Most students list 15–30 so a single cutoff jump does not leave them without a seat.",
        "mr": "फक्त {n} पर्याय. एका कटऑफ बदलामुळे सीट जाऊ नये म्हणून बहुतेक विद्यार्थी 15–30 पर्याय देतात.",
        "hi": "केवल {n} विकल्प। एक कटऑफ़ बदलाव से सीट न छूटे, इसलिए ज़्यादातर छात्र 15–30 विकल्प भरते हैं।",
    },
    "of.duplicate": {
        "en": "{name} is listed more than once (choices {list}). Remove the extra entry.",
        "mr": "{name} एकापेक्षा जास्त वेळा आहे (पर्याय {list}). जास्तीची नोंद काढा.",
        "hi": "{name} एक से ज़्यादा बार है (विकल्प {list})। अतिरिक्त प्रविष्टि हटाएँ।",
    },
    "of.code_missing": {
        "en": "{n} options have no valid 9-digit choice code. Copy the exact code from the CET Cell list before submitting.",
        "mr": "{n} पर्यायांना वैध 9-अंकी चॉइस कोड नाही. सबमिट करण्यापूर्वी CET सेलच्या यादीतून अचूक कोड घ्या.",
        "hi": "{n} विकल्पों में मान्य 9-अंकीय चॉइस कोड नहीं है। जमा करने से पहले CET सेल की सूची से सही कोड लें।",
    },
    "of.unknown_chance": {
        "en": "{n} options have no reliable prediction; check their past cutoffs before deciding their position.",
        "mr": "{n} पर्यायांसाठी विश्वसनीय अंदाज नाही; त्यांचे स्थान ठरवण्याआधी मागील कटऑफ तपासा.",
        "hi": "{n} विकल्पों के लिए भरोसेमंद अनुमान नहीं है; उनकी जगह तय करने से पहले पिछले कटऑफ़ देखें।",
    },
    "of.no_percentile": {
        "en": "Add your MHT-CET percentile to your profile so chances can be calculated.",
        "mr": "शक्यता काढण्यासाठी तुमचे MHT-CET पर्सेंटाइल प्रोफाइलमध्ये जोडा.",
        "hi": "संभावना निकालने के लिए अपना MHT-CET पर्सेंटाइल प्रोफ़ाइल में जोड़ें।",
    },
    "of.nothing_found": {
        "en": "No colleges with a reliable prediction matched your profile. Add more branches or locations.",
        "mr": "तुमच्या प्रोफाइलशी जुळणारी विश्वसनीय अंदाज असलेली कॉलेज सापडली नाहीत. आणखी शाखा किंवा ठिकाणे जोडा.",
        "hi": "आपकी प्रोफ़ाइल से मेल खाते भरोसेमंद अनुमान वाले कॉलेज नहीं मिले। और ब्रांच या जगहें जोड़ें।",
    },
    "of.disclaimer": {
        "en": "Chances come from past CAP cutoffs and a prediction model; they are estimates, not guarantees. Always check choice codes in the official CET Cell list.",
        "mr": "शक्यता मागील CAP कटऑफ आणि अंदाज मॉडेलवर आधारित आहेत; ही हमी नाही, अंदाज आहे. चॉइस कोड नेहमी अधिकृत CET सेल यादीत तपासा.",
        "hi": "संभावना पिछले CAP कटऑफ़ और अनुमान मॉडल पर आधारित है; यह गारंटी नहीं, अनुमान है। चॉइस कोड हमेशा आधिकारिक CET सेल सूची में जाँचें।",
    },
    # ----------------------------------------------------------- allotment advice
    "al.auto_freeze.title": {"en": "Auto-freeze: accept this seat", "mr": "ऑटो-फ्रीझ: ही सीट स्वीकारा", "hi": "ऑटो-फ़्रीज़: यह सीट स्वीकार करें"},
    "al.auto_freeze.why": {
        "en": "You got your first preference ({name}). Choice 1 is frozen automatically: you cannot take part in later rounds, so accept the seat and complete admission.",
        "mr": "तुम्हाला पहिला पसंतीक्रम ({name}) मिळाला. पर्याय 1 आपोआप फ्रीझ होतो: पुढील फेऱ्यांत भाग घेता येत नाही, म्हणून सीट स्वीकारा आणि प्रवेश पूर्ण करा.",
        "hi": "आपको पहली पसंद ({name}) मिली। विकल्प 1 अपने-आप फ़्रीज़ होता है: आगे के राउंड में भाग नहीं ले सकते, इसलिए सीट स्वीकार कर प्रवेश पूरा करें।",
    },
    "al.freeze.title": {"en": "Freeze this seat", "mr": "ही सीट फ्रीझ करा", "hi": "यह सीट फ़्रीज़ करें"},
    "al.freeze.why": {
        "en": "Your higher choices have a low chance of opening up ({best}% at best), and later rounds rarely move much. Freezing locks {name} and ends the uncertainty.",
        "mr": "तुमच्या वरच्या पर्यायांची शक्यता कमी आहे (जास्तीत जास्त {best}%), आणि पुढील फेऱ्यांत फारसा बदल होत नाही. फ्रीझ केल्याने {name} पक्की होते.",
        "hi": "आपके ऊपर के विकल्पों की संभावना कम है (ज़्यादा से ज़्यादा {best}%), और आगे के राउंड में बदलाव कम होता है। फ़्रीज़ करने से {name} पक्की हो जाती है।",
    },
    "al.freeze_last.why": {
        "en": "This is the last CAP round you entered, so there is no later round to move up in. Accept and freeze {name}.",
        "mr": "ही तुम्ही दिलेली शेवटची CAP फेरी आहे, त्यामुळे पुढे जाण्यासाठी फेरी नाही. {name} स्वीकारा आणि फ्रीझ करा.",
        "hi": "यह आपका आख़िरी CAP राउंड है, आगे जाने के लिए कोई राउंड नहीं है। {name} स्वीकार कर फ़्रीज़ करें।",
    },
    "al.float.title": {"en": "Accept and float (betterment)", "mr": "स्वीकारा आणि फ्लोट करा (बेटरमेंट)", "hi": "स्वीकार करें और फ़्लोट करें (बेटरमेंट)"},
    "al.float.why": {
        "en": "{n} of your higher choices still have a fair chance (best: {top}, {best}%). Accept {name} so you keep a seat, and choose float so you can move up in the next round.",
        "mr": "तुमच्या वरच्या {n} पर्यायांना अजून बरी शक्यता आहे (सर्वोत्तम: {top}, {best}%). सीट राहावी म्हणून {name} स्वीकारा आणि पुढील फेरीत वर जाण्यासाठी फ्लोट निवडा.",
        "hi": "आपके ऊपर के {n} विकल्पों की अभी ठीक संभावना है (सबसे अच्छा: {top}, {best}%)। सीट बनी रहे इसलिए {name} स्वीकार करें और अगले राउंड में ऊपर जाने के लिए फ़्लोट चुनें।",
    },
    "al.slide.title": {"en": "Accept and slide (same college)", "mr": "स्वीकारा आणि स्लाइड करा (त्याच कॉलेजमध्ये)", "hi": "स्वीकार करें और स्लाइड करें (उसी कॉलेज में)"},
    "al.slide.why": {
        "en": "The higher choices with a fair chance are other branches at {inst}. Slide keeps you in this college and moves you only to a preferred branch here.",
        "mr": "बरी शक्यता असलेले वरचे पर्याय {inst} मधील इतर शाखा आहेत. स्लाइडमुळे तुम्ही याच कॉलेजमध्ये राहता आणि फक्त इथल्या पसंतीच्या शाखेत जाता.",
        "hi": "ठीक संभावना वाले ऊपर के विकल्प {inst} की दूसरी ब्रांच हैं। स्लाइड से आप इसी कॉलेज में रहते हैं और केवल यहाँ की पसंदीदा ब्रांच में जाते हैं।",
    },
    "al.none.title": {"en": "No seat this round", "mr": "या फेरीत सीट नाही", "hi": "इस राउंड में सीट नहीं"},
    "al.none.why": {
        "en": "You were not allotted a seat in round {round}. You stay eligible for the next round. Add more options with a high chance to your option form before it opens.",
        "mr": "फेरी {round} मध्ये सीट मिळाली नाही. तुम्ही पुढील फेरीसाठी पात्र राहता. ती सुरू होण्याआधी जास्त शक्यता असलेले पर्याय ऑप्शन फॉर्ममध्ये जोडा.",
        "hi": "राउंड {round} में सीट नहीं मिली। आप अगले राउंड के लिए पात्र हैं। वह शुरू होने से पहले ज़्यादा संभावना वाले विकल्प ऑप्शन फ़ॉर्म में जोड़ें।",
    },
    "al.step.accept": {
        "en": "Log in to the CET Cell CAP portal and accept the seat (pay the seat acceptance fee) before the deadline.",
        "mr": "मुदतीपूर्वी CET सेल CAP पोर्टलवर लॉग इन करून सीट स्वीकारा (सीट स्वीकृती शुल्क भरा).",
        "hi": "समय-सीमा से पहले CET सेल CAP पोर्टल पर लॉग इन करके सीट स्वीकार करें (सीट स्वीकृति शुल्क भरें)।",
    },
    "al.step.report": {
        "en": "Report to the allotted college with original documents and pay the fees within the reporting window.",
        "mr": "मूळ कागदपत्रांसह दिलेल्या कॉलेजमध्ये हजर व्हा आणि दिलेल्या कालावधीत फी भरा.",
        "hi": "मूल दस्तावेज़ों के साथ आवंटित कॉलेज में रिपोर्ट करें और तय अवधि में फ़ीस भरें।",
    },
    "al.step.float": {
        "en": "Choose \"Float\" (betterment) on the portal so you stay in the next round; your current seat is kept until you get a higher choice.",
        "mr": "पोर्टलवर \"फ्लोट\" (बेटरमेंट) निवडा म्हणजे तुम्ही पुढील फेरीत राहाल; वरचा पर्याय मिळेपर्यंत सध्याची सीट राहते.",
        "hi": "पोर्टल पर \"फ़्लोट\" (बेटरमेंट) चुनें ताकि आप अगले राउंड में रहें; ऊँचा विकल्प मिलने तक मौजूदा सीट बनी रहती है।",
    },
    "al.step.slide": {
        "en": "Choose \"Slide\" on the portal: you will only be moved to a higher-preference branch in the same college.",
        "mr": "पोर्टलवर \"स्लाइड\" निवडा: तुम्हाला फक्त त्याच कॉलेजमधील वरच्या पसंतीच्या शाखेत हलवले जाईल.",
        "hi": "पोर्टल पर \"स्लाइड\" चुनें: आपको केवल उसी कॉलेज की ऊँची पसंद वाली ब्रांच में ले जाया जाएगा।",
    },
    "al.step.freeze": {
        "en": "Choose \"Freeze\" on the portal; you will not take part in later rounds.",
        "mr": "पोर्टलवर \"फ्रीझ\" निवडा; तुम्ही पुढील फेऱ्यांत भाग घेणार नाही.",
        "hi": "पोर्टल पर \"फ़्रीज़\" चुनें; आप आगे के राउंड में भाग नहीं लेंगे।",
    },
    "al.step.update_form": {
        "en": "Review your option form: add colleges with a higher chance and check the order.",
        "mr": "तुमचा ऑप्शन फॉर्म तपासा: जास्त शक्यता असलेली कॉलेज जोडा आणि क्रम तपासा.",
        "hi": "अपना ऑप्शन फ़ॉर्म देखें: ज़्यादा संभावना वाले कॉलेज जोड़ें और क्रम जाँचें।",
    },
    "al.disclaimer": {
        "en": "CAP rules can change each year. Confirm freeze / float / slide rules and deadlines in the official CET Cell information brochure.",
        "mr": "CAP नियम दरवर्षी बदलू शकतात. फ्रीझ / फ्लोट / स्लाइड नियम आणि मुदती अधिकृत CET सेल माहितीपुस्तिकेत तपासा.",
        "hi": "CAP नियम हर साल बदल सकते हैं। फ़्रीज़ / फ़्लोट / स्लाइड नियम और समय-सीमा आधिकारिक CET सेल सूचना पुस्तिका में जाँचें।",
    },
}


def m(key: str, lang: str, **kw: Any) -> str:
    entry = MSG.get(key, {})
    text = entry.get(lang) or entry.get("en") or key
    try:
        return text.format(**kw)
    except (KeyError, IndexError):
        return text
