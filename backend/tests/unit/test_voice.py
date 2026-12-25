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


async def turn(chat, text: str) -> tuple[str, bool]:
    """One spoken turn exactly as the chat API runs it."""
    said = await run_db(lambda s: voice.wrap_up(s, chat.id, text))
    if said is None:
        replies = await handle_customer_message(chat.id, text, chat.client, NO_LLM, channel="voice")
        said = await run_db(lambda s: voice.after_turn(s, chat.id, replies, text))
    return said["speak"], said["end_call"]


async def status() -> str:
    return await run_db(lambda s: s.scalar(select(VoiceCall.status)))


@pytest.mark.parametrize(
    ("language", "ask", "yes", "end", "goodbye"),
    [
        ("en", "tomorrow evening", "yes", "no that's all", "Goodbye"),
        ("en", "tomorrow evening", "yes", "no thank you", "Goodbye"),
        ("en", "tomorrow evening", "yes", "ok bye", "Goodbye"),
        ("hi", "कल शाम", "हाँ", "नहीं, बस धन्यवाद", "नमस्ते"),
        ("hinglish", "kal shaam ko", "haan", "nahi bas shukriya", "Namaste"),
        ("ta", "நாளை மாலை", "ஆம்", "போதும் நன்றி", "வணக்கம்"),
    ],
)
async def test_the_call_ends_after_the_task(start, language, ask, yes, end, goodbye) -> None:  # noqa: F811
    chat = await start(language=language)
    await call(chat)
    assert (await turn(chat, ask))[1] is False
    said, over = await turn(chat, yes)
    assert not over and said.rstrip("?").endswith(
        ("help you with", "कर सकता हूँ", "kar sakta hoon", "வேண்டுமா")
    )
    said, over = await turn(chat, end)
    assert over and goodbye in said
    assert await status() == "completed"
    assert chat.fake.events(AWB) == ["REATTEMPT_SCHEDULED"]


async def test_yes_to_anything_else_continues_the_call(start) -> None:  # noqa: F811
    chat = await start()
    await call(chat)
    await turn(chat, "tomorrow evening")
    await turn(chat, "yes")
    assert await turn(chat, "yes") == ("Sure, what can I do for you?", False)
    said, over = await turn(chat, "change it to tomorrow morning")
    assert "Just to confirm" in said and not over
    said, _ = await turn(chat, "yes")
    assert "morning" in said and "anything else" in said
    assert (await turn(chat, "nothing else, thanks"))[1]
    assert chat.shipment["next_attempt"]["slot"] == "morning"


@pytest.mark.parametrize(
    "text", ["I'm busy, call me later", "bye", "abhi busy hoon baad mein baat karte hain"]
)
async def test_leaving_early_changes_nothing(start, text) -> None:  # noqa: F811
    chat = await start()
    await call(chat)
    await turn(chat, "tomorrow evening")
    said, over = await turn(chat, text)
    assert over and ("Nothing has been changed" in said or "change nahi hua" in said)
    assert chat.fake.events(AWB) == []


async def test_no_to_a_question_does_not_end_the_call(start) -> None:  # noqa: F811
    chat = await start()
    await call(chat)
    await turn(chat, "tomorrow evening")
    said, over = await turn(chat, "no")
    assert not over and "change" in said
    said, over = await turn(chat, "I'm busy tomorrow, come monday evening")
    assert not over and await status() == "answered"


@pytest.mark.parametrize(
    ("text", "words"),
    [("stop calling me", "opted out"), ("I want to talk to a person", "operations team")],
)
async def test_the_call_ends_when_the_agent_has_nothing_left_to_do(start, text, words) -> None:  # noqa: F811
    chat = await start()
    await call(chat)
    said, over = await turn(chat, text)
    assert over and words in said


async def test_the_call_ends_when_a_person_takes_over(start) -> None:  # noqa: F811
    from app.services import desk

    chat = await start()
    await call(chat)
    await run_db(lambda s: desk.take_over(s, chat.id, "Fatima"))
    said, over = await turn(chat, "tomorrow evening")
    assert over and "A person from Dellivery" in said


async def test_the_goodbye_fits_the_moment(start) -> None:  # noqa: F811
    chat = await start()
    await call(chat)

    async def view():
        return await run_db(lambda s: voice.view(s, s.get_one(Conversation, chat.id)))

    assert (
        "still there" in (await view())["still_there"] and "can't hear" in (await view())["goodbye"]
    )
    await turn(chat, "tomorrow evening")
    await turn(chat, "yes")
    assert (await view())["still_there"] == "" and "Thank you" in (await view())["goodbye"]


async def test_typed_chat_never_asks_for_anything_else(start) -> None:  # noqa: F811
    chat = await start()
    await chat.say("tomorrow evening")
    assert "anything else" not in await chat.say("yes")


async def test_goodbye_after_half_the_task_does_not_deny_it(start) -> None:  # noqa: F811
    chat = await start("ADDRESS_ISSUE")
    await call(chat)
    await turn(chat, "flat 12 MG Road, near City Mall, 411021")
    said, over = await turn(chat, "yes")
    assert "updated" in said and "anything else" not in said and not over  # a day is still open
    said, over = await turn(chat, "I'm driving, talk later")
    assert over and "Nothing has been changed" not in said


DONE = ["tomorrow evening", "yes"]


@pytest.mark.parametrize(
    ("reason", "turns", "ends", "events"),
    [
        # "Yes, bye" is a yes: the booking is made before the goodbye.
        ("CUSTOMER_NOT_REACHABLE", ["tomorrow evening", "yes, bye"], True, ["REATTEMPT_SCHEDULED"]),
        (
            "CUSTOMER_NOT_REACHABLE",
            ["kal shaam", "haan theek hai main phone rakhta hoon"],
            True,
            ["REATTEMPT_SCHEDULED"],
        ),
        ("CUSTOMER_NOT_REACHABLE", ["कल शाम", "हाँ ठीक है बाय"], True, ["REATTEMPT_SCHEDULED"]),
        ("CUSTOMER_NOT_REACHABLE", ["நாளை மாலை", "ஆம் பை பை"], True, ["REATTEMPT_SCHEDULED"]),
        ("REFUSED", ["I don't want it", "yes bye"], True, ["RTO_CONFIRMED"]),
        ("CUSTOMER_NOT_REACHABLE", ["tomorrow evening", "no bye"], True, []),
        ("CUSTOMER_NOT_REACHABLE", ["tomorrow evening", "thank you bye"], True, []),
        ("CUSTOMER_NOT_REACHABLE", ["wrong number"], True, []),
        # Ways to say "nothing else".
        ("CUSTOMER_NOT_REACHABLE", [*DONE, "okay"], True, ["REATTEMPT_SCHEDULED"]),
        (
            "CUSTOMER_NOT_REACHABLE",
            [*DONE, "no that's all thank you so much for your help"],
            True,
            ["REATTEMPT_SCHEDULED"],
        ),
        (
            "CUSTOMER_NOT_REACHABLE",
            [*DONE, "जी नहीं और कुछ नहीं चाहिए धन्यवाद"],
            True,
            ["REATTEMPT_SCHEDULED"],
        ),
        ("CUSTOMER_NOT_REACHABLE", [*DONE, "வேண்டாம்"], True, ["REATTEMPT_SCHEDULED"]),
        # These still need an answer, so the call goes on.
        (
            "CUSTOMER_NOT_REACHABLE",
            [*DONE, "thanks but when will he come"],
            False,
            ["REATTEMPT_SCHEDULED"],
        ),
        (
            "CUSTOMER_NOT_REACHABLE",
            [*DONE, "thanks but I don't want the parcel"],
            False,
            ["REATTEMPT_SCHEDULED"],
        ),
        ("CUSTOMER_NOT_REACHABLE", [*DONE, "yes one more thing"], False, ["REATTEMPT_SCHEDULED"]),
        ("CUSTOMER_NOT_REACHABLE", [*DONE, "cancel it"], False, ["REATTEMPT_SCHEDULED"]),
    ],
)
async def test_how_people_really_end_calls(start, reason, turns, ends, events) -> None:  # noqa: F811
    chat = await start(reason)
    await call(chat)
    for text in turns[:-1]:
        assert not (await turn(chat, text))[1]
    said, over = await turn(chat, turns[-1])
    assert over is ends
    assert chat.fake.events(AWB) == events
    assert not (events and over and "Nothing has been changed" in said)


async def test_a_typed_yes_bye_is_a_yes(start) -> None:  # noqa: F811
    chat = await start()
    await chat.say("tomorrow evening")
    await chat.say("yes bye")
    assert chat.fake.events(AWB) == ["REATTEMPT_SCHEDULED"]
