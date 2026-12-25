"""Brand settings change what the agent offers, never the safety rules."""

import pytest
from sqlalchemy import select, update

from app.core.database import run_db
from app.models import BrandSettings, Customer, Message, Shipment
from app.rules.brand import ACTIONS, LANGUAGES, BrandRules
from app.services import brands
from app.services.outreach import run_outreach_batch
from tests.unit.test_agent import AWB, freeze, start  # noqa: F401 - fixtures
from tests.unit.test_outreach import fake  # noqa: F401 - fixture


async def configure(**changes) -> None:
    def save(session) -> None:
        brand = session.scalar(select(Shipment.brand).limit(1))
        brands.save(session, brand, BrandRules(**changes), "Fatima")

    await run_db(save)


async def test_prepaid_off_offers_cash_and_a_slot(start) -> None:  # noqa: F811
    chat = await start("COD_NOT_READY")
    await configure(actions=("reattempt", "address_update", "rto"))
    reply = await chat.say("I want to pay online")
    assert "isn't available" in reply and "cash" in reply
    await chat.say("yes")
    assert chat.shipment["payment_mode"] == "COD"
    await chat.say("tomorrow evening")
    await chat.say("yes")
    assert chat.shipment["status"] == "REATTEMPT_SCHEDULED"


@pytest.mark.parametrize(
    ("off", "text"),
    [("rto", "cancel it, I don't want it"), ("reattempt", "tomorrow evening")],
)
async def test_other_blocked_actions_go_to_the_desk(start, off, text) -> None:  # noqa: F811
    chat = await start()
    await configure(actions=tuple(a for a in ACTIONS if a != off))
    await chat.say(text)
    await chat.say("yes")
    _, case = await chat.row()
    assert (case.status, case.escalation_reason) == ("escalated", "not_allowed_for_brand")
    assert chat.shipment["status"] == "NDR"


async def test_setting_changed_before_the_yes_blocks_the_write(start) -> None:  # noqa: F811
    chat = await start()
    await chat.say("tomorrow evening")
    await configure(actions=("address_update",))
    await chat.say("yes")
    assert not chat.fake.events(AWB)


async def test_stop_always_works(start) -> None:  # noqa: F811
    chat = await start()
    await configure(actions=("prepaid",), languages=("en",), tone="formal")
    await chat.say("STOP")
    assert chat.shipment["opted_out"]


async def test_language_falls_back_to_one_the_brand_uses(start) -> None:  # noqa: F811
    chat = await start(language="ta")
    await configure(languages=("en", "hi"))
    assert "Just to confirm" in await chat.say("நாளை மாலை")
    assert (await chat.row())[0].language == "en"


async def test_tone_and_hints_shape_the_first_message(fake) -> None:  # noqa: F811
    await configure(tone="formal", languages=("en", "ta"))
    await run_db(lambda s: s.execute(update(Customer).values(preferred_language=None)))
    await run_db(run_outreach_batch)
    text = await run_db(lambda s: s.scalar(select(Message.body)))
    assert text.startswith("Dear ")
    assert "தமிழிலும்" in text and "हिंदी" not in text


async def test_formal_sign_off_follows_a_booking(start) -> None:  # noqa: F811
    chat = await start()
    await configure(tone="formal")
    await chat.say("tomorrow evening")
    assert (await chat.say("yes")).endswith("Thank you for your cooperation.")


def test_defaults_allow_everything() -> None:
    rules = brands.rules_from(None)
    assert (rules.actions, rules.languages, rules.voice_call) == (ACTIONS, LANGUAGES, False)
    row = BrandSettings(tone="standard", actions=["rto"], languages=["ta"], voice_call=True)
    assert brands.rules_from(row).reply_language("en") == "ta"
