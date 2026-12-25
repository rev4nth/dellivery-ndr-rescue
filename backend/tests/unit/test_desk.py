"""Takeover ownership, notes, STOP across shipments, and the figures behind the console."""

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.clock import utcnow
from app.core.database import run_db
from app.core.errors import AppError
from app.models import Conversation, Customer, Message, NdrCase
from app.services import desk, metrics, voice
from app.services.conversations import answer_waiting, handle_customer_message
from app.services.ingestion import store_events
from app.services.outreach import run_outreach_batch, run_reminder_batch
from tests.support.fake_tms import FakeTms, make_ndr
from tests.unit.test_agent import freeze, start  # noqa: F401 - fixtures
from tests.unit.test_outreach import later
from tests.unit.test_voice import NO_LLM


async def test_only_one_operator_owns_a_conversation(start) -> None:  # noqa: F811
    chat = await start()
    await run_db(lambda s: desk.take_over(s, chat.id, "Fatima", "Angry customer"))
    await run_db(lambda s: desk.take_over(s, chat.id, "Fatima"))  # a repeat is harmless
    for attempt in (
        lambda s: desk.take_over(s, chat.id, "Karan"),
        lambda s: desk.send_manual(s, chat.id, "Karan", "hi"),
    ):
        with pytest.raises(AppError) as caught:
            await run_db(attempt)
        assert "Fatima" in caught.value.message
    case_id = (await chat.row())[1].id
    detail = await run_db(lambda s: desk.case_detail(s, case_id))
    assert (detail["takeover"]["actor"], detail["takeover"]["reason"]) == (
        "Fatima",
        "Angry customer",
    )
    await run_db(lambda s: desk.release(s, chat.id, "Fatima"))
    assert (await run_db(lambda s: desk.case_detail(s, case_id)))["takeover"] is None


async def test_agent_neither_writes_nor_replies_during_takeover(start) -> None:  # noqa: F811
    chat = await start()
    await chat.say("tomorrow evening")
    await run_db(lambda s: desk.take_over(s, chat.id, "Fatima"))
    assert await chat.say("yes") == ""
    assert chat.shipment["status"] == "NDR"


async def test_notes_are_internal(start) -> None:  # noqa: F811
    chat = await start()
    await run_db(lambda s: desk.add_note(s, chat.id, "Fatima", "Called twice, no answer"))
    case_id = (await chat.row())[1].id
    detail = await run_db(lambda s: desk.case_detail(s, case_id))
    assert detail["timeline"][-1]["detail"]["text"] == "Called twice, no answer"
    assert all("Called twice" not in m["text"] for m in detail["messages"])
    feed = await run_db(desk.activity)
    assert feed[0]["type"] == "operator_note" and "text" not in feed[0]["detail"]


async def test_stop_covers_other_parcels_of_the_same_person(db) -> None:
    first, second = make_ndr(0), make_ndr(1)  # same phone number
    fake = FakeTms([first, second])
    await run_db(lambda s: store_events(s, [first]))
    await run_db(run_outreach_batch)
    first_id = await run_db(lambda s: s.scalar(select(Conversation.id)))
    await handle_customer_message(first_id, "STOP", fake.client(), NO_LLM)
    before = await run_db(lambda s: len(list(s.scalars(select(Message)))))

    await run_db(lambda s: store_events(s, [second]))
    assert await run_db(run_outreach_batch) == 0
    status = await run_db(
        lambda s: s.scalar(select(NdrCase.status).where(NdrCase.ndr_id == second["ndr_id"]))
    )
    assert status == "opted_out"
    assert await run_db(lambda s: len(list(s.scalars(select(Message))))) == before


async def test_stop_blocks_reminders_and_calls_on_a_running_chat(db) -> None:
    pair = [make_ndr(0), make_ndr(1)]
    fake = FakeTms(pair)
    await run_db(lambda s: store_events(s, pair))
    await run_db(run_outreach_batch)
    ids = await run_db(lambda s: list(s.scalars(select(Conversation.id))))
    await handle_customer_message(ids[0], "STOP", fake.client(), NO_LLM)
    await later()
    assert await run_db(run_reminder_batch) == 0
    with pytest.raises(AppError):
        await run_db(lambda s: voice.request(s, ids[1], "Fatima"))


async def test_a_customer_without_a_name_does_not_block_reminders(db) -> None:
    nameless = make_ndr(0, customer={"name": "", "phone": "9000000001"})
    await run_db(lambda s: store_events(s, [nameless, make_ndr(1)]))
    await run_db(run_outreach_batch)
    await later()
    assert await run_db(run_reminder_batch) == 2


async def test_one_malformed_event_does_not_block_the_feed(db) -> None:
    broken = [{"ndr_id": "NDRBAD"}, make_ndr(3, attempted_at="yesterday"), {}]
    assert await run_db(lambda s: store_events(s, [*broken, make_ndr(4)])) == 1
    assert await run_db(lambda s: len(list(s.scalars(select(Customer))))) == 1


async def test_metrics_come_from_records(start) -> None:  # noqa: F811
    chat = await start()
    await chat.say("tomorrow evening")
    await chat.say("yes")
    data = await metrics.load("pilot")
    assert (data["totals"]["rescued"], data["rates"]["tms_write_success_pct"]) == (1, 100.0)
    assert data["writes_by_action"] == {"reattempt": {"succeeded": 1}}
    assert data["ai"]["messages_read"] == 2
    assert sum(point["rescued"] for point in data["trend"]["points"]) == 1
    assert data["by_language_performance"][0]["replied"] == 1
    assert data["cost"]["infra_monthly_inr"] is None  # not entered, so not invented
    tomorrow = (utcnow() + timedelta(days=2)).date()
    assert (await metrics.load("pilot", start=tomorrow))["totals"]["cases"] == 0


async def test_fallback_is_counted_when_the_model_does_not_answer(start) -> None:  # noqa: F811
    chat = await start()
    await chat.say("hmm let me see")
    data = await metrics.load("pilot")
    assert (data["ai"]["fallback_to_rules"], data["ai"]["fallback_pct"]) == (1, 100.0)


@pytest.mark.parametrize("stop", ["STOP", "मैसेज भेजना बंद करो", "message mat bhejo"])
async def test_stop_works_while_an_operator_has_the_chat(start, stop) -> None:  # noqa: F811
    chat = await start()
    await run_db(lambda s: desk.take_over(s, chat.id, "Fatima"))
    assert await chat.say(stop)  # the customer is told
    assert chat.shipment["opted_out"]
    assert (await chat.row())[0].state == "opted_out"
    with pytest.raises(AppError):
        await run_db(lambda s: desk.send_manual(s, chat.id, "Fatima", "hello?"))


async def hand_back(chat) -> str:
    await run_db(lambda s: desk.release(s, chat.id, "Fatima"))
    return "\n".join(await answer_waiting(chat.id, chat.client, NO_LLM))


async def test_a_question_from_the_takeover_is_answered_after_the_hand_back(start) -> None:  # noqa: F811
    chat = await start()
    await run_db(lambda s: desk.take_over(s, chat.id, "Fatima"))
    await run_db(lambda s: desk.send_manual(s, chat.id, "Fatima", "Which day suits you?"))
    assert await chat.say("tomorrow") == ""
    assert await chat.say("evening please") == ""
    reply = await hand_back(chat)
    assert "Just to confirm" in reply and "evening" in reply
    assert not chat.fake.events("DLVT000000")
    assert await answer_waiting(chat.id, chat.client, NO_LLM) == []  # only once
    await chat.say("yes")
    assert chat.shipment["status"] == "REATTEMPT_SCHEDULED"


async def test_nothing_is_said_after_a_hand_back_without_an_open_question(start) -> None:  # noqa: F811
    chat = await start()
    await run_db(lambda s: desk.take_over(s, chat.id, "Fatima"))
    await chat.say("ok thanks")
    assert await hand_back(chat) == ""  # that was meant for the operator
    await run_db(lambda s: desk.take_over(s, chat.id, "Fatima"))
    await chat.say("tomorrow evening")
    await run_db(lambda s: desk.send_manual(s, chat.id, "Fatima", "I will arrange it."))
    assert await hand_back(chat) == ""  # the operator has already answered


async def test_a_yes_from_the_takeover_never_confirms_a_booking(start) -> None:  # noqa: F811
    chat = await start()
    await chat.say("tomorrow evening")
    await run_db(lambda s: desk.take_over(s, chat.id, "Fatima"))
    await chat.say("yes")
    assert await hand_back(chat) == ""
    assert not chat.fake.events("DLVT000000")
