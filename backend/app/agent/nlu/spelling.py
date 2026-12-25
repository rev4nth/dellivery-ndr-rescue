"""Correct typos in the few words that decide a day, a slot or an intent.

Only words we do not know are changed, and only into a word from the short list below. The day and
slot are always repeated to the customer for a yes, so a wrong guess cannot book anything.
"""

import re
from difflib import get_close_matches

from app.agent.nlu.vocabulary import COMMON

SHORT = {
    "2moro": "tomorrow",
    "2morrow": "tomorrow",
    "tmrw": "tomorrow",
    "tmr": "tomorrow",
    "tomo": "tomorrow",
    "morn": "morning",
    "mornin": "morning",
    "aftrnoon": "afternoon",
    "evng": "evening",
    "nite": "night",
    "nyt": "night",
    "kl": "kal",
    "sbh": "subah",
    "shm": "shaam",
    "msg": "message",
    "msgs": "messages",
}
KEY_WORDS = [
    *"tomorrow morning afternoon evening today online cancel return deliver delivery".split(),
    *"monday tuesday wednesday thursday friday saturday sunday".split(),
    *"address pincode message messages parcel dopahar subah chahiye".split(),
]
_TOKEN = re.compile(r"[A-Za-z0-9]+")


def correct(text: str) -> str:
    def fix(match: re.Match[str]) -> str:
        word = match[0].lower()
        if word in SHORT:
            return SHORT[word]
        if len(word) < 5 or not word.isalpha() or word in COMMON:
            return match[0]
        close = get_close_matches(word, KEY_WORDS, n=1, cutoff=0.84)
        return close[0] if close else match[0]

    return _TOKEN.sub(fix, text)
