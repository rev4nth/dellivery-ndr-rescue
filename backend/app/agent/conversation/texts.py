"""Customer-facing text in the four pilot languages.

Anything that states a fact, a promise or an outcome comes from here, never from the model.
"""

from datetime import date

from app.rules.brand import DEFAULT_RULES, BrandRules

OPENER = {
    "CUSTOMER_NOT_REACHABLE": {
        "en": "Hi {name}, this is Dellivery about your {brand} order ({item}). Our courier came by but couldn't reach you. Would you like us to deliver it again? Tell me the day and time that suits you: morning, afternoon or evening.",
        "hi": "नमस्ते {name} जी, मैं Dellivery से आपके {brand} ऑर्डर ({item}) के बारे में बात कर रहा हूँ। हमारे कूरियर आए थे, लेकिन आपसे संपर्क नहीं हो पाया। क्या हम दोबारा डिलीवरी करें? कृपया दिन और समय बताइए: सुबह, दोपहर या शाम।",
        "hinglish": "Namaste {name} ji, main Dellivery se aapke {brand} order ({item}) ke baare mein baat kar raha hoon. Hamara courier aaya tha, par aapse contact nahi ho paya. Kya hum dobara delivery karein? Din aur time bata dijiye: subah, dopahar ya shaam.",
        "ta": "வணக்கம் {name}, உங்கள் {brand} ஆர்டர் ({item}) குறித்து Dellivery-இலிருந்து பேசுகிறேன். எங்கள் கூரியர் வந்தபோது உங்களைத் தொடர்பு கொள்ள முடியவில்லை. மீண்டும் டெலிவரி செய்யலாமா? உங்களுக்கு ஏற்ற நாளையும் நேரத்தையும் சொல்லுங்கள்: காலை, மதியம் அல்லது மாலை.",
    },
    "ADDRESS_ISSUE": {
        "en": "Hi {name}, this is Dellivery about your {brand} order ({item}). Our courier couldn't find your address. Please send the correct address with house number, a nearby landmark and the 6-digit pincode.",
        "hi": "नमस्ते {name} जी, मैं Dellivery से आपके {brand} ऑर्डर ({item}) के बारे में बात कर रहा हूँ। हमारे कूरियर को आपका पता नहीं मिला। कृपया सही पता भेजिए: मकान नंबर, पास का लैंडमार्क और 6 अंकों का पिनकोड।",
        "hinglish": "Namaste {name} ji, main Dellivery se aapke {brand} order ({item}) ke baare mein baat kar raha hoon. Hamare courier ko aapka address nahi mila. Please sahi address bhejiye: house number, paas ka landmark aur 6 digit ka pincode.",
        "ta": "வணக்கம் {name}, உங்கள் {brand} ஆர்டர் ({item}) குறித்து Dellivery-இலிருந்து பேசுகிறேன். எங்கள் கூரியரால் உங்கள் முகவரியைக் கண்டுபிடிக்க முடியவில்லை. சரியான முகவரியை அனுப்புங்கள்: வீட்டு எண், அருகிலுள்ள அடையாளம், 6 இலக்க பின்கோடு.",
    },
    "FUTURE_DELIVERY_REQUESTED": {
        "en": "Hi {name}, this is Dellivery about your {brand} order ({item}). You asked our courier to come another time. Which day and time suits you: morning, afternoon or evening?",
        "hi": "नमस्ते {name} जी, मैं Dellivery से आपके {brand} ऑर्डर ({item}) के बारे में बात कर रहा हूँ। आपने कूरियर को बाद में आने के लिए कहा था। कौन सा दिन और समय ठीक रहेगा: सुबह, दोपहर या शाम?",
        "hinglish": "Namaste {name} ji, main Dellivery se aapke {brand} order ({item}) ke baare mein baat kar raha hoon. Aapne courier ko baad mein aane ko kaha tha. Kaunsa din aur time theek rahega: subah, dopahar ya shaam?",
        "ta": "வணக்கம் {name}, உங்கள் {brand} ஆர்டர் ({item}) குறித்து Dellivery-இலிருந்து பேசுகிறேன். கூரியரை வேறு நேரத்தில் வரச் சொன்னீர்கள். எந்த நாள், எந்த நேரம் வசதியாக இருக்கும்: காலை, மதியம் அல்லது மாலை?",
    },
    "CUSTOMER_REFUSED": {
        "en": "Hi {name}, this is Dellivery about your {brand} order ({item}). Our courier noted that the parcel wasn't accepted. Would you still like to receive it, or should we send it back? If something went wrong, please tell me.",
        "hi": "नमस्ते {name} जी, मैं Dellivery से आपके {brand} ऑर्डर ({item}) के बारे में बात कर रहा हूँ। कूरियर ने बताया कि पार्सल नहीं लिया गया। क्या आप इसे लेना चाहेंगे, या हम इसे वापस भेज दें? कोई दिक्कत हुई हो तो बताइए।",
        "hinglish": "Namaste {name} ji, main Dellivery se aapke {brand} order ({item}) ke baare mein baat kar raha hoon. Courier ne bataya ki parcel accept nahi hua. Kya aap ise lena chahenge, ya hum wapas bhej dein? Koi dikkat hui ho to bataiye.",
        "ta": "வணக்கம் {name}, உங்கள் {brand} ஆர்டர் ({item}) குறித்து Dellivery-இலிருந்து பேசுகிறேன். பார்சல் பெறப்படவில்லை என்று கூரியர் தெரிவித்தார். நீங்கள் அதைப் பெற விரும்புகிறீர்களா, அல்லது திருப்பி அனுப்பலாமா? ஏதேனும் பிரச்சினை இருந்தால் சொல்லுங்கள்.",
    },
    "COD_NOT_READY": {
        "en": "Hi {name}, this is Dellivery about your {brand} order ({item}). The cash of ₹{amount} wasn't ready when our courier came. You can pay online instead, or tell me a day and time (morning, afternoon or evening) for us to come again. Which would you prefer?",
        "hi": "नमस्ते {name} जी, मैं Dellivery से आपके {brand} ऑर्डर ({item}) के बारे में बात कर रहा हूँ। कूरियर के आने पर ₹{amount} नकद तैयार नहीं थे। आप ऑनलाइन भुगतान कर सकते हैं, या दोबारा आने का दिन और समय (सुबह, दोपहर या शाम) बता सकते हैं। आप क्या चाहेंगे?",
        "hinglish": "Namaste {name} ji, main Dellivery se aapke {brand} order ({item}) ke baare mein baat kar raha hoon. Courier aaya tab ₹{amount} cash ready nahi tha. Aap online pay kar sakte hain, ya dobara aane ka din aur time (subah, dopahar ya shaam) bata sakte hain. Aap kya chahenge?",
        "ta": "வணக்கம் {name}, உங்கள் {brand} ஆர்டர் ({item}) குறித்து Dellivery-இலிருந்து பேசுகிறேன். கூரியர் வந்தபோது ₹{amount} பணம் தயாராக இல்லை. நீங்கள் ஆன்லைனில் செலுத்தலாம், அல்லது மீண்டும் வர நாளையும் நேரத்தையும் (காலை, மதியம், மாலை) சொல்லலாம். எது வசதி?",
    },
}
# For brands that do not offer online payment.
OPENER_CASH_ONLY = {
    "en": "Hi {name}, this is Dellivery about your {brand} order ({item}). The cash of ₹{amount} wasn't ready when our courier came. Which day and time should we come again: morning, afternoon or evening?",
    "hi": "नमस्ते {name} जी, मैं Dellivery से आपके {brand} ऑर्डर ({item}) के बारे में बात कर रहा हूँ। जब हमारे कूरियर आए, तब ₹{amount} नकद तैयार नहीं थे। हम दोबारा किस दिन और किस समय आएँ: सुबह, दोपहर या शाम?",
    "hinglish": "Namaste {name} ji, main Dellivery se aapke {brand} order ({item}) ke baare mein baat kar raha hoon. Jab hamara courier aaya, tab ₹{amount} cash ready nahi tha. Hum dobara kis din aur kis time aayein: subah, dopahar ya shaam?",
    "ta": "வணக்கம் {name}, உங்கள் {brand} ஆர்டர் ({item}) குறித்து Dellivery-இலிருந்து பேசுகிறேன். எங்கள் கூரியர் வந்தபோது ₹{amount} பணம் தயாராக இல்லை. மீண்டும் எந்த நாள், எந்த நேரம் வரலாம்: காலை, மதியம் அல்லது மாலை?",
}
# Used when the TMS does not know the customer's language.
LANGUAGE_HINTS = {
    "hi": "आप हिंदी में भी जवाब दे सकते हैं.",
    "ta": "நீங்கள் தமிழிலும் பதிலளிக்கலாம்.",
}
# A brand's tone changes the greeting and the last line, never the facts in between.
GREETING = {
    "standard": {
        "en": "Hi {name},",
        "hi": "नमस्ते {name} जी,",
        "hinglish": "Namaste {name} ji,",
        "ta": "வணக்கம் {name},",
    },
    "friendly": {
        "en": "Hey {name},",
        "hi": "हैलो {name} जी,",
        "hinglish": "Hello {name} ji,",
        "ta": "ஹலோ {name},",
    },
    "formal": {
        "en": "Dear {name},",
        "hi": "आदरणीय {name} जी,",
        "hinglish": "Respected {name} ji,",
        "ta": "மதிப்பிற்குரிய {name},",
    },
}
SIGN_OFF = {
    "friendly": {
        "en": "Happy to help!",
        "hi": "आपकी मदद करके खुशी हुई!",
        "hinglish": "Aapki help karke khushi hui!",
        "ta": "உதவியதில் மகிழ்ச்சி!",
    },
    "formal": {
        "en": "Thank you for your cooperation.",
        "hi": "आपके सहयोग के लिए धन्यवाद।",
        "hinglish": "Aapke sahyog ke liye dhanyavaad.",
        "ta": "உங்கள் ஒத்துழைப்புக்கு நன்றி.",
    },
}
# Used in place of "ask_help" when a brand has switched some actions off.
HELP_WITH = {
    "reattempt": {
        "en": "a new delivery day",
        "hi": "नया डिलीवरी दिन",
        "hinglish": "naya delivery din",
        "ta": "புதிய டெலிவரி நாள்",
    },
    "address_update": {
        "en": "a corrected address",
        "hi": "पता सुधारना",
        "hinglish": "address theek karna",
        "ta": "முகவரி திருத்தம்",
    },
    "prepaid": {
        "en": "online payment",
        "hi": "ऑनलाइन पेमेंट",
        "hinglish": "online payment",
        "ta": "ஆன்லைன் கட்டணம்",
    },
    "rto": {
        "en": "sending the parcel back",
        "hi": "पार्सल वापस भेजना",
        "hinglish": "parcel wapas bhejna",
        "ta": "பார்சலைத் திருப்பி அனுப்புதல்",
    },
}

T: dict[str, dict[str, str]] = {
    "ask_day_slot": {
        "en": "Which day and time should we come? We have {options}, in the morning, afternoon or evening.",
        "hi": "हम किस दिन और किस समय आएँ? उपलब्ध दिन: {options}। समय: सुबह, दोपहर या शाम।",
        "hinglish": "Hum kis din aur kis time aayein? Available din: {options}. Time: subah, dopahar ya shaam.",
        "ta": "எந்த நாள், எந்த நேரம் வரலாம்? கிடைக்கும் நாட்கள்: {options}. நேரம்: காலை, மதியம் அல்லது மாலை.",
    },
    "ask_slot": {
        "en": "Sure, {day}. Would you prefer morning, afternoon or evening?",
        "hi": "ठीक है, {day}। सुबह, दोपहर या शाम, कौन सा समय ठीक रहेगा?",
        "hinglish": "Theek hai, {day}. Subah, dopahar ya shaam, kaunsa time theek rahega?",
        "ta": "சரி, {day}. காலை, மதியம், மாலை, எந்த நேரம் வசதி?",
    },
    "ask_day": {
        "en": "Sure, {slot} works. Which day? We have {options}.",
        "hi": "ठीक है, {slot} का समय। कौन सा दिन? उपलब्ध दिन: {options}।",
        "hinglish": "Theek hai, {slot} ka time. Kaunsa din? Available din: {options}.",
        "ta": "சரி, {slot} நேரம். எந்த நாள்? கிடைக்கும் நாட்கள்: {options}.",
    },
    "bad_sunday": {
        "en": "Sorry, {day} is not possible because we don't deliver on Sundays. We can come on {options}. Which day suits you?",
        "hi": "माफ़ कीजिए, {day} को डिलीवरी नहीं हो सकती क्योंकि रविवार को हम डिलीवरी नहीं करते। हम {options} को आ सकते हैं। कौन सा दिन ठीक रहेगा?",
        "hinglish": "Sorry, {day} ko delivery nahi ho sakti kyunki Sunday ko hum deliver nahi karte. Hum {options} ko aa sakte hain. Kaunsa din theek rahega?",
        "ta": "மன்னிக்கவும், ஞாயிற்றுக்கிழமைகளில் டெலிவரி இல்லை, அதனால் {day} வர முடியாது. {options} ஆகிய நாட்களில் வரலாம். எந்த நாள் வசதி?",
    },
    "bad_too_far": {
        "en": "Sorry, we can only book up to 3 days ahead. We can come on {options}. Which day suits you?",
        "hi": "माफ़ कीजिए, हम सिर्फ़ अगले 3 दिनों तक की ही डिलीवरी तय कर सकते हैं। हम {options} को आ सकते हैं। कौन सा दिन ठीक रहेगा?",
        "hinglish": "Sorry, hum sirf agle 3 din tak ki delivery set kar sakte hain. Hum {options} ko aa sakte hain. Kaunsa din theek rahega?",
        "ta": "மன்னிக்கவும், அடுத்த 3 நாட்களுக்குள் மட்டுமே பதிவு செய்ய முடியும். {options} ஆகிய நாட்களில் வரலாம். எந்த நாள் வசதி?",
    },
    "bad_past": {
        "en": "That day has already passed. We can come on {options}. Which day suits you?",
        "hi": "वह दिन निकल चुका है। हम {options} को आ सकते हैं। कौन सा दिन ठीक रहेगा?",
        "hinglish": "Woh din nikal chuka hai. Hum {options} ko aa sakte hain. Kaunsa din theek rahega?",
        "ta": "அந்த நாள் கடந்துவிட்டது. {options} ஆகிய நாட்களில் வரலாம். எந்த நாள் வசதி?",
    },
    "bad_slot_over": {
        "en": "That time has already passed for today. Please pick a later time today or another day: {options}.",
        "hi": "आज के लिए वह समय निकल चुका है। कृपया आज का बाद का समय या कोई और दिन चुनिए: {options}।",
        "hinglish": "Aaj ke liye woh time nikal chuka hai. Please aaj ka baad ka time ya koi aur din chuniye: {options}.",
        "ta": "இன்றைக்கு அந்த நேரம் கடந்துவிட்டது. இன்று பின்னர் ஒரு நேரம் அல்லது வேறு நாளைத் தேர்ந்தெடுங்கள்: {options}.",
    },
    "ask_line1": {
        "en": "Please send your house or flat number with the building and street name.",
        "hi": "कृपया मकान या फ्लैट नंबर, बिल्डिंग और गली का नाम भेजिए।",
        "hinglish": "Please apna house ya flat number, building aur gali ka naam bhejiye.",
        "ta": "உங்கள் வீட்டு எண் அல்லது பிளாட் எண், கட்டிடம், தெரு பெயரை அனுப்புங்கள்.",
    },
    "ask_landmark": {
        "en": "Thanks. What is a well-known landmark near your home?",
        "hi": "धन्यवाद। आपके घर के पास कोई जाना-माना लैंडमार्क क्या है?",
        "hinglish": "Thank you. Aapke ghar ke paas koi jaana-maana landmark kya hai?",
        "ta": "நன்றி. உங்கள் வீட்டுக்கு அருகில் உள்ள தெரிந்த அடையாளம் எது?",
    },
    "ask_pincode": {
        "en": "Thanks. What is the 6-digit pincode?",
        "hi": "धन्यवाद। 6 अंकों का पिनकोड क्या है?",
        "hinglish": "Thank you. 6 digit ka pincode kya hai?",
        "ta": "நன்றி. 6 இலக்க பின்கோடு என்ன?",
    },
    "ask_address": {
        "en": "Please send the correct address with house number, a nearby landmark and the 6-digit pincode.",
        "hi": "कृपया सही पता भेजिए: मकान नंबर, पास का लैंडमार्क और 6 अंकों का पिनकोड।",
        "hinglish": "Please sahi address bhejiye: house number, paas ka landmark aur 6 digit ka pincode.",
        "ta": "சரியான முகவரியை அனுப்புங்கள்: வீட்டு எண், அருகிலுள்ள அடையாளம், 6 இலக்க பின்கோடு.",
    },
    "pin_invalid": {
        "en": "The pincode {pin} doesn't look right. A pincode has 6 digits. Could you check it and send it again?",
        "hi": "पिनकोड {pin} सही नहीं लग रहा। पिनकोड 6 अंकों का होता है। कृपया जाँचकर दोबारा भेजिए।",
        "hinglish": "Pincode {pin} sahi nahi lag raha. Pincode 6 digit ka hota hai. Please check karke dobara bhejiye.",
        "ta": "{pin} என்ற பின்கோடு சரியாகத் தெரியவில்லை. பின்கோடு 6 இலக்கங்கள் கொண்டது. சரிபார்த்து மீண்டும் அனுப்புங்கள்.",
    },
    "pin_unserviceable": {
        "en": "Sorry, we don't deliver to pincode {pin}. Please check it, or send another address where we can deliver.",
        "hi": "माफ़ कीजिए, हम पिनकोड {pin} पर डिलीवरी नहीं करते। कृपया इसे जाँचिए, या कोई दूसरा पता भेजिए।",
        "hinglish": "Sorry, hum pincode {pin} par delivery nahi karte. Please ise check kijiye, ya koi doosra address bhejiye.",
        "ta": "மன்னிக்கவும், {pin} பின்கோடுக்கு நாங்கள் டெலிவரி செய்வதில்லை. சரிபார்க்கவும், அல்லது வேறு முகவரியை அனுப்புங்கள்.",
    },
    "confirm_one": {
        "en": "Just to confirm: {what}. Is that correct? Reply Yes or No.",
        "hi": "पुष्टि के लिए: {what}। क्या यह सही है? हाँ या नहीं में जवाब दीजिए।",
        "hinglish": "Confirm karne ke liye: {what}. Kya yeh sahi hai? Haan ya nahi mein jawab dijiye.",
        "ta": "உறுதிப்படுத்த: {what}. இது சரியா? ஆம் அல்லது இல்லை என்று பதிலளியுங்கள்.",
    },
    "what_reattempt": {
        "en": "deliver on {day}, in the {slot}",
        "hi": "{day} को {slot} में डिलीवरी",
        "hinglish": "{day} ko {slot} mein delivery",
        "ta": "{day}, {slot} நேரத்தில் டெலிவரி",
    },
    "what_address_update": {
        "en": "change the address to {line1}, near {landmark}, {city} {pincode}",
        "hi": "नया पता {line1}, {landmark} के पास, {city} {pincode}",
        "hinglish": "naya address {line1}, {landmark} ke paas, {city} {pincode}",
        "ta": "புதிய முகவரி {line1}, {landmark} அருகில், {city} {pincode}",
    },
    "what_prepaid": {
        "en": "switch from cash to online payment and send you the payment link for ₹{amount}",
        "hi": "नकद की जगह ऑनलाइन भुगतान, और ₹{amount} का पेमेंट लिंक भेजना",
        "hinglish": "cash ki jagah online payment, aur ₹{amount} ka payment link bhejna",
        "ta": "பணத்திற்குப் பதிலாக ஆன்லைன் கட்டணம், ₹{amount}-க்கான பேமெண்ட் லிங்க் அனுப்புதல்",
    },
    "confirm_rto": {
        "en": "I understand. Shall I cancel this delivery and send the parcel back to {brand}? Reply Yes to confirm. If you'd rather receive it, just tell me a day and time.",
        "hi": "मैं समझ गया। क्या मैं यह डिलीवरी रद्द करके पार्सल {brand} को वापस भेज दूँ? पुष्टि के लिए हाँ लिखिए। अगर आप इसे लेना चाहें, तो दिन और समय बताइए।",
        "hinglish": "Samajh gaya. Kya main yeh delivery cancel karke parcel {brand} ko wapas bhej doon? Confirm karne ke liye haan likhiye. Agar aap ise lena chahein, to din aur time bata dijiye.",
        "ta": "புரிகிறது. இந்த டெலிவரியை ரத்து செய்து பார்சலை {brand}-க்குத் திருப்பி அனுப்பலாமா? உறுதிப்படுத்த ஆம் என்று பதிலளியுங்கள். நீங்கள் பெற விரும்பினால், நாளையும் நேரத்தையும் சொல்லுங்கள்.",
    },
    "confirm_rto_not_ordered": {
        "en": "I understand, you didn't place this order. Sometimes a family member orders. Shall I cancel it and send the parcel back to {brand}? Reply Yes to confirm.",
        "hi": "मैं समझ गया, यह ऑर्डर आपने नहीं किया। कभी-कभी परिवार का कोई सदस्य ऑर्डर कर देता है। क्या मैं इसे रद्द करके पार्सल {brand} को वापस भेज दूँ? पुष्टि के लिए हाँ लिखिए।",
        "hinglish": "Samajh gaya, yeh order aapne nahi kiya. Kabhi kabhi family mein koi order kar deta hai. Kya main ise cancel karke parcel {brand} ko wapas bhej doon? Confirm karne ke liye haan likhiye.",
        "ta": "புரிகிறது, இந்த ஆர்டரை நீங்கள் செய்யவில்லை. சில நேரம் குடும்பத்தினர் ஆர்டர் செய்திருக்கலாம். இதை ரத்து செய்து பார்சலை {brand}-க்குத் திருப்பி அனுப்பலாமா? உறுதிப்படுத்த ஆம் என்று பதிலளியுங்கள்.",
    },
    "done_reattempt": {
        "en": "Done! Your delivery is booked for {day}, in the {slot}. Please keep your phone reachable.",
        "hi": "हो गया! आपकी डिलीवरी {day} को {slot} में तय हो गई है। कृपया अपना फ़ोन चालू रखिए।",
        "hinglish": "Ho gaya! Aapki delivery {day} ko {slot} mein book ho gayi hai. Please apna phone on rakhiye.",
        "ta": "முடிந்தது! உங்கள் டெலிவரி {day}, {slot} நேரத்தில் பதிவு செய்யப்பட்டது. உங்கள் போனை ஆன் செய்து வைத்திருங்கள்.",
    },
    "done_address_update": {
        "en": "Your address has been updated.",
        "hi": "आपका पता अपडेट हो गया है।",
        "hinglish": "Aapka address update ho gaya hai.",
        "ta": "உங்கள் முகவரி புதுப்பிக்கப்பட்டது.",
    },
    "done_prepaid": {
        "en": "Here is your payment link for ₹{amount}: {link}\nOnce you pay, you won't need cash at delivery.",
        "hi": "₹{amount} के लिए आपका पेमेंट लिंक: {link}\nभुगतान के बाद डिलीवरी पर नकद देने की ज़रूरत नहीं होगी।",
        "hinglish": "₹{amount} ke liye aapka payment link: {link}\nPayment ke baad delivery par cash dene ki zaroorat nahi hogi.",
        "ta": "₹{amount}-க்கான உங்கள் பேமெண்ட் லிங்க்: {link}\nசெலுத்திய பிறகு டெலிவரியின்போது பணம் தர வேண்டியதில்லை.",
    },
    "done_rto": {
        "en": "Done. This delivery is cancelled and the parcel will go back to {brand}. You don't need to do anything else. Thank you.",
        "hi": "हो गया। यह डिलीवरी रद्द कर दी गई है और पार्सल {brand} को वापस जाएगा। आपको और कुछ नहीं करना है। धन्यवाद।",
        "hinglish": "Ho gaya. Yeh delivery cancel kar di gayi hai aur parcel {brand} ko wapas jaayega. Aapko aur kuch nahi karna hai. Dhanyavaad.",
        "ta": "முடிந்தது. இந்த டெலிவரி ரத்து செய்யப்பட்டது, பார்சல் {brand}-க்குத் திரும்பும். நீங்கள் வேறு எதுவும் செய்ய வேண்டியதில்லை. நன்றி.",
    },
    "done_opt_out": {
        "en": "You've been opted out. We won't message you again.",
        "hi": "आपके लिए मैसेज बंद कर दिए गए हैं। अब हम आपको मैसेज नहीं करेंगे।",
        "hinglish": "Aapke liye messages band kar diye gaye hain. Ab hum aapko message nahi karenge.",
        "ta": "உங்களுக்கான செய்திகள் நிறுத்தப்பட்டன. இனி உங்களுக்கு செய்தி அனுப்ப மாட்டோம்.",
    },
    "offer_slot": {
        "en": "When should we deliver? Tell me a day ({options}) and morning, afternoon or evening.",
        "hi": "हम कब डिलीवरी करें? दिन ({options}) और समय बताइए: सुबह, दोपहर या शाम।",
        "hinglish": "Hum kab deliver karein? Din ({options}) aur time bata dijiye: subah, dopahar ya shaam.",
        "ta": "எப்போது டெலிவரி செய்யலாம்? நாளையும் ({options}) நேரத்தையும் சொல்லுங்கள்: காலை, மதியம் அல்லது மாலை.",
    },
    "ask_change": {
        "en": "No problem. What would you like to change?",
        "hi": "कोई बात नहीं। आप क्या बदलना चाहेंगे?",
        "hinglish": "Koi baat nahi. Aap kya change karna chahenge?",
        "ta": "பரவாயில்லை. எதை மாற்ற வேண்டும்?",
    },
    "ask_help": {
        "en": "I can arrange a new delivery day, correct your address, switch you to online payment, or send the parcel back. What would you like?",
        "hi": "मैं डिलीवरी का नया दिन तय कर सकता हूँ, पता सुधार सकता हूँ, ऑनलाइन भुगतान करवा सकता हूँ, या पार्सल वापस भेज सकता हूँ। आप क्या चाहेंगे?",
        "hinglish": "Main delivery ka naya din set kar sakta hoon, address theek kar sakta hoon, online payment karwa sakta hoon, ya parcel wapas bhej sakta hoon. Aap kya chahenge?",
        "ta": "புதிய டெலிவரி நாள், முகவரி திருத்தம், ஆன்லைன் கட்டணம், அல்லது பார்சலைத் திருப்பி அனுப்புதல், இவற்றில் உதவ முடியும். என்ன வேண்டும்?",
    },
    "unclear": {
        "en": "Sorry, I didn't quite get that.",
        "hi": "माफ़ कीजिए, मैं ठीक से समझ नहीं पाया।",
        "hinglish": "Sorry, main theek se samajh nahi paaya.",
        "ta": "மன்னிக்கவும், எனக்குச் சரியாகப் புரியவில்லை.",
    },
    "redirect": {
        "en": "I can only help with your {brand} delivery.",
        "hi": "मैं सिर्फ़ आपकी {brand} डिलीवरी में मदद कर सकता हूँ।",
        "hinglish": "Main sirf aapki {brand} delivery mein madad kar sakta hoon.",
        "ta": "உங்கள் {brand} டெலிவரி குறித்து மட்டுமே என்னால் உதவ முடியும்.",
    },
    "no_promise": {
        "en": "I'm sorry, I can't change the price or offer any money back. I can deliver your order again, or send it back if you don't want it. Which would you prefer?",
        "hi": "माफ़ कीजिए, मैं कीमत नहीं बदल सकता और पैसे से जुड़ा कोई वादा नहीं कर सकता। मैं ऑर्डर दोबारा डिलीवर करवा सकता हूँ, या आप न चाहें तो वापस भेज सकता हूँ। आप क्या चाहेंगे?",
        "hinglish": "Sorry, main price change nahi kar sakta aur paise se juda koi vaada nahi kar sakta. Main order dobara deliver karwa sakta hoon, ya aap na chahein to wapas bhej sakta hoon. Aap kya chahenge?",
        "ta": "மன்னிக்கவும், விலையை மாற்றவோ பணம் தொடர்பாக உறுதியளிக்கவோ என்னால் முடியாது. ஆர்டரை மீண்டும் டெலிவரி செய்யலாம், வேண்டாம் என்றால் திருப்பி அனுப்பலாம். எது வேண்டும்?",
    },
    "no_promise_returning": {
        "en": "I'm sorry, I can't change the price or offer any money back, and this parcel is already going back to {brand}. If you'd still like to receive it, or want to talk to a person, tell me and I'll pass it to our operations team.",
        "hi": "माफ़ कीजिए, मैं कीमत नहीं बदल सकता और पैसे से जुड़ा कोई वादा नहीं कर सकता। यह पार्सल अब {brand} को वापस जा रहा है। अगर आप इसे फिर भी लेना चाहते हैं या किसी व्यक्ति से बात करना चाहते हैं, तो बताइए, मैं हमारी ऑपरेशन्स टीम को बता दूँगा।",
        "hinglish": "Sorry, main price change nahi kar sakta aur paise se juda koi vaada nahi kar sakta. Yeh parcel ab {brand} ko wapas ja raha hai. Agar aap ise phir bhi lena chahte hain ya kisi insaan se baat karni hai, to bataiye, main hamari operations team ko bata dunga.",
        "ta": "மன்னிக்கவும், விலையை மாற்றவோ பணம் தொடர்பாக உறுதியளிக்கவோ என்னால் முடியாது. இந்த பார்சல் ஏற்கனவே {brand}-க்குத் திரும்பிச் செல்கிறது. இதைப் பெற விரும்பினால் அல்லது ஒருவரிடம் பேச விரும்பினால் சொல்லுங்கள், எங்கள் செயல்பாட்டுக் குழுவிடம் தெரிவிக்கிறேன்.",
    },
    "no_promise_booked": {
        "en": "I'm sorry, I can't change the price or offer any money back. Your delivery stays booked. If you'd like another day, or want to talk to a person, just tell me.",
        "hi": "माफ़ कीजिए, मैं कीमत नहीं बदल सकता और पैसे से जुड़ा कोई वादा नहीं कर सकता। आपकी डिलीवरी तय है। अगर दिन बदलना हो या किसी व्यक्ति से बात करनी हो, तो बताइए।",
        "hinglish": "Sorry, main price change nahi kar sakta aur paise se juda koi vaada nahi kar sakta. Aapki delivery book hai. Agar din badalna ho ya kisi insaan se baat karni ho, to bataiye.",
        "ta": "மன்னிக்கவும், விலையை மாற்றவோ பணம் தொடர்பாக உறுதியளிக்கவோ என்னால் முடியாது. உங்கள் டெலிவரி பதிவு அப்படியே உள்ளது. நாளை மாற்ற அல்லது ஒருவரிடம் பேச விரும்பினால் சொல்லுங்கள்.",
    },
    "question_for_team": {
        "en": 'I don\'t have a sure answer to that. Reply "agent" and our operations team will check it for you.',
        "hi": 'इसका पक्का जवाब मेरे पास नहीं है। "agent" लिखिए, हमारी ऑपरेशंस टीम आपके लिए पता करेगी।',
        "hinglish": 'Iska pakka jawab mere paas nahi hai. "agent" likhiye, hamari operations team aapke liye check karegi.',
        "ta": 'இதற்கான உறுதியான பதில் என்னிடம் இல்லை. "agent" என்று பதிலளியுங்கள், எங்கள் செயல்பாட்டுக் குழு உங்களுக்காகப் பார்க்கும்.',
    },
    "how_payment": {
        "en": "If you choose online payment, I send you a payment link for ₹{amount}, the same amount as now. You pay once through the link, and the courier collects no cash. Shall I switch this order to online payment? Reply Yes or No.",
        "hi": "अगर आप ऑनलाइन पेमेंट चुनते हैं, तो मैं आपको ₹{amount} का पेमेंट लिंक भेजूँगा, रकम वही रहेगी। आप लिंक से एक ही बार भुगतान करेंगे और कूरियर नकद नहीं लेगा। क्या मैं इस ऑर्डर को ऑनलाइन पेमेंट में बदल दूँ? हाँ या नहीं में जवाब दीजिए।",
        "hinglish": "Agar aap online payment chunte hain, to main aapko ₹{amount} ka payment link bhejunga, amount wahi rahega. Aap link se ek hi baar pay karenge aur courier cash nahi lega. Kya main is order ko online payment mein badal doon? Haan ya nahi mein jawab dijiye.",
        "ta": "ஆன்லைன் கட்டணத்தைத் தேர்ந்தெடுத்தால், அதே தொகையான ₹{amount}-க்கு கட்டண இணைப்பை அனுப்புகிறேன். இணைப்பு மூலம் ஒரு முறை மட்டும் செலுத்தினால் போதும், கூரியர் பணம் வாங்க மாட்டார். இந்த ஆர்டரை ஆன்லைன் கட்டணத்துக்கு மாற்றட்டுமா? ஆம் அல்லது இல்லை என்று பதிலளியுங்கள்.",
    },
    "no_extras": {
        "en": "Sorry, I can only help with the delivery, so I can't add anything to this parcel.",
        "hi": "माफ़ कीजिए, मैं सिर्फ़ डिलीवरी में मदद कर सकता हूँ, इसलिए इस पार्सल में कुछ जोड़ नहीं सकता।",
        "hinglish": "Sorry, main sirf delivery mein help kar sakta hoon, isliye is parcel mein kuch add nahi kar sakta.",
        "ta": "மன்னிக்கவும், டெலிவரிக்கு மட்டுமே என்னால் உதவ முடியும், எனவே இந்தப் பார்சலில் எதையும் சேர்க்க முடியாது.",
    },
    "still_booked": {
        "en": "Your delivery stays booked. If you'd like another day, just tell me.",
        "hi": "आपकी डिलीवरी तय है। अगर दिन बदलना हो, तो बताइए।",
        "hinglish": "Aapki delivery book hai. Agar din badalna ho, to bataiye.",
        "ta": "உங்கள் டெலிவரி பதிவு அப்படியே உள்ளது. நாளை மாற்ற விரும்பினால் சொல்லுங்கள்.",
    },
    "returning": {
        "en": "This delivery is cancelled and the parcel is going back to {brand}. If you'd still like to receive it, tell me and I'll ask our operations team.",
        "hi": "यह डिलीवरी रद्द हो चुकी है और पार्सल {brand} को वापस जा रहा है। अगर आप इसे फिर भी लेना चाहते हैं, तो बताइए, मैं हमारी ऑपरेशन्स टीम से पूछूँगा।",
        "hinglish": "Yeh delivery cancel ho chuki hai aur parcel {brand} ko wapas ja raha hai. Agar aap ise phir bhi lena chahte hain, to bataiye, main hamari operations team se poochunga.",
        "ta": "இந்த டெலிவரி ரத்து செய்யப்பட்டது, பார்சல் {brand}-க்குத் திரும்பிச் செல்கிறது. இதைப் பெற விரும்பினால் சொல்லுங்கள், எங்கள் செயல்பாட்டுக் குழுவிடம் கேட்கிறேன்.",
    },
    "close_politely": {
        "en": "I'm sorry for the trouble. I'll stop here. If you need help with this delivery, reply \"agent\" and our operations team will contact you.",
        "hi": 'असुविधा के लिए खेद है। मैं यहीं रुकता हूँ। इस डिलीवरी में मदद चाहिए हो तो "एजेंट" लिखिए, हमारी ऑपरेशंस टीम आपसे संपर्क करेगी।',
        "hinglish": 'Takleef ke liye maafi chahta hoon. Main yahin rukta hoon. Is delivery mein madad chahiye ho to "agent" likhiye, hamari operations team aapse contact karegi.',
        "ta": 'சிரமத்திற்கு வருந்துகிறோம். இத்துடன் நிறுத்திக்கொள்கிறேன். இந்த டெலிவரியில் உதவி தேவைப்பட்டால் "agent" என்று பதிலளியுங்கள், எங்கள் செயல்பாட்டுக் குழு உங்களைத் தொடர்பு கொள்ளும்.',
    },
    "handoff": {
        "en": "I've passed this to our operations team. They will get back to you here.",
        "hi": "मैंने यह बात हमारी ऑपरेशंस टीम को भेज दी है। वे आपसे यहीं संपर्क करेंगे।",
        "hinglish": "Maine yeh hamari operations team ko bhej diya hai. Woh aapse yahin contact karenge.",
        "ta": "இதை எங்கள் செயல்பாட்டுக் குழுவிடம் தெரிவித்துள்ளேன். அவர்கள் இங்கேயே உங்களைத் தொடர்பு கொள்வார்கள்.",
    },
    "tms_unknown": {
        "en": "Our system is slow right now, so I can't confirm this yet. I've noted your request and our operations team will check it.",
        "hi": "अभी हमारा सिस्टम धीमा है, इसलिए मैं इसकी पुष्टि नहीं कर पा रहा हूँ। मैंने आपका अनुरोध नोट कर लिया है और हमारी ऑपरेशंस टीम इसे देखेगी।",
        "hinglish": "Abhi hamara system slow hai, isliye main ise confirm nahi kar pa raha. Maine aapki request note kar li hai aur hamari operations team ise check karegi.",
        "ta": "எங்கள் சிஸ்டம் இப்போது மெதுவாக உள்ளது, அதனால் இதை இன்னும் உறுதிப்படுத்த முடியவில்லை. உங்கள் கோரிக்கையைக் குறித்துக்கொண்டேன், எங்கள் செயல்பாட்டுக் குழு சரிபார்க்கும்.",
    },
    "after_done": {
        "en": "Thank you! If anything changes, just message me here.",
        "hi": "धन्यवाद! कुछ बदलना हो तो यहीं मैसेज कीजिए।",
        "hinglish": "Dhanyavaad! Kuch change karna ho to yahin message kar dijiye.",
        "ta": "நன்றி! ஏதேனும் மாற்றம் இருந்தால் இங்கேயே செய்தி அனுப்புங்கள்.",
    },
    "help_with": {
        "en": "I can help with: {what}. What would you like?",
        "hi": "मैं इनमें मदद कर सकता हूँ: {what}। आप क्या चाहेंगे?",
        "hinglish": "Main inmein help kar sakta hoon: {what}. Aap kya chahenge?",
        "ta": "இவற்றில் நான் உதவ முடியும்: {what}. உங்களுக்கு எது வேண்டும்?",
    },
    "prepaid_off": {
        "en": "Online payment isn't available for this order, so please keep ₹{amount} in cash ready.",
        "hi": "इस ऑर्डर के लिए ऑनलाइन पेमेंट उपलब्ध नहीं है, इसलिए कृपया ₹{amount} नकद तैयार रखिए।",
        "hinglish": "Is order ke liye online payment available nahi hai, isliye please ₹{amount} cash ready rakhiye.",
        "ta": "இந்த ஆர்டருக்கு ஆன்லைன் கட்டணம் இல்லை, எனவே ₹{amount} பணத்தைத் தயாராக வைத்திருங்கள்.",
    },
    "call_greeting": {
        "en": "Hello, this is Dellivery calling about your {brand} order.",
        "hi": "नमस्ते, मैं Dellivery से आपके {brand} ऑर्डर के बारे में कॉल कर रहा हूँ।",
        "hinglish": "Namaste, main Dellivery se aapke {brand} order ke baare mein call kar raha hoon.",
        "ta": "வணக்கம், உங்கள் {brand} ஆர்டர் குறித்து Dellivery-இலிருந்து அழைக்கிறேன்.",
    },
    "call_anything_else": {
        "en": "Is there anything else I can help you with?",
        "hi": "क्या मैं आपकी और कोई मदद कर सकता हूँ?",
        "hinglish": "Kya main aapki aur koi help kar sakta hoon?",
        "ta": "வேறு ஏதாவது உதவி வேண்டுமா?",
    },
    "call_go_ahead": {
        "en": "Sure, what can I do for you?",
        "hi": "जी, बताइए, मैं क्या कर सकता हूँ?",
        "hinglish": "Ji, bataiye, main kya kar sakta hoon?",
        "ta": "சரி, சொல்லுங்கள், நான் என்ன செய்யட்டும்?",
    },
    "call_goodbye": {
        "en": "Thank you for your time. Goodbye!",
        "hi": "आपके समय के लिए धन्यवाद। नमस्ते!",
        "hinglish": "Aapke time ke liye dhanyavaad. Namaste!",
        "ta": "உங்கள் நேரத்திற்கு நன்றி. வணக்கம்!",
    },
    "call_goodbye_open": {
        "en": "No problem. Nothing has been changed. You can answer in this chat any time. Goodbye!",
        "hi": "कोई बात नहीं। कुछ भी बदला नहीं गया है। आप इसी चैट में कभी भी जवाब दे सकते हैं। नमस्ते!",
        "hinglish": "Koi baat nahi. Kuch bhi change nahi hua hai. Aap isi chat mein kabhi bhi jawab de sakte hain. Namaste!",
        "ta": "பரவாயில்லை. எதுவும் மாற்றப்படவில்லை. இந்த சாட்டில் எப்போது வேண்டுமானாலும் பதிலளிக்கலாம். வணக்கம்!",
    },
    "call_still_there": {
        "en": "Hello, are you still there?",
        "hi": "हेलो, क्या आप सुन रहे हैं?",
        "hinglish": "Hello, kya aap sun rahe hain?",
        "ta": "ஹலோ, நீங்கள் இருக்கிறீர்களா?",
    },
    "call_no_answer": {
        "en": "I can't hear you, so I'll end the call now. You can answer in this chat any time. Goodbye!",
        "hi": "मुझे आपकी आवाज़ नहीं आ रही, इसलिए मैं कॉल समाप्त कर रहा हूँ। आप इसी चैट में कभी भी जवाब दे सकते हैं। नमस्ते!",
        "hinglish": "Mujhe aapki awaaz nahi aa rahi, isliye main call end kar raha hoon. Aap isi chat mein kabhi bhi jawab de sakte hain. Namaste!",
        "ta": "உங்கள் குரல் கேட்கவில்லை, எனவே அழைப்பை முடிக்கிறேன். இந்த சாட்டில் எப்போது வேண்டுமானாலும் பதிலளிக்கலாம். வணக்கம்!",
    },
    "call_person": {
        "en": "A person from Dellivery will answer you in this chat. Goodbye!",
        "hi": "Dellivery की टीम से कोई आपको इसी चैट में जवाब देगा। नमस्ते!",
        "hinglish": "Dellivery ki team se koi aapko isi chat mein jawab dega. Namaste!",
        "ta": "Dellivery குழுவில் ஒருவர் இந்த சாட்டில் உங்களுக்குப் பதிலளிப்பார். வணக்கம்!",
    },
    "call_check_screen": {
        "en": "Please check the details on your screen. Are they correct?",
        "hi": "कृपया स्क्रीन पर दी गई जानकारी देखिए। क्या यह सही है?",
        "hinglish": "Please screen par di gayi details dekhiye. Kya yeh sahi hain?",
        "ta": "திரையில் உள்ள விவரங்களைப் பாருங்கள். அவை சரியா?",
    },
    "call_type_address": {
        "en": "Please type the address on your screen instead of saying it.",
        "hi": "कृपया पता बोलने के बजाय स्क्रीन पर टाइप कीजिए।",
        "hinglish": "Please address bolne ke bajaye screen par type kijiye.",
        "ta": "முகவரியைச் சொல்லாமல் திரையில் தட்டச்சு செய்யுங்கள்.",
    },
    "reminder": {
        "en": "Hi {name}, a quick reminder about your {brand} parcel. Would you like us to deliver it again? Reply with a day and time, and I'll arrange it.",
        "hi": "नमस्ते {name} जी, आपके {brand} पार्सल के बारे में याद दिलाना था। क्या हम इसे दोबारा डिलीवर करें? दिन और समय बता दीजिए, मैं व्यवस्था कर दूँगा।",
        "hinglish": "Namaste {name} ji, aapke {brand} parcel ke baare mein yaad dilana tha. Kya hum ise dobara deliver karein? Din aur time bata dijiye, main arrange kar doonga.",
        "ta": "வணக்கம் {name}, உங்கள் {brand} பார்சல் குறித்த நினைவூட்டல். மீண்டும் டெலிவரி செய்யலாமா? நாளையும் நேரத்தையும் சொல்லுங்கள், ஏற்பாடு செய்கிறேன்.",
    },
}

SLOT_NAMES = {
    "en": {"morning": "morning", "afternoon": "afternoon", "evening": "evening"},
    "hi": {"morning": "सुबह", "afternoon": "दोपहर", "evening": "शाम"},
    "hinglish": {"morning": "subah", "afternoon": "dopahar", "evening": "shaam"},
    "ta": {"morning": "காலை", "afternoon": "மதியம்", "evening": "மாலை"},
}
_DAYS = {
    "en": "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split(),
    "hi": "सोमवार मंगलवार बुधवार गुरुवार शुक्रवार शनिवार रविवार".split(),
    "ta": "திங்கள் செவ்வாய் புதன் வியாழன் வெள்ளி சனி ஞாயிறு".split(),
}
_MONTHS = {
    "en": "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(),
    "hi": "जनवरी फ़रवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split(),
    "ta": "ஜனவரி பிப்ரவரி மார்ச் ஏப்ரல் மே ஜூன் ஜூலை ஆகஸ்ட் செப்டம்பர் அக்டோபர் நவம்பர் டிசம்பர்".split(),
}


def lang(code: str) -> str:
    return code if code in SLOT_NAMES else "en"


def day_name(day: date, language: str) -> str:
    key = language if language in _DAYS else "en"
    return f"{_DAYS[key][day.weekday()]} {day.day} {_MONTHS[key][day.month - 1]}"


def slot_name(slot: str, language: str) -> str:
    return SLOT_NAMES[lang(language)][slot]


def say(key: str, language: str, **values: object) -> str:
    return T[key][lang(language)].format(**values)


def greet(text: str, language: str, tone: str, name: str) -> str:
    """Swap the greeting at the start of a message for the one in the brand's tone."""
    usual = GREETING["standard"][lang(language)].format(name=name)
    if tone not in GREETING or not text.startswith(usual):
        return text
    return GREETING[tone][lang(language)].format(name=name) + text.removeprefix(usual)


def sign_off(tone: str, language: str) -> str:
    return SIGN_OFF.get(tone, {}).get(lang(language), "")


def help_text(actions: tuple[str, ...], language: str) -> str:
    if len(actions) == len(HELP_WITH):
        return say("ask_help", language)
    what = ", ".join(HELP_WITH[action][lang(language)] for action in actions)
    return say("help_with", language, what=what)


def opener(
    reason: str, language: str | None, rules: BrandRules = DEFAULT_RULES, **values: object
) -> str:
    chosen = lang(rules.reply_language(language or "en"))
    template = OPENER.get(reason, OPENER["CUSTOMER_NOT_REACHABLE"])
    if reason == "COD_NOT_READY" and not rules.allows("prepaid"):
        template = OPENER_CASH_ONLY
    text = greet(template[chosen].format(**values), chosen, rules.tone, str(values["name"]))
    if language:
        return text
    hints = [LANGUAGE_HINTS[x] for x in LANGUAGE_HINTS if x in rules.languages and x != chosen]
    return text + "\n\n" + " ".join(hints) if hints else text
