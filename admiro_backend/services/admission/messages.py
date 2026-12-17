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
    # ----------------------------------------------------------- CAP round simulator
    "sim.no_form": {
        "en": "Save your option form first, then run the simulation.",
        "mr": "आधी तुमचा ऑप्शन फॉर्म सेव्ह करा, मग सिम्युलेशन चालवा.",
        "hi": "पहले अपना ऑप्शन फ़ॉर्म सेव करें, फिर सिमुलेशन चलाएँ।",
    },
    "sim.no_percentile": {
        "en": "Add your MHT-CET percentile in your profile to run the simulation.",
        "mr": "सिम्युलेशनसाठी प्रोफाइलमध्ये तुमचा MHT-CET पर्सेंटाइल भरा.",
        "hi": "सिमुलेशन के लिए प्रोफ़ाइल में अपना MHT-CET पर्सेंटाइल भरें।",
    },
    "sim.no_year": {
        "en": "Round-wise cutoffs for {year} are not available.",
        "mr": "{year} चे फेरीनिहाय कटऑफ उपलब्ध नाहीत.",
        "hi": "{year} के राउंड-वार कटऑफ़ उपलब्ध नहीं हैं।",
    },
    "sim.round_got": {
        "en": "Round {r}: choice #{n} — {name}, {branch}.",
        "mr": "फेरी {r}: पर्याय #{n} — {name}, {branch}.",
        "hi": "राउंड {r}: विकल्प #{n} — {name}, {branch}।",
    },
    "sim.round_none": {
        "en": "Round {r}: no seat from your list.",
        "mr": "फेरी {r}: तुमच्या यादीतून जागा नाही.",
        "hi": "राउंड {r}: आपकी सूची से कोई सीट नहीं।",
    },
    "sim.final": {
        "en": "With {year} cutoffs, if you keep floating you would end with choice #{n}: {name}, {branch}.",
        "mr": "{year} च्या कटऑफनुसार, तुम्ही फ्लोट करत राहिल्यास शेवटी पर्याय #{n} मिळेल: {name}, {branch}.",
        "hi": "{year} के कटऑफ़ से, फ़्लोट करते रहने पर आखिर में विकल्प #{n} मिलेगा: {name}, {branch}।",
    },
    "sim.final_none": {
        "en": "With {year} cutoffs, none of your choices would have given you a seat. Add a few safer colleges at the end of your list.",
        "mr": "{year} च्या कटऑफनुसार तुमच्या कोणत्याच पर्यायात जागा मिळाली नसती. यादीच्या शेवटी काही सुरक्षित कॉलेज जोडा.",
        "hi": "{year} के कटऑफ़ से आपके किसी भी विकल्प में सीट नहीं मिलती। सूची के आखिर में कुछ सुरक्षित कॉलेज जोड़ें।",
    },
    "sim.auto_freeze": {
        "en": "You get choice 1 in round {r}. It is frozen automatically, so you stop there.",
        "mr": "फेरी {r} मध्ये पर्याय 1 मिळतो. तो आपोआप फ्रीझ होतो, त्यामुळे तुम्ही तिथेच थांबता.",
        "hi": "राउंड {r} में विकल्प 1 मिलता है। वह अपने-आप फ़्रीज़ हो जाता है, इसलिए आप वहीं रुकते हैं।",
    },
    "sim.close_call": {
        "en": "Close call: your percentile is only {gap} above the closing percentile of that seat.",
        "mr": "अटीतटी: तुमचा पर्सेंटाइल त्या जागेच्या शेवटच्या पर्सेंटाइलपेक्षा फक्त {gap} ने जास्त आहे.",
        "hi": "कड़ा मुकाबला: आपका पर्सेंटाइल उस सीट के क्लोज़िंग पर्सेंटाइल से सिर्फ़ {gap} ज़्यादा है।",
    },
    "sim.tougher": {
        "en": "In a tougher year (every cutoff 1 percentile higher) you would end with choice #{n}: {name}.",
        "mr": "कठीण वर्षात (प्रत्येक कटऑफ 1 पर्सेंटाइलने जास्त) शेवटी पर्याय #{n} मिळेल: {name}.",
        "hi": "कठिन साल में (हर कटऑफ़ 1 पर्सेंटाइल ज़्यादा) आखिर में विकल्प #{n} मिलेगा: {name}।",
    },
    "sim.tougher_none": {
        "en": "In a tougher year (every cutoff 1 percentile higher) you would get no seat from this list. Add safer options.",
        "mr": "कठीण वर्षात (प्रत्येक कटऑफ 1 पर्सेंटाइलने जास्त) या यादीतून जागा मिळणार नाही. सुरक्षित पर्याय जोडा.",
        "hi": "कठिन साल में (हर कटऑफ़ 1 पर्सेंटाइल ज़्यादा) इस सूची से सीट नहीं मिलेगी। सुरक्षित विकल्प जोड़ें।",
    },
    "sim.other_year": {
        "en": "With {year} cutoffs you would have ended with choice #{n}: {name}.",
        "mr": "{year} च्या कटऑफनुसार शेवटी पर्याय #{n} मिळाला असता: {name}.",
        "hi": "{year} के कटऑफ़ से आखिर में विकल्प #{n} मिलता: {name}।",
    },
    "sim.other_year_none": {
        "en": "With {year} cutoffs you would have got no seat from this list.",
        "mr": "{year} च्या कटऑफनुसार या यादीतून जागा मिळाली नसती.",
        "hi": "{year} के कटऑफ़ से इस सूची से सीट नहीं मिलती।",
    },
    "sim.no_data": {
        "en": "Choices with no {year} cutoff for your category: {n}. They are not counted.",
        "mr": "तुमच्या प्रवर्गाचा {year} कटऑफ नसलेले पर्याय: {n}. ते मोजलेले नाहीत.",
        "hi": "आपकी श्रेणी के {year} कटऑफ़ के बिना विकल्प: {n}। इन्हें नहीं गिना गया।",
    },
    "sim.disclaimer": {
        "en": "This replays past CAP rounds with official cutoffs; it is not a prediction or a guarantee. Home-university seats are not counted, so your real chances can only be the same or better.",
        "mr": "हे अधिकृत कटऑफसह मागील CAP फेऱ्यांचे पुनरावलोकन आहे; अंदाज किंवा हमी नाही. होम-युनिव्हर्सिटी जागा मोजलेल्या नाहीत, त्यामुळे तुमची खरी शक्यता तितकीच किंवा जास्त असू शकते.",
        "hi": "यह आधिकारिक कटऑफ़ के साथ पिछले CAP राउंड को दोहराता है; यह अनुमान या गारंटी नहीं है। होम-यूनिवर्सिटी सीटें नहीं गिनी गईं, इसलिए आपकी असली संभावना उतनी या बेहतर ही हो सकती है।",
    },
    # ----------------------------------------------------------- 4-year cost calculator
    "cost.no_colleges": {
        "en": "Add colleges to your option form, or pick colleges to compare.",
        "mr": "ऑप्शन फॉर्ममध्ये कॉलेज जोडा किंवा तुलना करण्यासाठी कॉलेज निवडा.",
        "hi": "ऑप्शन फ़ॉर्म में कॉलेज जोड़ें या तुलना के लिए कॉलेज चुनें।",
    },
    "cost.no_fee": {
        "en": "The FRA fee for this college is not in our records yet. Check the college's FRA fee order on its official website.",
        "mr": "या कॉलेजचे FRA शुल्क अजून आमच्या नोंदीत नाही. कॉलेजच्या अधिकृत वेबसाइटवर FRA शुल्क आदेश पाहा.",
        "hi": "इस कॉलेज की FRA फ़ीस अभी हमारे रिकॉर्ड में नहीं है। कॉलेज की आधिकारिक वेबसाइट पर FRA फ़ीस आदेश देखें।",
    },
    "cost.best": {
        "en": "Best scheme for your answers: {name}.",
        "mr": "तुमच्या उत्तरांनुसार सर्वोत्तम योजना: {name}.",
        "hi": "आपके जवाबों के अनुसार सबसे अच्छी योजना: {name}।",
    },
    "cost.none": {
        "en": "No fee scheme matches your answers, so the full FRA fee is used.",
        "mr": "तुमच्या उत्तरांशी जुळणारी शुल्क योजना नाही, त्यामुळे पूर्ण FRA शुल्क धरले आहे.",
        "hi": "आपके जवाबों से कोई फ़ीस योजना मेल नहीं खाती, इसलिए पूरी FRA फ़ीस ली गई है।",
    },
    "cost.no_income": {
        "en": "Choose your family income to see which fee schemes you may get.",
        "mr": "कोणत्या शुल्क योजना मिळू शकतात हे पाहण्यासाठी कौटुंबिक उत्पन्न निवडा.",
        "hi": "कौन-सी फ़ीस योजनाएँ मिल सकती हैं, यह देखने के लिए पारिवारिक आय चुनें।",
    },
    "cost.disclaimer": {
        "en": "Fees are FRA-approved fees for the year shown; FRA revises them every year. Scheme savings are estimates from published rules — MahaDBT and your college decide eligibility. Confirm on {portal}. Living costs are the numbers you entered.",
        "mr": "शुल्क दाखवलेल्या वर्षाचे FRA-मान्य शुल्क आहे; FRA दरवर्षी ते बदलते. योजनेतील बचत प्रकाशित नियमांवरून अंदाजे आहे — पात्रता MahaDBT व कॉलेज ठरवतात. {portal} वर खात्री करा. राहण्याचा खर्च तुम्ही भरलेले आकडे आहेत.",
        "hi": "फ़ीस दिखाए गए वर्ष की FRA-स्वीकृत फ़ीस है; FRA हर साल इसे बदलता है। योजना की बचत प्रकाशित नियमों से अनुमानित है — पात्रता MahaDBT और कॉलेज तय करते हैं। {portal} पर पुष्टि करें। रहने का खर्च आपके भरे आँकड़े हैं।",
    },
}


# ----------------------------------------------------------- tools answered in chat
MSG.update({
    "chat.sim_title": {"en": "CAP round simulation ({year})", "mr": "CAP फेरी सिम्युलेशन ({year})", "hi": "CAP राउंड सिम्युलेशन ({year})"},
    "chat.sim_name": {"en": "CAP round simulator", "mr": "CAP फेरी सिम्युलेटर", "hi": "CAP राउंड सिम्युलेटर"},
    "chat.rounds": {"en": "Round by round", "mr": "फेरीनिहाय", "hi": "राउंड-दर-राउंड"},
    "chat.meaning": {"en": "What this means", "mr": "याचा अर्थ", "hi": "इसका मतलब"},
    "chat.cost_title": {"en": "True 4-year cost", "mr": "खरा 4 वर्षांचा खर्च", "hi": "असली 4 साल का खर्च"},
    "chat.per_college": {"en": "Per college", "mr": "कॉलेजनिहाय", "hi": "कॉलेज-वार"},
    "chat.schemes": {"en": "Schemes you may qualify for", "mr": "तुम्ही पात्र ठरू शकता अशा योजना", "hi": "जिन योजनाओं के आप पात्र हो सकते हैं"},
    "chat.cost_row": {
        "en": "{name}: {total} for 4 years ({pay}/year fees{scheme}, {living}/year living). FRA {year}.",
        "mr": "{name}: 4 वर्षांसाठी {total} (फी {pay}/वर्ष{scheme}, राहणे {living}/वर्ष). FRA {year}.",
        "hi": "{name}: 4 साल के लिए {total} (फ़ीस {pay}/साल{scheme}, रहना {living}/साल)। FRA {year}।",
    },
    "chat.cost_row_fees": {
        "en": "{name}: {total} for 4 years ({pay}/year fees{scheme}). FRA {year}.",
        "mr": "{name}: 4 वर्षांसाठी {total} (फी {pay}/वर्ष{scheme}). FRA {year}.",
        "hi": "{name}: 4 साल के लिए {total} (फ़ीस {pay}/साल{scheme})। FRA {year}।",
    },
    "chat.cost_scheme": {"en": " after {name}", "mr": ", {name} नंतर", "hi": ", {name} के बाद"},
    "chat.cost_cheapest": {"en": "Cheapest: {name}.", "mr": "सर्वात स्वस्त: {name}.", "hi": "सबसे सस्ता: {name}।"},
    "chat.cost_nofee": {"en": "{name}: no official FRA fee record, so no cost is shown.",
                        "mr": "{name}: अधिकृत FRA फी नोंद नाही, त्यामुळे खर्च दाखवलेला नाही.",
                        "hi": "{name}: आधिकारिक FRA फ़ीस रिकॉर्ड नहीं है, इसलिए खर्च नहीं दिखाया गया।"},
    "chat.allot_title": {"en": "Seat allotment advice", "mr": "जागा वाटप सल्ला", "hi": "सीट अलॉटमेंट सलाह"},
    "chat.steps": {"en": "Next steps", "mr": "पुढील पावले", "hi": "अगले कदम"},
    "chat.need_login": {"en": "Log in to use this tool in chat. It works on your saved profile and option form.",
                        "mr": "चॅटमध्ये हे साधन वापरण्यासाठी लॉग इन करा. ते तुमच्या सेव्ह केलेल्या प्रोफाइल व ऑप्शन फॉर्मवर चालते.",
                        "hi": "चैट में यह टूल इस्तेमाल करने के लिए लॉग इन करें। यह आपकी सेव की गई प्रोफ़ाइल और ऑप्शन फ़ॉर्म पर चलता है।"},
    "chat.need_sub": {"en": "This tool is part of the CAP season plan. Subscribe to use it here and on the Tools page.",
                      "mr": "हे साधन CAP सीझन प्लॅनचा भाग आहे. इथे आणि टूल्स पेजवर वापरण्यासाठी सबस्क्राइब करा.",
                      "hi": "यह टूल CAP सीज़न प्लान का हिस्सा है। यहाँ और टूल्स पेज पर इस्तेमाल करने के लिए सब्सक्राइब करें।"},
    "chat.need_pref": {"en": "Tell me the preference number you got and the round, for example: \"I got choice 5 in round 1, should I freeze?\"",
                       "mr": "मिळालेला पसंती क्रमांक आणि फेरी सांगा, उदा.: \"फेरी 1 मध्ये मला पसंती 5 मिळाली, फ्रीझ करू का?\"",
                       "hi": "मिली हुई पसंद का नंबर और राउंड बताइए, जैसे: \"राउंड 1 में मुझे पसंद 5 मिली, फ़्रीज़ करूँ?\""},
    "chat.pref_missing": {"en": "Your option form has no choice #{n}.", "mr": "तुमच्या ऑप्शन फॉर्ममध्ये पर्याय #{n} नाही.",
                          "hi": "आपके ऑप्शन फ़ॉर्म में विकल्प #{n} नहीं है।"},
    "chat.open_tool": {"en": "Open the full tool for more options.", "mr": "अधिक पर्यायांसाठी पूर्ण साधन उघडा.",
                       "hi": "और विकल्पों के लिए पूरा टूल खोलें।"},
    "chip.ladies": {"en": "Try with ladies seats", "mr": "महिला जागांसह पाहा", "hi": "महिला सीटों के साथ देखें"},
    "chip.year": {"en": "Use {year} data", "mr": "{year} चा डेटा वापरा", "hi": "{year} का डेटा लें"},
    "chip.cost": {"en": "4-year cost of these colleges", "mr": "या कॉलेजांचा 4 वर्षांचा खर्च", "hi": "इन कॉलेजों का 4 साल का खर्च"},
    "chip.sim": {"en": "Simulate my CAP rounds", "mr": "माझ्या CAP फेऱ्या सिम्युलेट करा", "hi": "मेरे CAP राउंड सिम्युलेट करें"},
    "chip.inc_low": {"en": "Income up to 2.5 lakh", "mr": "उत्पन्न 2.5 लाखांपर्यंत", "hi": "आय 2.5 लाख तक"},
    "chip.inc_mid": {"en": "Income 2.5 to 8 lakh", "mr": "उत्पन्न 2.5 ते 8 लाख", "hi": "आय 2.5 से 8 लाख"},
    "chip.girl": {"en": "I am a girl", "mr": "मी मुलगी आहे", "hi": "मैं लड़की हूँ"},
})

def m(key: str, lang: str, **kw: Any) -> str:
    entry = MSG.get(key, {})
    text = entry.get(lang) or entry.get("en") or key
    try:
        return text.format(**kw)
    except (KeyError, IndexError):
        return text
