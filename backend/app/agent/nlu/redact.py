"""Remove personal data before a message may go to a third-party model.

Fails closed: if a message might contain an address, only words from a fixed vocabulary survive.
"""

import re
from collections.abc import Iterable

from app.agent.nlu import words as w
from app.agent.nlu.address import PHONE, looks_like_address
from app.agent.nlu.dates import MONTHS

_LONG_NUMBER = re.compile(r"(?<!\d)\d(?:[ \-]?\d){3,}(?!\d)")
_EMAIL = re.compile(r"\S+@\S+")
_WORD = re.compile(rf"[\w{w.INDIC}']+|[^\w\s]")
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


def redact(text: str, known: Iterable[str] = (), address_context: bool = False) -> str:
    for value in sorted({v.strip() for v in known if v and len(v.strip()) >= 3}, key=len)[::-1]:
        text = re.sub(re.escape(value), "[PRIVATE]", text, flags=re.I)
    text = _EMAIL.sub("[EMAIL]", text)
    text = PHONE.sub("[PHONE]", text)
    if address_context or looks_like_address(text):
        return _vocabulary_only(text)
    return _LONG_NUMBER.sub("[NUMBER]", text)


def _vocabulary_only(text: str) -> str:
    text = re.sub(r"\[(?:PRIVATE|EMAIL|PHONE)\]", " ", text)
    out: list[str] = []
    for token in _WORD.findall(text):
        safe = token.lower() in _SAFE_WORDS or not any(c.isalnum() for c in token)
        piece = token if safe else "[X]"
        if not (piece == "[X]" and out and out[-1] == "[X]"):
            out.append(piece)
    return " ".join(out)
