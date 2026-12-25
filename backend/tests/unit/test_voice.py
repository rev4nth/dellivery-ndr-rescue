from datetime import timedelta

import pytest
from sqlalchemy import select, update

from app.agent.llm import LlmRouter
from app.core.clock import utcnow
from app.core.database import run_db
from app.core.errors import AppError
from app.models import BackgroundJob, Conversation, Message, NdrCase, TimelineEvent, VoiceCall
from app.services import voice
from app.services.conversations import handle_customer_message
from app.services.outreach import run_escalation_batch, run_outreach_batch, run_reminder_batch
from tests.unit.test_agent import AWB, freeze, start  # noqa: F401 - fixtures
from tests.unit.test_brands import configure
from tests.unit.test_outreach import fake, later  # noqa: F401 - fixtures

NO_LLM = LlmRouter(None, [], 1)


async def call(chat) -> str:
    await run_db(lambda s: voice.request(s, chat.id, "Fatima"))
    return await run_db(lambda s: voice.answer(s, chat.id))


async def talk(chat, text: str) -> str:
    replies = await handle_customer_message(chat.id, text, chat.client, NO_LLM, channel="voice")
    return await run_db(lambda s: voice.spoken(s, chat.id, replies))


async def events() -> list[str]:
    return await run_db(
        lambda s: list(
            s.scalars(select(TimelineEvent.event_type).order_by(TimelineEvent.created_at))
        )
    )


async def test_a_call_can_book_a_slot(start) -> None:  # noqa: F811
    chat = await start()
    assert "calling about" in await call(chat)
    assert "evening" in await talk(chat, "tomorrow evening")
    await talk(chat, "yes")
    await run_db(lambda s: voice.hang_up(s, chat.id))
    assert chat.fake.events(AWB).count("REATTEMPT_SCHEDULED") == 1
    seen = await events()
    assert {"call_started", "call_answered", "call_completed"} <= set(seen)
    metas = await run_db(lambda s: list(s.scalars(select(Message.meta))))
    assert metas.count({"channel": "voice"}) == 5


async def test_the_call_uses_the_chosen_language(start) -> None:  # noqa: F811
    chat = await start()
    await run_db(lambda s: voice.request(s, chat.id, "Fatima"))
    assert "அழைக்கிறேன்" in await run_db(lambda s: voice.answer(s, chat.id, "ta"))


async def test_an_address_is_never_spoken(start) -> None:  # noqa: F811
    chat = await start("ADDRESS_ISSUE")
    first = await call(chat)
    assert "type the address" in first
    said = await talk(chat, "flat 12 MG Road, near City Mall, 411021")
    assert "411021" not in said and "MG Road" not in said and "screen" in said


async def test_payment_link_is_not_read_out(start) -> None:  # noqa: F811
    chat = await start("COD_NOT_READY")
    await call(chat)
    await talk(chat, "I want to pay online")
    said = await talk(chat, "yes")
    assert "http" not in said and "payment link" in said


async def test_stop_works_on_a_call_and_blocks_new_ones(start) -> None:  # noqa: F811
    chat = await start()
    await call(chat)
    await talk(chat, "stop")
    await run_db(lambda s: voice.hang_up(s, chat.id))
    with pytest.raises(AppError):
        await run_db(lambda s: voice.request(s, chat.id, "Fatima"))


async def test_only_one_call_at_a_time_and_none_during_takeover(start) -> None:  # noqa: F811
    chat = await start()
    await run_db(lambda s: voice.request(s, chat.id, "Fatima"))
    with pytest.raises(AppError):
        await run_db(lambda s: voice.request(s, chat.id, "Fatima"))
    await run_db(lambda s: s.execute(update(Conversation).values(human_takeover=True)))
    with pytest.raises(AppError):
        await run_db(lambda s: voice.answer(s, chat.id))


async def silent_until_escalation() -> None:
    await run_db(run_outreach_batch)
    await later()
    await run_db(run_reminder_batch)
    await later()


async def test_silent_customer_is_called_once_then_goes_to_the_desk(fake) -> None:  # noqa: F811
    await configure(voice_call=True)
    await silent_until_escalation()
    assert await run_db(run_escalation_batch) == 0
    assert await run_db(lambda s: s.scalar(select(VoiceCall.status))) == "ringing"
    past = utcnow() - timedelta(minutes=1)
    await run_db(lambda s: s.execute(update(VoiceCall).values(ring_until=past)))
    await run_db(voice.close_stale_calls)
    await run_db(lambda s: s.execute(update(BackgroundJob).values(run_after=past)))
    assert await run_db(run_escalation_batch) == 1
    case = await run_db(lambda s: s.scalar(select(NdrCase)))
    assert case.escalation_reason == "no_reply_after_call"
    assert len(await run_db(lambda s: list(s.scalars(select(VoiceCall))))) == 1
    assert "call_missed" in await events()


async def test_no_call_unless_the_brand_wants_it(fake) -> None:  # noqa: F811
    await silent_until_escalation()
    assert await run_db(run_escalation_batch) == 1
    assert await run_db(lambda s: s.scalar(select(VoiceCall))) is None
