/** The page around the messages, in the customer's language. Hinglish speakers get Hinglish. */
export type ChatWords = {
  delivery: (brand: string) => string;
  pay: (amount: string) => string;
  booked: (day: string, slot: string) => string;
  returning: string;
  placeholder: string;
  send: string;
  sending: string;
  sent: string;
  notSent: string;
  typing: string;
  yes: string;
  no: string;
  person: string;
  stop: string;
  closed: string;
  slots: Record<string, string>;
};

const EN: ChatWords = {
  delivery: (brand) => `Your ${brand} delivery`,
  pay: (amount) => `${amount} to pay`,
  booked: (day, slot) => `Coming ${day}, ${slot}`,
  returning: "Going back to the seller",
  placeholder: "Type a message",
  send: "Send",
  sending: "Sending",
  sent: "Sent",
  notSent: "Your message was not sent. Please try again.",
  typing: "Dellivery is typing",
  yes: "Yes",
  no: "No",
  person: "A person from Dellivery is helping you",
  stop: "Reply STOP to end these messages.",
  closed: "You opted out, so this chat is closed. We will not message you again.",
  slots: { morning: "morning", afternoon: "afternoon", evening: "evening" },
};

const WORDS: Record<string, ChatWords> = {
  en: EN,
  hinglish: {
    ...EN,
    delivery: (brand) => `Aapki ${brand} delivery`,
    pay: (amount) => `${amount} dena hai`,
    booked: (day, slot) => `${day}, ${slot} ko aayegi`,
    returning: "Seller ko wapas ja raha hai",
    placeholder: "Message likhiye",
    notSent: "Aapka message nahi gaya. Please dobara try kijiye.",
    typing: "Dellivery type kar raha hai",
    yes: "Haan",
    no: "Nahi",
    person: "Dellivery ki team aapki madad kar rahi hai",
    stop: "Messages band karne ke liye STOP likhiye.",
    closed: "Aapne messages band kar diye hain. Hum aapko dobara message nahi karenge.",
    slots: { morning: "subah", afternoon: "dopahar", evening: "shaam" },
  },
  hi: {
    delivery: (brand) => `आपकी ${brand} डिलीवरी`,
    pay: (amount) => `${amount} देने हैं`,
    booked: (day, slot) => `${day}, ${slot} को आएगी`,
    returning: "विक्रेता को वापस जा रहा है",
    placeholder: "मैसेज लिखिए",
    send: "भेजें",
    sending: "भेज रहे हैं",
    sent: "भेजा गया",
    notSent: "आपका मैसेज नहीं गया। कृपया दोबारा कोशिश कीजिए।",
    typing: "Dellivery लिख रहा है",
    yes: "हाँ",
    no: "नहीं",
    person: "Dellivery की टीम आपकी मदद कर रही है",
    stop: "मैसेज बंद करने के लिए STOP लिखिए।",
    closed: "आपने मैसेज बंद कर दिए हैं। हम आपको दोबारा मैसेज नहीं करेंगे।",
    slots: { morning: "सुबह", afternoon: "दोपहर", evening: "शाम" },
  },
  ta: {
    delivery: (brand) => `உங்கள் ${brand} டெலிவரி`,
    pay: (amount) => `${amount} செலுத்த வேண்டும்`,
    booked: (day, slot) => `${day}, ${slot} வரும்`,
    returning: "விற்பனையாளருக்குத் திரும்புகிறது",
    placeholder: "செய்தியை எழுதுங்கள்",
    send: "அனுப்பு",
    sending: "அனுப்புகிறது",
    sent: "அனுப்பப்பட்டது",
    notSent: "உங்கள் செய்தி அனுப்பப்படவில்லை. மீண்டும் முயலுங்கள்.",
    typing: "Dellivery எழுதுகிறது",
    yes: "ஆம்",
    no: "இல்லை",
    person: "Dellivery குழு உங்களுக்கு உதவுகிறது",
    stop: "செய்திகளை நிறுத்த STOP என்று எழுதுங்கள்.",
    closed: "நீங்கள் செய்திகளை நிறுத்திவிட்டீர்கள். இனி செய்தி அனுப்ப மாட்டோம்.",
    slots: { morning: "காலை", afternoon: "மதியம்", evening: "மாலை" },
  },
};

export const chatWords = (language: string | undefined) => WORDS[language ?? "en"] ?? EN;
/** Dates inside a Hindi or Tamil sentence need Hindi or Tamil names. */
export const dateLocale = (language: string | undefined) =>
  language === "hi" ? "hi-IN" : language === "ta" ? "ta-IN" : "en-IN";
export const htmlLang = (language: string | undefined) =>
  language === "hi" || language === "ta" ? language : "en";
