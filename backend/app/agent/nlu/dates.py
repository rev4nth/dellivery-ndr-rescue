"""Resolve date and slot phrases in code. The model misread "parso" in testing."""

import re
from dataclasses import dataclass
from datetime import date, timedelta

from app.agent.nlu.words import words

MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
_MONTH = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
_AFTER = r"(?:baad|me|mein|बाद|में|later)"

OFFSETS: list[tuple[re.Pattern[str], int]] = [
    (
        words(
            r"day after (?:tomorrow|tmrw|tmr)|the day after(?! (?:tomorrow|tmrw|tmr))|overmorrow|parso+n?|parson",
            r"परसों|परसो",
            r"நாளை மறுநாள்|நாளைக்கு மறுநாள்|நாளை மறுதினம்|நாளை மறு நாள்",
            r"naalai marunaal|naalaikku marunaal",
        ),
        2,
    ),
    (
        words(
            r"tomorrow|tomorow|tommorow|tmrw|tmr|tomo|kal|naalai(?:ku|kku)?|nalaiku", "कल", "நாளை"
        ),
        1,
    ),
    (words(r"today|tonight|aaj|innaiku|inniku|indru", "आज", "இன்று|இன்னைக்கு|இன்றே"), 0),
    (words(r"next week|agle hafte|अगले हफ्ते|अगले हफ़्ते|அடுத்த வாரம்"), 7),
    (words(r"next month|agle mahine|अगले महीने|அடுத்த மாதம்"), 30),
]
WEEKDAYS = [
    words(
        r"mon(?:day)?|somwaar|somvaar|somwar|somvar|सोमवार|திங்கள்|திங்கட்கிழமை|thingal(?: kizh?amai)?"
    ),
    words(
        r"tue(?:s|sday)?|mangalwaar|mangalvaar|mangalwar|mangalvar|मंगलवार|செவ்வாய்|sevva+i(?: kizh?amai)?"
    ),
    words(r"wed(?:nesday)?|budhwaar|budhvaar|budhwar|budhvar|बुधवार|புதன்|budhan(?: kizh?amai)?"),
    words(
        r"thu(?:rs|rsday)?|guruwaar|guruvaar|guruwar|guruvar|गुरुवार|வியாழன்|வியாழக்கிழமை|viyazhan|vyazhan|viyazha kizh?amai"
    ),
    words(
        r"fri(?:day)?|shukrawaar|shukravaar|shukrawar|shukravar|शुक्रवार|வெள்ளி|velli(?: ?kizh?amai)?"
    ),
    words(r"saturday|shaniwaar|shanivaar|shaniwar|shanivar|शनिवार|சனி|sani ?kizh?amai"),
    words(
        r"sunday|raviwaar|ravivaar|raviwar|ravivar|itwaar|itwar|रविवार|इतवार|ஞாயிறு|ஞாயிற்று|nyayiru|nyayitru ?kizh?amai"
    ),
]
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "ek": 1, "do": 2, "teen": 3}
IN_DAYS = re.compile(
    rf"(?:(?:in|after)\s+)?\b(\d{{1,2}}|one|two|three|four|five|ek|do|teen)\s*"
    rf"(?:days?|din|दिन|நாள்|நாட்கள்)\s*{_AFTER}?",
    re.I,
)
ISO = re.compile(r"\b(20\d\d)-(\d{1,2})-(\d{1,2})\b")
DAY_MONTH = re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s*(?:of\s+)?{_MONTH}\b", re.I)
MONTH_DAY = re.compile(rf"\b{_MONTH}\s*(\d{{1,2}})(?:st|nd|rd|th)?\b", re.I)
SLASH = re.compile(r"\b(\d{1,2})[/.](\d{1,2})(?:[/.]\d{2,4})?\b")
DAY_ONLY = re.compile(
    r"\b(\d{1,2})(?:(?:st|nd|rd|th)\b(?!\s*(?:cross|street|main|floor|stage|phase|block|road|lane))"
    r"|\s*(?:tarikh|taarikh|तारीख|தேதி|ko\b))",
    re.I,
)

SLOTS = {
    "morning": words(
        r"morning|(?:before|by|till|until) (?:noon|lunch)|dopahar se pehle|दोपहर से पहले|மதியத்துக்கு முன்|subah|subha|savere|early (?:in the )?day|first thing|kaalai|kaalaila|सुबह|सवेरे|காலை"
    ),
    "afternoon": words(
        r"afternoon|noon|dop[ae]h[ae]r|(?:after|post) lunch|lunch ke baad|lunch time|mathiyam|दोपहर|மதிய|பிற்பகல்"
    ),
    "evening": words(
        r"evening|eve|shaa?m|night|tonight|raat|maalai|sa+yangalam|sa+yandh?iram|शाम|रात|மாலை|இரவு|சாயங்கால|சாயந்திர"
    ),
}
CLOCK = re.compile(r"\b(\d{1,2})(?::\d\d)?\s*(am|pm|a\.m|p\.m|baje|बजे|மணி|o'?clock)", re.I)

# "after 6", "by 7": people say this about daytime hours, so 1 to 7 means the afternoon or evening.
BARE_HOUR = re.compile(
    r"\b(?:after|before|by|around|at|till|until|from|post|past)\s+(\d{1,2})(?::\d\d)?\b"
    r"(?!\s*(?:days?|din|hours?|minutes?|mins?|st|nd|rd|th|[/.:-]?\d))",
    re.I,
)

_NEG_AFTER = re.compile(
    r"\W*(?:ko |ke din |को |is |will |work\w* |slot |mein |में )?"
    r"(?:nahi|nahin|nhi|mat|not|won'?t|doesn'?t|नहीं|मत|வேண்டாம்|முடியாது|இல்லை)",
    re.I,
)
_NEG_BEFORE = re.compile(
    r"(?:\bnot(?: on| in the| in)?|\bexcept|\bno|\bcan'?t(?: do| on)?|\bdon'?t (?:come|deliver)(?: on| in the)?)\s*$",
    re.I,
)
_PAST = re.compile(
    r"(?:nahi|nahin|nhi|नहीं) (?:th[aei]\b|था|थी|थे|aay[ae]|आया|आए)|\baay[ae] th[aei]\b|आए थे", re.I
)
_CHOICE = re.compile(r"\b(?:or|ya|and|aur)\b|या|और|அல்லது", re.I)
_CLAUSE = re.compile(r"[,.;।!?\n]")


@dataclass(frozen=True)
class When:
    day: date | None = None
    slot: str | None = None
    ambiguous: bool = False


def _negated(text: str, start: int, end: int) -> bool:
    return bool(_NEG_AFTER.match(text, end) or _NEG_BEFORE.search(text[:start]))


def _clause(text: str, start: int, end: int) -> str:
    left = max((m.end() for m in _CLAUSE.finditer(text, 0, start)), default=0)
    right = _CLAUSE.search(text, end)
    return text[left : right.start() if right else len(text)]


def _day_hits(text: str, today: date, numeric: bool) -> list[tuple[int, int, date]]:
    hits: list[tuple[int, int, date]] = []
    taken: list[tuple[int, int]] = []

    def add(start: int, end: int, day: date) -> None:
        if not any(start < e and s < end for s, e in taken):
            taken.append((start, end))
            hits.append((start, end, day))

    for match in ISO.finditer(text):
        try:
            add(*match.span(), date(*map(int, match.groups())))
        except ValueError:
            pass
    if numeric:
        for pattern, day_at, month_at in ((DAY_MONTH, 1, 2), (MONTH_DAY, 2, 1)):
            for match in pattern.finditer(text):
                month = MONTHS.index(match.group(month_at)[:3].lower()) + 1
                if day := _near(int(match.group(day_at)), month, today):
                    add(*match.span(), day)
        for match in SLASH.finditer(text):
            if day := _near(int(match.group(1)), int(match.group(2)), today):
                add(*match.span(), day)
        for match in DAY_ONLY.finditer(text):
            if day := _next_day_number(int(match.group(1)), today):
                add(*match.span(), day)
        for match in IN_DAYS.finditer(text):
            raw = match.group(1).lower()
            add(*match.span(), today + timedelta(days=NUMBER_WORDS.get(raw) or int(raw)))
    for pattern, offset in OFFSETS:
        for match in pattern.finditer(text):
            if match.group().lower() in {"kal", "कल"} and _PAST.search(
                _clause(text, *match.span())
            ):
                continue  # "kal ghar pe nahi tha" means yesterday
            add(*match.span(), today + timedelta(days=offset))
    for weekday, pattern in enumerate(WEEKDAYS):
        for match in pattern.finditer(text):
            ahead = (weekday - today.weekday()) % 7
            if re.search(r"next\s*$", text[: match.start()], re.I) and ahead == 0:
                ahead = 7
            add(*match.span(), today + timedelta(days=ahead))
    return sorted(hits)


def day_spans(text: str) -> list[tuple[int, int]]:
    """Where a day is named in words, such as "kal" or "monday". Bare numbers do not count."""
    patterns = [pattern for pattern, _ in OFFSETS] + WEEKDAYS
    return sorted(match.span() for pattern in patterns for match in pattern.finditer(text))


def _near(day: int, month: int, today: date) -> date | None:
    for year in (today.year, today.year + 1):
        try:
            value = date(year, month, day)
        except ValueError:
            return None
        if value >= today - timedelta(days=60):
            return value
    return None


def _next_day_number(day: int, today: date) -> date | None:
    for ahead in range(0, 31):
        if (today + timedelta(days=ahead)).day == day:
            return today + timedelta(days=ahead)
    return None


def _slot_hits(text: str, numeric: bool) -> list[tuple[int, int, str]]:
    hits = [(*m.span(), slot) for slot, pattern in SLOTS.items() for m in pattern.finditer(text)]
    # "before noon" is a morning phrase that contains an afternoon word.
    hits = [h for h in hits if not any(o != h and o[0] <= h[0] and h[1] <= o[1] for o in hits)]
    if not hits:
        for match in CLOCK.finditer(text):
            hour, unit = int(match.group(1)) % 12, match.group(2).lower()
            if unit.startswith("p") or (not unit.startswith("a") and hour < 7):
                hour += 12
            slot = "morning" if hour < 12 else "afternoon" if hour < 16 else "evening"
            hits.append((*match.span(), slot))
    if not hits and numeric:
        for match in BARE_HOUR.finditer(text):
            hour = int(match.group(1))
            if 1 <= hour <= 12:
                hour += 12 if hour < 8 else 0
                slot = "morning" if hour < 12 else "afternoon" if hour < 16 else "evening"
                hits.append((*match.span(), slot))
    return sorted(hits)


def _choose[T](text: str, hits: list[tuple[int, int, T]]) -> tuple[T | None, bool]:
    kept = [hit for hit in hits if not _negated(text, hit[0], hit[1])]
    if not kept:
        return None, False
    if len({value for _, _, value in kept}) == 1:
        return kept[-1][2], False
    if _CHOICE.search(text[kept[-2][1] : kept[-1][0]]):
        return None, True
    return kept[-1][2], False


def parse_when(text: str, today: date, numeric: bool = True) -> When:
    """`numeric=False` ignores bare numbers, which in an address are house or street numbers."""
    lowered = text.lower()
    day, day_unclear = _choose(lowered, _day_hits(lowered, today, numeric))
    slot, slot_unclear = _choose(lowered, _slot_hits(lowered, numeric))
    return When(day, slot, day_unclear or slot_unclear)
