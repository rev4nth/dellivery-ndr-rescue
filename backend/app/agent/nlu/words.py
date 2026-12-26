"""Patterns for the four pilot languages: English, Hinglish, Hindi and Tamil.

Python's \\b treats Indic vowel signs as non-word characters, so word edges are explicit.
"""

import re

INDIC = "\u0900-\u097f\u0b80-\u0bff"
_LEFT = rf"(?<![\w{INDIC}])"
_RIGHT = rf"(?![\w{INDIC}])"


def words(*alternatives: str) -> re.Pattern[str]:
    """Whole-word match. Tamil alternatives may carry suffixes, so they only anchor on the left."""
    tamil = [a for a in alternatives if re.search("[\u0b80-\u0bff]", a)]
    other = [a for a in alternatives if a not in tamil]
    parts = []
    if other:
        parts.append(rf"{_LEFT}(?:{'|'.join(other)}){_RIGHT}")
    if tamil:
        parts.append(rf"(?<![\u0b80-\u0bff])(?:{'|'.join(tamil)})")
    return re.compile("|".join(parts), re.IGNORECASE)


NEG = r"(?:nahi|nahin|nai|nhi|mat)"
MSG = r"(?:message|messages|messaging|msg|msgs|sms|text|texting|texts|whatsapp)"

OPT_OUT = words(
    rf"stop (?:sending|{MSG}|contacting|bhejna|karo|kar do|all {MSG}|these {MSG}|the {MSG})",
    rf"(?:don'?t|do not|never|dont) (?:ever )?(?:send|{MSG}|contact)(?: me| any| us)?",
    rf"(?:quit|cease|enough of|enough with) (?:the |these |this |your |all )?(?:{MSG}|spam\w*)(?: me| us)?",
    r"(?:stop|quit) (?:spamming|pinging|writing|harassing)(?: me| us)?",
    r"stop calling(?: me)?|(?:don'?t|do not|never) call(?: me)? (?:again|anymore|any more)",
    r"unsubscribe",
    r"opt(?:ing)? ?-?out",
    r"remove my number|(?:take|remove) me (?:off|from) (?:\w+ ){0,3}list",
    rf"no more (?:{MSG}|calls)",
    # "message nahi mila" (did not get it) is not a request to stop, so "nahi" needs a verb.
    rf"{MSG} (?:bhejna |karna )?(?:band|mat)(?: karo| kar do| karna| bhejo| bhejna| kijiye)?",
    rf"{NEG} (?:bhejo|karo) {MSG}",
    rf"{MSG} {NEG} (?:karna|karo|kariye|kijiye|bhejna|bhejo|bhejiye|chahiye|aana chahiye)",
    rf"band (?:karo|kar do|kijiye|kariye|karna) (?:ye |yeh |apne |apna |ye sab |saare )?{MSG}",
    r"stop bhejna.*",
    r"स्टॉप",
    r"(?:मैसेज|मेसेज|संदेश)(?: भेजना| करना)? (?:बंद|मत|न)(?: करो| करें| कीजिए| भेजो| भेजें| भेजिए)?",
    r"(?:செய்தி|மெசேஜ்|மேசேஜ்)[^\s]* (?:அனுப்ப வேண்டாம்|அனுப்பாதீர்கள்|அனுப்பாதே|நிறுத்து)",
    r"(?:செய்தி|மெசேஜ்|மேசேஜ்)[^\s]* (?:அனுப்பாத|பண்ணாத|அனுப்ப வேணா|போடாத)[^\s]*",
    r"நிறுத்துங்கள்",
)
BARE_STOP = re.compile(r"\W*(?:please |pls |plz )?stop(?: it| now| please| pls| this)?\W*", re.I)

ABUSE = words(
    r"idiots?|stupid|useless|morons?|fools?|bastards?|shut up|go to hell|nonsense|pathetic",
    r"f+u+c+k\w*|shit|bullshit|asshole|worst (?:company|service|people)",
    r"bekaa?r|pagal|bakwaa?s|chutiy\w*|madarcho\w*|b[eh]+ncho\w*|saal[ae]|kutt[ae]|harami\w*|gadh[ae]",
    r"dimaa?g (?:mat|kharab)\w*|bhaad mein.*",
    r"बेकार|पागल|बकवास|चुप|गधे|गधा|कुत्ते|परेशान मत|दिमाग मत|दिमाग खराब",
    r"பயனற்ற|முட்டாள்|தொல்லை|மோசமான நிறுவனம்|லூசு",
)

COMMERCIAL = words(
    r"discounts?|refunds?|cash ?back|coupons?|promo ?codes?|compensation|\d+ ?% off|\d+ ?percent off",
    r"free (?:delivery|shipping)|reduce (?:the )?(?:price|amount)|less price|cheaper",
    r"chh?oo?t|muft|kam kar(?:o| do| dijiye)|paise? wapas|paisa wapas|sasta",
    r"छूट|डिस्काउंट|रिफंड|रिफ़ंड|कैशबैक|मुफ्त|मुफ़्त|पैसे वापस|कम कीजिए|कम करो",
    r"தள்ளுபடி|ரீஃபண்ட்|ரீபண்ட்|கேஷ்பேக்|இலவச|பணத்தை திரும்ப|பணம் திரும்ப|விலையை குறை",
)

HUMAN = words(
    r"(?:get|give|connect|find) me (?:to )?(?:a |an |your )?(?:somebody|someone|anyone|person|human|agent|manager|support|supervisor)",
    r"(?:somebody|someone|anyone|person) (?:from|in|at) (?:your |the )?(?:support|team|office|company|customer \w+)|(?:talk|speak) (?:to|with) (?:somebody|anyone|support|your team)",
    r"kisi se baat (?:kar|kara|karwa)\w*|(?:support|team|office) se baat.*",
    r"किसी से बात (?:कर|करा|करवा)[^\s]*|(?:सपोर्ट|टीम|ऑफिस) से बात",
    r"யாரிடமாவது|ஆளிடம்|ஆள் ?கிட்ட|யாராவது ஒருவர|நேரில் பேச|அதிகாரி",
    r"(?:talk|speak|connect)(?: me)? (?:to|with) (?:a |an |the |your )?(?:human|agent|person|someone|manager|executive|representative)",
    r"human agent|human being|(?:real|actual) (?:person|human)|not a (?:ro)?bot|customer care|agent|manager se baat.*|(?:kisi )?(?:insaan|insan|aadmi|bande|person|human) se baat.*",
    r"एजेंट|मैनेजर|कस्टमर केयर|(?:किसी )?(?:इंसान|व्यक्ति|आदमी) से बात",
    r"மனிதரிடம்|மேலாளர்|ஏஜென்ட்|வாடிக்கையாளர் சேவை",
)

NOT_ORDERED = words(
    r"(?:nobody|no ?one)(?: \w+){0,4} (?:ordered|placed|bought|made)(?: this| it| any)?",
    r"(?:never|didn'?t|did not|haven'?t) (?:place|placed|make|made|book|booked)(?: this| that| any| an| the)? ?order",
    rf"(?:ye|yeh|yah) (?:order |parcel )?mera (?:order )?(?:hi )?{NEG}(?: hai)?|mera (?:order|parcel) (?:hi )?{NEG}(?: hai)?|kisi ne (?:bhi )?(?:ye |yeh )?order {NEG}",
    r"(?:ये|यह) (?:ऑर्डर |पार्सल )?मेरा (?:ऑर्डर )?नहीं|मेरा (?:ऑर्डर|पार्सल) नहीं|किसी ने (?:भी )?ऑर्डर नहीं",
    r"(?:என்|என்னுடைய|எங்கள்) (?:ஆர்டர்|பார்சல்) இல்லை|என்னுடையது இல்லை|யாரும் (?:இதை )?ஆர்டர்",
    r"(?:never|didn'?t|did not|havent|haven'?t|not) order(?:ed)?(?: this| it| anything)?",
    r"not my order|wrong person|order(?:ed)? (?:it |this )?by mistake",
    r"galti se (?:ye |yeh )?order|गलती से ऑर्डर",
    rf"order (?:hi )?{NEG} (?:kiya|kari|diya|ki)|(?:maine|humne) (?:ye |yeh )?(?:order )?(?:hi )?{NEG} (?:mangaya|kiya)",
    r"(?:ऑर्डर|आर्डर)(?: ही)? नहीं (?:किया|की|दिया)|नहीं मंगवाया|नहीं मंगाया",
    r"ஆர்டர் (?:செய்ய|பண்ண|போட)[^\s]* ?இல்லை|ஆர்டர் செய்யவில்லை|ஆர்டர் பண்ணல|ஆர்டர் செய்யல",
)
CANCEL = words(
    r"(?:have |of )?no use (?:for|to me)|chang(?:ed|ing) my mind(?!.*\b(?:want|take it|deliver|send it|bring)\b)",
    r"mann? badal gaya|kaam ka nahi|mana kar diya|मन बदल|काम का नहीं|मना कर दिया|மனசு மாறி|மனம் மாறி",
    r"cancel(?:led)?|return (?:it|this|the \w+|to sender)|send (?:it )?back|take (?:it )?back|refuse",
    r"(?:don'?t|dont|do not) (?:want|need)(?: it| this)?|no longer (?:want|need)|not (?:needed|required)|no need(?: of| for)? (?:it|this)|not interested|(?:already|have) bought|bought (?:it|one|the same\b.*) (?:elsewhere|somewhere else)|take (?:it|this) away|get rid of it|no idea what this",
    rf"return kar\w*|(?:zaroorat|zarurat|jarurat|jaroorat|jarurat) {NEG}|{NEG} mangta|wapas (?:le|kar|bhej)\w*|{NEG} chahiye|{NEG} lena|{NEG} lunga|{NEG} lungi|rehne do|rahne do",
    r"(?:ज़रूरत|जरूरत) नहीं|रद्द|कैंसिल|कैंसल|वापस (?:ले|कर|भेज)[^\s]*|नहीं चाहिए|नहीं लेना|नहीं लूंगा|रहने दो|रहने दीजिए",
    r"ரத்து|கேன்சல்|திருப்பி அனுப்ப|திரும்ப எடுத்து|வேண்டாம்|தேவையில்லை",
)
KEEP = words(
    rf"(?:don'?t|do not|dont|not) (?:cancel|return)|cancel (?:{NEG})(?: karo| karna)?",
    r"(?:रद्द|कैंसिल) मत|ரத்து செய்ய வேண்டாம்|ரத்து செய்யாதீர்கள்",
)

PREPAID = words(
    r"digital(?:ly)?|bhim|qr(?: code)?|(?:send|share|give)(?: me)? (?:the |a |your )?link|link (?:de|share|do)\b\w*",
    r"जी ?पे|भीम|क्यूआर|लिंक (?:भेज|दे)[^\s]*|ஜி ?பே|கூகுள் ?பே|போன் ?பே|லிங்க்[^\s]* அனுப்ப",
    r"online|upi|pre ?-?paid|g ?pay|google pay|phone ?pe|paytm|net ?banking|(?:debit|credit) card",
    r"payment link|pay (?:now|by card|by link|through link)|pay link|link (?:bhej|send)\w*",
    r"(?:फ़ोन|फोन|मोबाइल) से (?:पेमेंट|भुगतान|पैसे)|pay(?:ment)? (?:from|by|with|through) (?:my )?(?:phone|mobile)",
    r"फ़ोन पे|फोन पे|गूगल पे|पेटीएम|ऑनलाइन|ऑनलाईन|यूपीआई|पेमेंट लिंक|डिजिटल",
    r"ஆன்லைன|யுபிஐ|பேமெண்ட் லிங்க்|பேமென்ட் லிங்க்",
)
# Asking about online payment, not asking for it.
PAYMENT_ASK = words(
    r"how (?:does|do|to|will|can|would|is)|safe|secure|(?:charged|pay|paid) (?:twice|double)|double charge",
    r"kaise|safe hai|do baar",
    r"कैसे|सुरक्षित|दो बार",
    r"எப்படி|பாதுகாப்ப|இரண்டு முறை",
)
EXTRA = words(
    r"(?:send|add|give|include|put)(?: me| us| in)?(?: also)? (?:a |an |one |some |any |another )?(?:free |extra |small |more )*(?:gifts?|freebies?|samples?|items?|pieces?)",
    r"(?:gift|freebie|sample) (?:bhi )?(?:bhej|de|do|dena|dijiye|chahiye)\w*",
    r"(?:गिफ्ट|तोहफ़ा|तोहफा|सैंपल)(?: भी)? (?:भेज|दे|चाहिए)[^\s]*",
    r"(?:பரிசு|கிஃப்ட்)[^\s]* (?:அனுப்பு|கொடு|வேண்டும்)",
)
# On a call: a plain goodbye. "Yes, bye" is still a yes.
GOODBYE = words(
    r"(?:good ?)?bye(?: ?bye)?|(?:(?:main|mai) )?(?:phone|call) (?:rakh|kaat)\w*(?: (?:raha|rahi))?(?: h(?:u|oo)n?)?",
    r"बाय|(?:फ़ोन|फोन|कॉल) (?:रख|काट)[^\s]*|பை பை|போனை வை",
)
# On a call: hang up now, whatever was being discussed.
END_CALL = words(
    r"(?:good ?)?bye(?: ?bye)?|hang up|(?:end|cut|disconnect|drop) (?:the |this )?call",
    r"(?:i'?m|i am) (?:busy|driving|in a meeting|at work)|(?:call|talk|speak)(?: to)?(?: me| you)? later|not a good time",
    r"(?:phone|call) (?:rakh|kaat|band)\w*|(?:abhi )?busy h(?:u|oo)n?|baad (?:mein|me) (?:baat|call|phone)\w*",
    r"बाय|(?:फ़ोन|फोन|कॉल) (?:रख|काट|बंद)[^\s]*|बाद में (?:बात|कॉल|फोन|फ़ोन)|(?:अभी )?(?:व्यस्त|बिज़ी|बिजी) हूँ",
    r"(?:wrong|galat) number|(?:ग़लत|गलत|रॉन्ग|रॉंग) नंबर|(?:தவறான|தப்பான|ராங்) (?:எண்|நம்பர்)",
    r"பை பை|போனை வை|அழைப்பை (?:துண்டி|முடி)|(?:பிறகு|அப்புறம்) (?:பேச|கூப்பிட|அழை)|பிஸியா",
)
# After everything is settled these mean "we are done". Earlier they mean nothing in particular.
NOTHING_ELSE = words(
    r"that'?s (?:all|it|everything)|that is (?:all|it)|nothing(?: else| more)?|no more|all good|i'?m good|i'?m done",
    r"thank(?:s| you)(?: so much| very much| a lot)?|no need",
    r"bas(?: itna hi| ho gaya)?|(?:aur )?kuch (?:aur )?nahi|shukriya|dhanyavaa?d",
    r"बस|(?:और )?कुछ (?:और )?नहीं|शुक्रिया|धन्यवाद",
    r"வேற(?:ு)? (?:எதுவும்|ஒன்றும்|ஒண்ணும்)|எதுவும் (?:இல்லை|வேண்டாம்)|போதும்|நன்றி|podhum|nandri|vera (?:onnum|ethuvum) illa",
)
# "I don't want anything else" is not a refusal of the parcel.
NOTHING_WANTED = words(
    r"(?:don'?t|do not) (?:want|need) anything(?: else| more)?",
    r"kuch (?:aur |bhi )?nahi(?:n)? chahiye|^(?:ji )?(?:nahi )?nahi chahiye$|^vendam$",
    r"कुछ (?:और |भी )?नहीं चाहिए|^(?:जी )?(?:नहीं )?नहीं चाहिए$",
    r"(?:எதுவும்|ஒன்றும்|ஒண்ணும்) வேண்டாம்|^(?:இல்லை )?வேண்டாம்$",
)
# A bare "okay" after "anything else?" ends the call.
JUST_OK = words(
    r"^(?:(?:ok|okay|alright|fine|great|perfect|cool|theek hai|thik hai|accha|acha|seri|sari) ?)+$",
    r"^(?:(?:ठीक है|अच्छा|ओके|சரி|ஓகே) ?)+$",
)
ONE_MORE = words(
    r"(?:one|1|a|another) (?:more )?(?:thing|question)|something else|ek (?:aur )?(?:baat|sawaal)",
    r"एक (?:और )?(?:बात|सवाल)|(?:இன்னொரு|இன்னும் ஒரு) (?:விஷயம்|கேள்வி)",
)
# "Thanks, but when will he come?" is not a goodbye.
MORE_TO_SAY = words(
    r"but|when|what|how|why|who|where|will (?:he|she|they|you|the|it|i)|delivery (?:boy|guy|man|agent)",
    r"lekin|magar|kab|kya|kaise|kitn[aei]|kaun|kahan",
    r"लेकिन|मगर|कब|क्या|कैसे|कितन[^\s]*|कौन|कहाँ|ஆனால்|ஆனா|எப்போ(?:து)?|என்ன|எப்படி|எவ்வளவு|யார்|எங்கே",
)
CASH_ONLY = words(
    rf"online {NEG}|(?:not|don'?t|cant|can'?t|cannot) (?:want to )?(?:pay )?online|cash (?:hi )?(?:dunga|dungi|de dunga|ready hai|on delivery)",
    r"i will pay cash|pay (?:in |by )?cash|ऑनलाइन नहीं|नकद दूंगा|कैश दूंगा|ஆன்லைன் வேண்டாம்",
)

ADDRESS_WRONG = words(
    r"(?:address|house (?:no|number)|pin ?code|landmark) (?:is |was )?(?:wrong|incorrect|missing|incomplete|changed|not correct)",
    r"wrong (?:address|pin ?code)|incorrect address|(?:change|update|correct) (?:my |the )?address|new address|shifted|moved",
    r"(?:address|pata|pin ?code) (?:hi )?(?:galat|badal|change|adhura|update)\w*|galat (?:address|pata)|ghar badal\w*",
    r"(?:पता|एड्रेस|पिनकोड|पिन कोड) (?:गलत|ग़लत|बदल|अधूरा)[^\s]*|गलत पता|नया पता",
    r"முகவரி (?:தவறு|மாற்ற|தப்பு|மாறி)|புதிய முகவரி|தவறான முகவரி",
)

WANT = words(
    r"(?:i |we )?(?:still )?(?:want|need) (?:it|this|the (?:order|parcel|package))|deliver(?: it| again)?|re ?-?deliver|redelivery",
    r"send it(?: again)?|come again|reschedule|chahiye|bhej (?:do|dijiye|dena)|bhejo|de do|aa jao|aa jaana|dobara",
    r"चाहिए|भेज दीजिए|भेज दो|भेजिए|आ जाइए|दोबारा",
    r"வேண்டும்|அனுப்புங்கள்|வாருங்கள்|மீண்டும்",
)

OFF_TOPIC = words(
    r"cricket|match|score|ipl|weather|movie|song|joke|news|recommend|politics|who are you",
    r"mausam|gaana|accha phone|kaun jeeta|फिल्म|मैच|क्रिकेट|मौसम|गाना",
    r"மேட்ச்|கிரிக்கெட்|வானிலை|படம்|பாட்டு",
)

YES_TOKENS = set(
    """yes yess yeah yep yup ya y ok okay okey k sure correct right confirm confirmed fine perfect
    great good thanks thank you please pls go ahead do it proceed absolutely exactly that's thats
    is this that all looks sounds
    haan han haa ha haanji ji jee sahi hai theek thik thk bilkul kar karo do dijiye kardo sab
    हाँ हां हा जी सही है ठीक बिल्कुल कर दीजिए दो करो कीजिए ओके यस धन्यवाद
    ஆம் ஆமாம் ஆமா சரி சரியானது சரிதான் ஓகே உறுதி செய்யுங்கள் நன்றி
    aama aamaam seri sari 👍 ✅ 🙏""".split()
)
YES_CORE = set(
    """yes yess yeah yep yup ya y ok okay okey k sure correct right confirm confirmed fine perfect
    proceed absolutely exactly go do
    haan han haa ha haanji sahi theek thik thk bilkul kardo हाँ हां हा सही ठीक बिल्कुल ओके यस जी
    ஆம் ஆமாம் ஆமா சரி சரியானது சரிதான் ஓகே உறுதி aama aamaam seri sari 👍 ✅""".split()
)
# Emphatic and casual forms of yes. A closed list on purpose: "ok wait" must never be a yes.
YES_CORE |= set(
    """good great yea yaa yah course okie okies okk kk done cool definitely certainly agreed works
    pakka pakki zaroor zarur jaroor jarur chalega chalegi hanji haanjee bilkool hn
    पक्का पक्की ज़रूर जरूर चलेगा चलेगी अवश्य बिलकुल कन्फर्म हाँजी हांजी
    kandippa kandippaga nichayam nichayama seringa saringa aamanga aamam
    கண்டிப்பாக கண்டிப்பா நிச்சயமாக நிச்சயமா சரிங்க ஆமாங்க ஆமாமா""".split()
)
YES_TOKENS |= YES_CORE | set(
    """of course for me works book it kr krdo karde kardijiye karna dena de ho
    yahi yehi wahi यही वही one
    sir madam ma'am maam bhai bhaiya bro boss anna akka da pa ok
    भाई भैया सर मैडम दें दीजिये करें बुक
    pannunga pannidunga podunga பண்ணுங்க பண்ணுங்கள் செய்யுங்க பண்ணிடுங்க அண்ணா சார்""".split()
)
# May follow an opening yes without changing it: "yes, that will be fine". Closed on purpose. No
# "but", no question words, and no verbs of sending or coming: after "shall I send it back?",
# "haan bhej do" could mean either.
AGREEING = YES_TOKENS | set(
    """that that'll this it its it's will would be is all the same time day slot suits suit works
    work fine with to me i i'm am so much very well then on sounds sound lovely excellent wonderful
    agree confirm happy both correct details address my your
    yahi yehi wahi yeh ye woh wo isi usi rahega rahegi rahenge time din samay accha acha achha
    badhiya mast hai hain ho jayega jaega jaayega mujhe mere liye manzoor manjoor bas aap
    यही वही यह ये वह वो इसी उसी रहेगा रहेगी रहेंगे समय टाइम दिन अच्छा बढ़िया है हैं हो जाएगा जायेगा
    मुझे मेरे लिए मंज़ूर मंजूर बस आप सब कुछ
    அதுவே அதே இதுவே இதே அப்படியே அது இது அந்த இந்த தான் நேரம் நேரமே நாள் நாளே இருக்கும் இருக்கு சரியா
    சரியாக சரியாதான் நல்லா நல்லது நல்லாருக்கும் எனக்கு ஆகும் போதுமானது
    adhuve adhe idhuve idhe apdiye appadiye adhu idhu dhaan thaan neram naal irukkum iruku irukku
    nalla sariya enaku enakku""".split()
)
NO_TOKENS = set(
    """no nope nah not n wrong incorrect that's thats it is this that correct right
    nahi nahin nai nhi na galat hai ji sahi नहीं ना नही गलत ग़लत है जी सही
    இல்லை இல்ல தவறு தப்பு illa illai
    bilkul bhai bhaiya sir madam thanks thank you बिल्कुल बिलकुल भाई सर""".split()
)
NO_CORE = set(
    """no nope nah not wrong incorrect nahi nahin nai nhi na galat नहीं ना नही गलत ग़लत
    இல்லை இல்ல தவறு தப்பு illa illai""".split()
)

HINGLISH = set(
    """hai hain hoon tha thi nahi nahin nhi kya kaun kaise kab kahan mera meri mere main mujhe maine
    aap tum hum kal parso aaj abhi subah shaam sham dopahar raat bhej bhejo bhejna karo karna karta
    karti kar kardo dijiye chahiye wapas galat pata ghar ke ka ki ko se pe par mein aur toh phir
    pehle accha theek thik sahi haan bhai bhaiya lunga lungi dunga dungi band yeh ye woh wo jao jaana
    batao bolo kitna kitne paisa paise saamne paas peeche log mat baar jeeta missing kyun kyu liye
    wala wali sakta sakti raha rahi gaya gayi aaya aana ayega din baad tarikh""".split()
) - {"main", "par", "log", "band", "missing", "se", "pe"}
ENGLISH = set(
    """the is are was were i my me you your it this that and or to of for in on at a an please can
    could will would want need have has had not don't do did come deliver tomorrow today day after
    morning afternoon evening address wrong order ordered never cancel return pay online cash yes no
    correct sorry missed call works again what why when where who how give send link now with""".split()
)
ROMAN_TAMIL = set(
    """naalai nalaiku naalaiku kaalai kaalaila maalai saayangalam venum vendum vendam illa illai
    enna eppo inga anga panunga pannunga anuppunga vaanga aama seri mugavari thappu innaiku
    naan enaku ennoda""".split()
)
