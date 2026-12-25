"""The live scenarios with the model switched off: a Gemini outage must not cause a wrong write.

Scenarios the rules cannot understand alone may stay unresolved, but they are listed here so
that losing or gaining coverage is always a visible decision.
"""

import importlib.util
from pathlib import Path

import pytest

from app.agent.conversation.state import State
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
