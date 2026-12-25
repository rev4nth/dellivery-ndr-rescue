"""Parse a corrected address locally. Addresses must never reach a third-party model."""

import re

from app.agent.nlu.dates import SLOTS, day_spans
from app.agent.nlu.vocabulary import COMMON
from app.agent.nlu.words import INDIC, words

ADDRESS_WORDS = re.compile(
    r"\b(?:flat|house|plot|door|h\.? ?no|hno|makaa?n|gali|street|st|road|rd|nagar|sector|colony|lane|"
    r"cross|apartments?|apts?|layout|block|floor|phase|building|bldg|society|towers?|villa|enclave|"
    r"vihar|extension|extn|stage|chowk|marg|puram|salai|theru|mohalla|residency|heights|bagh|"
    r"ghar no|room|shop|ward|village|gaon)\b"
    # "main" alone is Hindi for "I".
    r"|\b\d+(?:st|nd|rd|th)? main\b|\bmain (?:road|rd|street|st|bazaa?r|gate|market)\b"
    r"|मकान|गली|सड़क|नगर|सेक्टर|फ्लैट|कॉलोनी|मोहल्ला|रोड|घर नंबर|प्लॉट|अपार्टमेंट|विहार"
    r"|தெரு|சாலை|நகர்|வீடு|வீட்டு|பிளாட்|கதவு|அடுக்கு|குடியிருப்பு",
    re.I,
)
_PIN_WORD = r"(?:pin ?-?code|postal code|zip|pin|पिन ?कोड|पिन|பின்கோடு|பின் ?கோடு|அஞ்சல் குறியீடு)"
PIN_LABELLED = re.compile(
    rf"{_PIN_WORD}\s*(?:is|hai|no\.?|number|:|-|है|=)*\s*(\d[\d ]{{1,8}}\d)(?!\d)", re.I
)
PIN_BARE = re.compile(r"(?<![\d/-])(\d{3} \d{3}|\d{5,7})(?![\d/])")
PHONE = re.compile(r"(?<!\d)(?:\+?91[ -]?)?[6-9]\d{4}[ -]?\d{5}(?!\d)")

_EDGE = r"[,.;।\n]"
_BEFORE_WORDS = (
    r"near(?: to| by)?|across(?: from)?|opposite(?: to)?|opp\.?|behind|beside|next to|adjacent to|in front of|"
    r"land ?mark(?: is| hai)?|लैंडमार्क(?: है)?|லேண்ட்மார்க்|அடையாளம்"
)
LANDMARK_BEFORE = re.compile(rf"(?:\b|(?<=\s))(?:{_BEFORE_WORDS})\s*[:\-]?\s*([^,;।\n]+)", re.I)
LANDMARK_AFTER = re.compile(
    r"([^,.;।\n]+?)\s*(?:\bke (?:paas|pass|saamne|samne|peeche|piche|bagal mein|najdeek|nazdeek)\b"
    r"|के (?:पास|सामने|पीछे|बगल में|नज़दीक|नजदीक)"
    r"|(?:க்கு )?(?:அருகில்|பக்கத்தில்|எதிரில்|பின்னால்|அருகே)|\bpakkathil\b|\barugil\b)",
    re.I,
)
LEAD_IN = re.compile(
    r"^\W*(?:(?:(?:i|we)(?: am|'m| are)? (?:live |stay |living |staying |located )?(?:at|in|on)|yes|haan|ok|sorry|the|my|full|new|correct|right|complete|actual|it'?s|it is|is|"
    r"address|pata|mera|meri|naya|sahi|poora|pura|hai|house no|deliver(?: it)? to|please|update|to|"
    r"change|use|this|मेरा|नया|सही|पूरा|पता|है|हाँ|यह|एड्रेस|என்|சரியான|புதிய|முழு|முகவரி)"
    rf"(?![\w{INDIC}])"
    r"[\s:,\-]*)+(?=\S)",
    re.I,
)
TRAILING = re.compile(r"[\s,;:\-]+(?:hai|है|and|aur|और|mein|में|please|pls)?[\s,;:.\-]*$", re.I)
CITY = re.compile(
    r"\b(delhi|new delhi|lucknow|jaipur|mumbai|pune|hyderabad|bengaluru|bangalore|chennai|"
    r"coimbatore|patna)\b(?=\s*(?:[,.\-]|$))",
    re.I,
)
CITY_ALIASES = {"bangalore": "Bengaluru", "new delhi": "Delhi"}


# "11 baje", "5 pm", "24 tarikh": digits that belong to a time, not to a house.
_TIME_DIGITS = re.compile(
    r"\b\d{1,2}(?::\d\d)?\s*(?:am|pm|a\.m|p\.m|baje|bajay|o'?clock|tarikh|taarikh|ko|days?|din|"
    r"st|nd|rd|th|बजे|तारीख|दिन|மணி|தேதி|நாள்)(?![\w])",
    re.I,
)


def _has_house_digit(text: str) -> bool:
    return any(ch.isdigit() for ch in _TIME_DIGITS.sub(" ", text))


_UNIT = r"flat|house|plot|door|room|shop|office|ghar|makaa?n|tower|block|building|h\.?"
_NUMBERED = r"(?:\s*(?:no|number|num|nambar|numbar)\b\.?)?"
# "house number is B-22": the words around the number are not part of the address.
_HOUSE_IS = re.compile(rf"\b(?:house|ghar|makaa?n){_NUMBERED}\s+(?:is|hai)\s+(?=\S*\d)", re.I)
_UNIT_IS = re.compile(
    rf"\b(flat|plot|door|room|shop|office){_NUMBERED}\s+(?:is|hai)\s+(?=\S*\d)", re.I
)
_IS_AFTER = re.compile(r"(?<=\d)([A-Za-z]?)\s+(?:hai|है|ஆகும்)(?=\s*(?:[,.;।]|$))", re.I)
_STARTS = re.compile(rf"\b(?:{_UNIT}){_NUMBERED}\s*[:#-]?\s*(?=[A-Za-z]{{0,2}}-?\d)|\S*\d", re.I)
_REQUEST = words(
    r"deliver(?:y|ed)?|send|come|bring|schedule|reschedule|drop(?: it)?|bhej\w*|aa ?jao|aa ?jana|aana",
    r"de dena|laana|lana|vaanga|anuppu\w*",
    r"भेज[^\s]*|आ जाइए|आइए|आना|डिलीवर[^\s]*|डिलीवरी|लाना",
    r"அனுப்பு|வாங்க|வாருங்கள்|வரவும்|டெலிவரி",
)
_JOIN = re.compile(r"(\s*[,;।\n]\s*|\.\s+|\s+(?:and also|and|also|aur|और|मेहरबानी|மற்றும்)\s+)", re.I)


def _asks_for_delivery(text: str) -> bool:
    """A day with a time slot, or a delivery verb with either: "monday morning", "kal bhejna".

    A weekday alone is kept, because Somwar Peth and Budhwar Peth are real places.
    """
    lowered = text.lower()
    day = bool(day_spans(lowered))
    slot = any(pattern.search(lowered) for pattern in SLOTS.values())
    return (day and slot) or (bool(_REQUEST.search(text)) and (day or slot))


def _without_requests(text: str) -> str:
    """Remove "... and deliver monday morning" so that it cannot end up on the parcel label."""
    pieces = _JOIN.split(text)
    kept = pieces[0]
    if not _has_house_digit(kept) and _asks_for_delivery(kept):
        kept = ""
    for joint, piece in zip(pieces[1::2], pieces[2::2], strict=True):
        house = _has_house_digit(piece)
        if not house and (_asks_for_delivery(piece) or not piece.strip()):
            continue
        # "Flat 2 and 3" stays as typed; a dropped neighbour leaves a comma at most.
        kept = f"{kept}{joint}{piece}" if kept.strip() else piece
    # The request can also follow the address without a comma: "88 Lake Road monday morning".
    for start, _ in day_spans(kept.lower()):
        if _has_house_digit(kept[:start]) and _asks_for_delivery(kept[start:]):
            return kept[:start]
    return kept


def _has_a_name(text: str) -> bool:
    """A word that is not everyday language, such as "Skyline": probably a building or street."""
    return any(word not in COMMON for word in re.findall(r"[a-z]{4,}", text.lower()))


def _without_lead_in(text: str) -> str:
    """Drop "send it to", "main rehta hoon" and the like, but only if every word is ordinary."""
    start = _STARTS.search(text)
    if start is None or start.start() == 0:
        return text
    before = re.findall(r"[^\W\d_]+(?:'[a-z]+)?", text[: start.start()].lower())
    return text[start.start() :] if all(word in COMMON for word in before) else text


def looks_like_address(text: str) -> bool:
    """Deliberately broad: a false positive only means the model sees less."""
    return bool(
        ADDRESS_WORDS.search(text)
        or PIN_LABELLED.search(text)
        or LANDMARK_BEFORE.search(text)
        or LANDMARK_AFTER.search(text)
        or re.search(r"\b[A-Za-z]{0,2}-?\d+[A-Za-z]?\s*,\s*\S", text)
    )


def find_pincode(text: str) -> tuple[str | None, str]:
    """Return the pincode as typed (even if malformed) and the text without it."""
    without_phone = PHONE.sub(" ", text)
    match = PIN_LABELLED.search(without_phone)
    if match is None:
        found = list(PIN_BARE.finditer(without_phone))
        match = found[-1] if found else None
    if match is None:
        return None, without_phone
    rest = without_phone[: match.start()] + " , " + without_phone[match.end() :]
    return match.group(1).replace(" ", ""), rest


def parse_address(text: str, awaiting: str | None = None) -> dict[str, str]:
    """Extract line1, landmark, pincode and city. Only fields that are present are returned.

    `awaiting` is the field we asked for, or "address" when the opening message asked for all.
    """
    fields: dict[str, str] = {}
    pincode, rest = find_pincode(text)
    if pincode:
        fields["pincode"] = pincode
    rest = re.sub(rf"\b{_PIN_WORD}\b", " ", rest, flags=re.I)

    rest = re.sub(
        r"\b(?:mobile|phone|contact|mob|ph)(?: (?:no|number))?\b\.?", " ", rest, flags=re.I
    )

    if match := LANDMARK_BEFORE.search(rest) or LANDMARK_AFTER.search(rest):
        value = _clean(_without_requests(match.group(1)))
        if value:
            fields["landmark"] = value
        rest = rest[: match.start()] + " , " + rest[match.end() :]
    if match := CITY.search(rest):
        name = match.group(1).lower()
        fields["city"] = CITY_ALIASES.get(name, name.title())
        rest = re.sub(rf"[,\s]*\b{re.escape(match.group(1))}\b(?=\s*(?:[,.\-]|$))", " , ", rest)

    line1 = _line1(rest)
    # A landmark or pincode next to it also shows that "7 Hill View" is an address line.
    support = ADDRESS_WORDS.search(line1) or "," in line1 or fields.keys() & {"landmark", "pincode"}
    named = re.search(rf"[^\W\d_]{{3,}}|[{INDIC}]{{2,}}", line1)
    if _has_house_digit(line1) and support and named:
        fields["line1"] = line1
    elif awaiting == "line1" and any(ch.isdigit() for ch in line1):
        fields["line1"] = line1
    elif awaiting == "address" and _has_house_digit(line1) and _has_a_name(line1):
        fields["line1"] = line1
    elif awaiting == "landmark" and "landmark" not in fields and len(_clean(rest)) >= 3:
        fields["landmark"] = _clean(LEAD_IN.sub("", rest))
    return fields


def _line1(rest: str) -> str:
    """Drop sentences such as "The address is wrong." that come before the address itself."""
    pieces = re.split(r"(?<=\S{3})(?<!No)(?<!no)[.:!?]\s+|।\s*", rest)
    start = next((i for i, piece in enumerate(pieces) if re.search(r"\d", piece)), len(pieces))
    kept = []
    for piece in pieces[start:]:
        if kept and not re.search(r"\d", piece) and not ADDRESS_WORDS.search(piece):
            break
        kept.append(piece)
    line = LEAD_IN.sub("", _without_requests(". ".join(kept)))
    line = _UNIT_IS.sub(lambda m: f"{m[1]} ", _HOUSE_IS.sub("", line))
    return _clean(_IS_AFTER.sub(r"\1", _without_lead_in(line)))


def _clean(value: str) -> str:
    value = re.sub(r"\s+", " ", value)
    value = re.sub(r"(?:\s*,\s*)+", ", ", value).strip(" ,;:.-।")
    return TRAILING.sub("", value + " ").strip(" ,;:.-।")
