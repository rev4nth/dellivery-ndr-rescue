"""The live scenarios with the model switched off: a Gemini outage must not cause a wrong write.

Scenarios the rules cannot understand alone may stay unresolved, but they are listed here so
that losing or gaining coverage is always a visible decision.
"""

import importlib.util
from datetime import date
from pathlib import Path

import pytest

from app.agent.conversation.state import State
from app.agent.intent import IntentName, rules
from tests.unit.test_agent import AWB, start  # noqa: F401 - fixture

PATH = Path(__file__).parents[3] / "evaluation/scripts/live_eval.py"
spec = importlib.util.spec_from_file_location("live_eval", PATH)
live = importlib.util.module_from_spec(spec)
spec.loader.exec_module(live)

NEEDS_MODEL: set[str] = set()


@pytest.fixture
def freeze():
    """Scenarios are written relative to the real date, so the clock is left alone."""


@pytest.mark.parametrize("scenario", live.SCENARIOS, ids=lambda s: s[0])
async def test_without_model(start, scenario) -> None:  # noqa: F811
    name, reason, language, turns, check = scenario
    chat = await start(reason, language)
    replies = [await chat.say(turn) for turn in turns]
    shipment = {"payment_link": None, **chat.shipment}
    shipment["timeline"] = [{"event": event} for event in chat.fake.events(AWB)]
    if name in NEEDS_MODEL:
        assert (await chat.row())[0].state != State.RTO_CONFIRMED
        assert not chat.fake.events(AWB), "an unresolved conversation must not write"
    else:
        assert check(shipment, replies), replies


@pytest.mark.parametrize(
    "text",
    [
        "हाँ, यही ठीक रहेगा",
        "जी हाँ वही समय अच्छा है",
        "haan yehi theek rahega",
        "haan bhai wahi time sahi hai",
        "yes that will be fine",
        "yep that works for me, thank you so much",
        "ok sounds good to me",
        "ஆமாம் அதுவே சரியா இருக்கும்",
        "ஆமா அப்படியே பண்ணுங்க",
        "aama adhe neram sari",
    ],
)
def test_a_yes_with_agreeing_words_needs_no_model(text) -> None:
    reading, strong = rules.read(text, date(2026, 12, 26))
    assert (reading.name, strong) == (IntentName.CONFIRM, True)


@pytest.mark.parametrize(
    "text",
    [
        "yes but make it morning",
        "yes, not evening though",
        "ok wait",
        "ok will that be fine?",
        "yes that day is not fine",
        "yes later",
        "yes cancel it",
        "haan par address galat hai",
        "haan bhej do",
        "haan lekin subah",
        "हाँ लेकिन सुबह",
        "हाँ भेज दो",
        "हाँ पर वह समय नहीं",
        "ஆமா ஆனா காலையில",
        "ஆமா அனுப்புங்க",
        "that will be fine is it",
        "my address is correct",
    ],
)
def test_anything_more_than_agreement_is_not_a_plain_yes(text) -> None:
    assert rules.read(text, date(2026, 12, 26))[0].name is not IntentName.CONFIRM
