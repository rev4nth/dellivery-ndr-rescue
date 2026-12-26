"""Remove personal data before a message may go to a third-party model.

Fails closed in every script: only listed everyday words survive, whatever the message looks like.
Names, streets, other alphabets and unknown words become [X]. A near-miss such as "tommorow" is
replaced by the listed word it resembles, so even a typo is never passed on as typed. If a message
might contain an address, a shorter vocabulary applies.
"""

import re
import unicodedata
from collections.abc import Iterable
from difflib import get_close_matches
from itertools import groupby

from app.agent.nlu import words as w
from app.agent.nlu.address import PHONE, looks_like_address
from app.agent.nlu.dates import MONTHS
from app.agent.nlu.vocabulary import COMMON, NUMBER_WORDS
from app.agent.nlu.vocabulary_indic import AFTER_A_NUMBER, is_everyday, same_spelling

_LONG_NUMBER = re.compile(r"(?<!\d)\d(?:[ \-]?\d){2,}(?!\d)")
_SPLIT_NUMBER = re.compile(r"(?<!\d)\d(?:[ .,/()\-]{0,3}\d){5,}(?!\d)")  # 98765.43210
_EMAIL = re.compile(r"\S+@\S+")
_NUMERIC = re.compile(r"\d{1,2}(?:st|nd|rd|th|am|pm|baje|k)?")
_INDIC_NUMBERS = """शून्य ज़ीरो जीरो एक दो तीन चार पाँच पांच छह छः छे सात आठ नौ डबल ट्रिपल
    பூஜ்யம் ஜீரோ ஒன்று ஒண்ணு இரண்டு ரெண்டு மூன்று மூணு நான்கு நாலு ஐந்து அஞ்சு ஆறு ஏழு எட்டு
    ஒன்பது டபுள்""".split()
_NUMBER_WORDS = NUMBER_WORDS | {same_spelling(word) for word in _INDIC_NUMBERS}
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
) - {"anna", "அண்ணா"}  # "Anna" is a form of address and also half of the street names in Chennai
_GENERAL_WORDS = {same_spelling(word) for word in (_SAFE_WORDS | COMMON) - {"anna"}}
_LONG_WORDS = sorted(word for word in COMMON if len(word) >= 5 and word.isascii())

# What follows "my name is" is a name even if it is also a word: Happy, Rose.
_NAME_IS = re.compile(
    r"((?:name(?:'?s| is)|\bnaam|\bnam|नाम|பெயர்|பேரு|பேர்)[\s:\-]+)([^\s,.;:!?।]+)(\s+[^\s,.;:!?।]+)?",
    re.I,
)
_NOT_A_NAME = set(
    """is it's not wrong correct incorrect right kya hai hain galat sahi change nahi aur or and on
    क्या है हैं था गलत सही बदल नहीं और पर को से में என்ன தப்பு தவறு சரி இல்லை மாற்ற மாத்த வேற யார்
    but the a of for in who i ka ke ki se ko pe par का के की""".split()
)
_MARK = re.compile(r"(\[(?:PRIVATE|EMAIL|PHONE|NUMBER|X)\])")


def redact(text: str, known: Iterable[str] = (), address_context: bool = False) -> str:
    text = _plain(text)
    values = {_plain(value).strip() for value in known if value}
    for value in sorted((v for v in values if len(v) >= 3), key=len, reverse=True):
        text = re.sub(re.escape(value), "[PRIVATE]", text, flags=re.I)
    text = _EMAIL.sub("[EMAIL]", text)
    text = PHONE.sub("[PHONE]", text)
    text = _SPLIT_NUMBER.sub("[NUMBER]", text)
    text = _spoken_numbers(text)
    if address_context or looks_like_address(text):
        return _vocabulary_only(text)
    text = _LONG_NUMBER.sub("[NUMBER]", text)
    text = _NAME_IS.sub(_mask_name, text)
    pieces = _MARK.split(text)
    pieces[::2] = [_general(piece) for piece in pieces[::2]]
    return re.sub(r"\[X\](?:[\s\-/.,]*\[X\])+", "[X]", "".join(pieces))


def _plain(text: str) -> str:
    """Undo ways of writing that hide a word or a number: full-width letters, invisible
    characters, and the digits of other scripts."""
    text = unicodedata.normalize("NFKC", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    return "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)


def _tokens(text: str) -> list[str]:
    """Alternating words and everything between them. Vowel signs belong to the word."""

    def in_word(char: str) -> bool:
        return char in "'’" or unicodedata.category(char)[0] in "LMN"

    return ["".join(group) for _, group in groupby(text, in_word)]


def _is_word(token: str) -> bool:
    return any(unicodedata.category(c)[0] in "LMN" for c in token)


def _spoken_numbers(text: str) -> str:
    """Four or more number words in a row are a phone number or a pincode."""
    parts, out, run = re.split(r"(\s+|[,\-])", text), [], []

    def close() -> None:
        words = [part for part in run if same_spelling(part.lower()) in _NUMBER_WORDS]
        out.extend(["[NUMBER]", " "] if len(words) >= 4 else run)
        run.clear()

    for part in parts:
        if same_spelling(part.lower()) in _NUMBER_WORDS:
            run.append(part)
        elif run and (not part or part.isspace() or part in ",-"):
            run.append(part)
        else:
            close()
            out.append(part)
    close()
    return "".join(out)


def _mask_name(match: re.Match[str]) -> str:
    def name(word: str | None) -> str:
        bare = (word or "").strip().lower()
        ours = not bare or bare in _NOT_A_NAME or "[" in bare
        return (word or "") if ours else " [X]" if word[0].isspace() else "[X]"

    first = name(match[2])
    if first == match[2]:
        return match[0]
    return match[1] + first + name(match[3])


def _general(text: str) -> str:
    out: list[str] = []
    before = ""
    for token in _tokens(text):
        if _is_word(token):
            out.append(_checked(token, before))
            before = token
        else:
            out.append(token)
    return "".join(out)


def _checked(token: str, before: str) -> str:
    word = token.lower().replace("’", "'")
    if same_spelling(word) in _GENERAL_WORDS or _NUMERIC.fullmatch(word) or is_everyday(word):
        return token
    if word in AFTER_A_NUMBER and (
        before.isdecimal() or before == "ஒரு" or same_spelling(before.lower()) in _NUMBER_WORDS
    ):
        return token
    if len(word) >= 5 and word.isascii() and word.isalpha():
        if close := get_close_matches(word, _LONG_WORDS, n=1, cutoff=0.84):
            return close[0]
    return "[X]"


def _vocabulary_only(text: str) -> str:
    out: list[str] = []
    for token in _tokens(_MARK.sub(" ", text)):
        for piece in [token] if _is_word(token) else token.split():
            safe = not _is_word(piece) or piece.lower() in _SAFE_WORDS
            piece = piece if safe else "[X]"
            if not (piece == "[X]" and out and out[-1] == "[X]"):
                out.append(piece)
    return " ".join(out)
