"""Remove personal data before a message may go to a third-party model.

Fails closed: in Latin script only words from a fixed vocabulary survive, whatever the message
looks like. A near-miss such as "tommorow" is replaced by the listed word it resembles, so even a
typo is never passed on as typed. If a message might contain an address, the shorter address
vocabulary applies to every script.
"""

import re
from collections.abc import Iterable
from difflib import get_close_matches

from app.agent.nlu import words as w
from app.agent.nlu.address import PHONE, looks_like_address
from app.agent.nlu.dates import MONTHS
from app.agent.nlu.vocabulary import COMMON, NUMBER_WORDS

_LONG_NUMBER = re.compile(r"(?<!\d)\d(?:[ \-]?\d){2,}(?!\d)")
_EMAIL = re.compile(r"\S+@\S+")
_WORD = re.compile(rf"[\w{w.INDIC}'’]+|[^\w\s]")
_NUMERIC = re.compile(r"\d{1,2}(?:st|nd|rd|th|am|pm|baje|k)?")
_SPOKEN_NUMBER = re.compile(rf"\b(?:(?:{'|'.join(sorted(NUMBER_WORDS))})[\s,\-]*){{4,}}", re.I)
# "अंधेरी में", "चेन्नई से": an unknown word before these is probably a place.
_HINDI_PLACE = re.compile(rf"([{w.INDIC}]+)(?=\s+(?:में|पर|से|तक|वाले|वाली|के पास)(?:\s|$))")
_TAMIL_PLACE = re.compile(r"[\u0b80-\u0bff]+(?:யில்|வில்|ரில்|லில்|த்தில்|டில்|னில்)(?![\u0b80-\u0bff])")
_SAFE_WORDS = (
    w.ENGLISH
    | w.HINGLISH
    | w.ROMAN_TAMIL
    | w.YES_TOKENS
    | w.NO_TOKENS
    | set(MONTHS)
    | set(
        """near landmark pincode pin code house flat number no full new change update delivery
        courier parcel package order please main se pe par band missing before then also only but
        पता गलत पिनकोड के पास मेरा नया मकान नंबर कल परसों आज सुबह शाम दोपहर को में से और लेकिन चाहिए
        भेज भेजिए ऑनलाइन முகவரி தவறு பின்கோடு அருகில் நாளை மறுநாள் இன்று காலை மதியம் மாலை
        வேண்டும் வேண்டாம் அனுப்புங்கள் monday tuesday wednesday thursday friday saturday sunday""".split()
    )
)
# "Anna" is a form of address in Tamil and also half of the street names in Chennai.
_GENERAL_WORDS = (_SAFE_WORDS | COMMON) - {"anna"}
_LONG_WORDS = sorted(word for word in COMMON if len(word) >= 5 and word.isascii())
_INDIC_TIME = set(
    """कल परसों आज सुबह शाम दोपहर रात दिन बाद पहले ऑनलाइन कैश घर ऑफिस समय हफ्ते घंटे फोन बाहर
    अभी यहाँ वहाँ आप हम मैं बजे तारीख मैसेज पैसे ऑर्डर पार्सल""".split()
)
_TAMIL_TIME = {"காலையில்", "மாலையில்", "மதியத்தில்", "நேரத்தில்", "வீட்டில்", "அலுவலகத்தில்", "ஆன்லைனில்"}


def redact(text: str, known: Iterable[str] = (), address_context: bool = False) -> str:
    for value in sorted({v.strip() for v in known if v and len(v.strip()) >= 3}, key=len)[::-1]:
        text = re.sub(re.escape(value), "[PRIVATE]", text, flags=re.I)
    text = _EMAIL.sub("[EMAIL]", text)
    text = PHONE.sub("[PHONE]", text)
    text = _SPOKEN_NUMBER.sub("[NUMBER] ", text)
    if address_context or looks_like_address(text):
        return _vocabulary_only(text)
    text = _LONG_NUMBER.sub("[NUMBER]", text)
    text = _HINDI_PLACE.sub(lambda m: m[1] if m[1] in _INDIC_TIME else "[X]", text)
    text = _TAMIL_PLACE.sub(lambda m: m[0] if m[0] in _TAMIL_TIME else "[X]", text)
    return _general(text)


def _general(text: str) -> str:
    def swap(match: re.Match[str]) -> str:
        token = match[0].lower().replace("’", "'")
        if token in _GENERAL_WORDS or _NUMERIC.fullmatch(token) or not token.isascii():
            return match[0]
        if len(token) >= 5 and token.isalpha():
            if close := get_close_matches(token, _LONG_WORDS, n=1, cutoff=0.84):
                return close[0]
        return "[X]"

    pieces = re.split(r"(\[(?:PRIVATE|EMAIL|PHONE|NUMBER|X)\])", text)
    pieces[::2] = [re.sub(rf"[\w{w.INDIC}'’]+", swap, piece) for piece in pieces[::2]]
    return re.sub(r"\[X\](?:[\s\-/.,]*\[X\])+", "[X]", "".join(pieces))


def _vocabulary_only(text: str) -> str:
    text = re.sub(r"\[(?:PRIVATE|EMAIL|PHONE|NUMBER)\]", " ", text)
    out: list[str] = []
    for token in _WORD.findall(text):
        safe = token.lower() in _SAFE_WORDS - {"anna"} or not any(c.isalnum() for c in token)
        piece = token if safe else "[X]"
        if not (piece == "[X]" and out and out[-1] == "[X]"):
            out.append(piece)
    return " ".join(out)
