"""Last check on free-form model text before a customer sees it."""

import re

from app.agent.nlu.words import COMMERCIAL, words

CLAIMS = words(
    r"booked|scheduled|rescheduled|cancelled|canceled|confirmed|updated|will (?:arrive|reach|come)",
    r"guarantee\w*|promise\w*|compensat\w*|ho gaya|ho gayi|book ho|kar diya|kar di",
    r"हो गया|हो गई|कर दिया|कर दी|गारंटी|वादा|முடிந்தது|பதிவு செய்யப்பட்டது|ரத்து செய்யப்பட்டது|உறுதியளி",
)


def safe_reply(text: str, language: str, amount: int) -> str:
    """Return the text if it is safe, otherwise an empty string so a template is used."""
    text = " ".join(text.split())
    if not text or len(text) > 320 or "[" in text or "http" in text.lower() or "www." in text:
        return ""
    if COMMERCIAL.search(text) or CLAIMS.search(text):
        return ""
    if any(number != str(amount) for number in re.findall(r"\d+", text)):
        return ""
    has_hindi = bool(re.search("[\u0900-\u097f]", text))
    has_tamil = bool(re.search("[\u0b80-\u0bff]", text))
    if (has_hindi, has_tamil) != (language == "hi", language == "ta"):
        return ""
    return text
