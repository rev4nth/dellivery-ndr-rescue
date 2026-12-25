import re

from app.agent.nlu.words import ENGLISH, HINGLISH, ROMAN_TAMIL

LANGUAGES = ("en", "hi", "hinglish", "ta")
_TOKEN = re.compile(r"[a-z']+")


def detect_language(text: str) -> str | None:
    """None means the message carries no evidence ("STOP", "ok", "400021"); keep the current one."""
    if re.search("[\u0b80-\u0bff]", text):
        return "ta"
    if re.search("[\u0900-\u097f]", text):
        return "hi"
    tokens = _TOKEN.findall(text.lower())
    tamil = sum(token in ROMAN_TAMIL for token in tokens)
    hindi = sum(token in HINGLISH for token in tokens)
    english = sum(token in ENGLISH for token in tokens)
    if tamil and tamil >= hindi:
        return "ta"
    if hindi and hindi * 2 >= english:
        return "hinglish"
    if english >= 2:
        return "en"
    return None
