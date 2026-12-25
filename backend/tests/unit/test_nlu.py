import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from app.agent.intent import IntentName
from app.agent.intent import rules as intent_rules
from app.agent.nlu.address import parse_address
from app.agent.nlu.dates import parse_when
from app.agent.nlu.redact import redact

FRI = date(2026, 12, 25)
GOLD = [
    json.loads(line)
    for line in (Path(__file__).parents[3] / "reference/sample_conversations.jsonl")
    .read_text(encoding="utf-8")
    .splitlines()
]
EXPECTED = {
    "reattempt": "reschedule",
    "address_update": "address_update",
    "prepaid": "prepaid",
    "rto": "refusal",
    "opt_out": "opt_out",
    "no_promise": "discount_or_refund",
    "close_politely": "abuse",
    "redirect": "off_topic",
}


@pytest.mark.parametrize(
    "row", [r for r in GOLD if r["customer_turns"]], ids=lambda r: r["conversation_id"]
)
def test_gold_first_turn_without_any_model(row) -> None:
    gold = row["gold"]
    got, _ = intent_rules.read(row["customer_turns"][0], FRI)
    assert got.name == EXPECTED[gold["action"]]
    assert got.language in (row["language"], None)
    if gold["action"] == "reattempt":
        assert (got.date, got.slot) == (FRI + timedelta(gold["day_offset"]), gold["slot"])
    if gold["action"] == "address_update":
        pin = gold["must_reject_pincode"] or gold["pincode"]
        want = {"line1": gold["line1"], "landmark": gold["landmark"], "pincode": pin}
        assert got.address == want


@pytest.mark.parametrize(
    ("text", "day", "slot"),
    [
        ("kal nahi, parso shaam ko aana", 27, "evening"),
        ("kal ghar pe nahi tha, aaj raat aa jao", 25, "evening"),
        ("not in the morning, evening please", None, "evening"),
        ("28 Dec after 5 pm", 28, "evening"),
        ("monday subah", 28, "morning"),
        ("I was out today, come tomorrow at 11 am", 26, "morning"),
        ("kal ya parso", None, None),
        ("tomorrow, preferably before noon", 26, "morning"),
        ("tomorrow after lunch", 26, "afternoon"),
        ("நாளைக்கு 5 மணி", 26, "evening"),
    ],
)
def test_when(text, day, slot) -> None:
    when = parse_when(text, FRI)
    assert (when.day.day if when.day else None, when.slot) == (day, slot)


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("stop messaging me you idiots", "opt_out"),
        ("please stop", "opt_out"),
        ("don't text me again", "opt_out"),
        ("message mat bhejo", "opt_out"),
        ("मैसेज भेजना बंद करो", "opt_out"),
        ("மெசேஜ் அனுப்ப வேண்டாம்", "opt_out"),
        ("You people are useless idiots, stop wasting my time", "abuse"),
        ("Yes, correct", "confirm"),
        ("ji haan bilkul sahi hai", "confirm"),
        ("ஆமாம்", "confirm"),
        ("nahi", "deny"),
        ("No that's wrong", "deny"),
        ("don't cancel, I want it", "reschedule"),
        ("haan chahiye", "reschedule"),
        ("phone band tha", "unclear"),
        ("bhai mujhe ab iski zaroorat nahi hai, return kar do", "refusal"),
    ],
)
def test_intents(text, name) -> None:
    assert intent_rules.read(text, FRI)[0].name == IntentName(name)


@pytest.mark.parametrize(
    ("text", "line1", "landmark", "pincode"),
    [
        (
            "My new address is 22/7 MG Road, behind City Mall, Pune - 411 021",
            "22/7 MG Road",
            "City Mall",
            "411021",
        ),
        (
            "मेरा पता मकान नंबर 12, गली 4, नेहरू नगर, शिव मंदिर के पास, पिनकोड 110016 है",
            "मकान नंबर 12, गली 4, नेहरू नगर",
            "शिव मंदिर",
            "110016",
        ),
        (
            "flat 5 rose apartment near dmart pin 400021 mobile 9876543210",
            "flat 5 rose apartment",
            "dmart",
            "400021",
        ),
        (
            "I live at 7B Lake View Residency, near Shell petrol pump, 560037",
            "7B Lake View Residency",
            "Shell petrol pump",
            "560037",
        ),
    ],
)
def test_addresses(text, line1, landmark, pincode) -> None:
    got = parse_address(text)
    assert (got["line1"], got["landmark"], got["pincode"]) == (line1, landmark, pincode)


@pytest.mark.parametrize(
    "text",
    [
        "haan pakka",
        "pakka bhai",
        "ji zaroor",
        "ok done",
        "yes definitely",
        "of course",
        "yes that works for me",
        "haan ji book kar do",
        "chalega",
        "हाँ पक्का",
        "जी ज़रूर",
        "कन्फर्म कर दें",
        "கண்டிப்பாக",
        "சரிங்க",
        "aama kandippa",
        "seri pannunga",
    ],
)
def test_ways_to_say_yes(text) -> None:
    reading, strong = intent_rules.read(text, FRI)
    assert (reading.name, strong) == (IntentName.CONFIRM, True)


@pytest.mark.parametrize(
    "text",
    [
        "not sure",
        "ok wait",
        "haan ruko",
        "haan lekin address galat hai",
        "ok let me think",
        "yes but not tomorrow",
        "pakka nahi",
        "bilkul nahi",
        "ho",
        "bhai",
        "ज़रूर नहीं",
        "ok but call me first",
        "do it for free",
    ],
)
def test_hesitation_is_never_a_yes(text) -> None:
    assert intent_rules.read(text, FRI)[0].name != IntentName.CONFIRM


def test_no_gold_address_survives_redaction() -> None:
    rows = [r for r in GOLD if r["gold"]["action"] == "address_update"]
    for row in rows:
        safe = redact(row["customer_turns"][0]).lower()
        for secret in (row["gold"]["line1"], row["gold"]["landmark"], row["gold"]["pincode"][:5]):
            for part in secret.lower().replace(",", " ").split():
                if len(part) > 3 and part not in {"flat", "house"}:
                    assert part not in safe, (part, safe)


def test_redacts_phone_known_values_and_numbers() -> None:
    safe = redact("Hi Sneha here, call 98765 43210, order 1234567", ["Sneha Yadav", "Sneha"])
    assert "Sneha" not in safe and "43210" not in safe and "1234567" not in safe


def test_ordinary_text_is_left_readable() -> None:
    assert redact("parso shaam ko bhej do") == "parso shaam ko bhej do"


@pytest.mark.parametrize(
    "text",
    [
        "Quit messaging me",
        "no more messages please",
        "stop spamming me",
        "take me off your list",
        "ab dobara msg mat karna",
        "band karo ye msg",
        "मुझे दोबारा मैसेज मत भेजना",
        "எனக்கு மெசேஜ் அனுப்பாதீங்க",
    ],
)
def test_every_way_of_saying_stop_is_decided_without_the_model(text) -> None:
    reading, strong = intent_rules.read(text, FRI)
    assert (reading.name, strong) == (IntentName.OPT_OUT, True)


@pytest.mark.parametrize(
    "text",
    [
        "I did not get any message from you",
        "message me tomorrow",
        "don't stop, I want it",
        "no text came to my phone",
        "aapka message nahi mila",
        "मुझे कोई मैसेज नहीं मिला",
    ],
)
def test_talking_about_messages_is_not_stop(text) -> None:
    assert intent_rules.read(text, FRI)[0].name != IntentName.OPT_OUT


@pytest.mark.parametrize(
    ("text", "day", "slot"),
    [
        ("main abhi office mein hu, kal 11 baje aa jana", 26, "morning"),
        ("Not tomorrow. The day after, early in the day.", 27, "morning"),
        ("the day after tomorrow, any time after 6", 27, "evening"),
        ("tmrw mornin pls", 26, "morning"),
        ("velli kizhamai kaalai", 25, "morning"),
    ],
)
def test_dates_from_the_independent_evaluation(text, day, slot) -> None:
    reading, _ = intent_rules.read(text, FRI)
    assert (reading.name, reading.date.day, reading.slot) == (IntentName.RESCHEDULE, day, slot)
