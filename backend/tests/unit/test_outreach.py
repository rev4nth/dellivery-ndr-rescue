from datetime import timedelta

import pytest
from sqlalchemy import select, update

from app.agent.llm import LlmRouter
from app.core.clock import utcnow
from app.core.database import run_db
from app.models import BackgroundJob, Conversation, Message, NdrCase, Shipment
from app.services.conversations import handle_customer_message
from app.services.ingestion import store_events
from app.services.outreach import run_escalation_batch, run_outreach_batch, run_reminder_batch
from tests.support.fake_tms import FakeTms, make_ndr


@pytest.fixture
async def fake(db):
    tms = FakeTms()
    await run_db(lambda s: store_events(s, tms.ndrs))
    return tms


async def later() -> None:
    """Let the silence window pass."""
    past = utcnow() - timedelta(days=1)
    await run_db(lambda s: s.execute(update(BackgroundJob).values(run_after=past)))
    await run_db(lambda s: s.execute(update(Conversation).values(last_message_at=past)))


async def bodies() -> int:
    return await run_db(lambda s: len(list(s.scalars(select(Message)))))


async def test_one_opener_one_reminder_then_desk(fake) -> None:
    assert await run_db(run_outreach_batch) == 1
    assert await run_db(run_outreach_batch) == 0
    assert await run_db(run_reminder_batch) == 0  # not due yet
    await later()
    assert await run_db(run_reminder_batch) == 1
    assert await run_db(run_reminder_batch) == 0
    await later()
    assert await run_db(run_escalation_batch) == 1
    case = await run_db(lambda s: s.scalar(select(NdrCase)))
    assert (case.status, case.escalation_reason) == ("escalated", "no_reply_after_reminder")
    assert await bodies() == 2


async def test_opted_out_shipment_gets_no_outreach(fake) -> None:
    await run_db(lambda s: s.execute(update(Shipment).values(opted_out=True)))
    assert await run_db(run_outreach_batch) == 0
    assert await bodies() == 0


async def test_no_reminder_after_stop_or_during_takeover(fake) -> None:
    await run_db(run_outreach_batch)
    cid = await run_db(lambda s: s.scalar(select(Conversation.id)))
    await handle_customer_message(cid, "STOP", fake.client(), LlmRouter([], 1))
    await later()
    assert await run_db(run_reminder_batch) == 0
    assert await handle_customer_message(cid, "hello", fake.client()) == []


async def test_recent_reply_postpones_the_reminder(fake) -> None:
    await run_db(run_outreach_batch)
    cid = await run_db(lambda s: s.scalar(select(Conversation.id)))
    await later()
    await handle_customer_message(cid, "tomorrow", fake.client(), LlmRouter([], 1))
    assert await run_db(run_reminder_batch) == 0
    job = await run_db(
        lambda s: s.scalar(select(BackgroundJob).where(BackgroundJob.job_type == "reminder"))
    )
    assert job.status == "pending"


async def test_a_stop_still_counts_after_the_old_cases_are_archived(fake) -> None:
    """The TMS sandbox moved on 26 Dec 2026, so the same customers arrive again as new cases."""
    await run_db(run_outreach_batch)
    cid = await run_db(lambda s: s.scalar(select(Conversation.id)))
    await handle_customer_message(cid, "STOP", fake.client(), LlmRouter([], 1))
    await run_db(lambda s: s.execute(update(NdrCase).values(source="archive")))
    again = make_ndr(7)  # the same phone number, a new shipment
    await run_db(lambda s: store_events(s, [again]))
    before = await bodies()
    await run_db(run_outreach_batch)
    assert await bodies() == before
