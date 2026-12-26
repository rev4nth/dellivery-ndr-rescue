"""One turn at a time per conversation, also after crashes and very slow turns."""

import asyncio
from datetime import timedelta

import pytest
from sqlalchemy import create_engine, func, select, update
from sqlalchemy.orm import sessionmaker

from app.core import database
from app.core.clock import utcnow
from app.core.database import run_db
from app.core.errors import AppError
from app.models import Action, Base, Conversation, Message, NdrCase
from app.services import conversations as engine
from app.services import lease as leases
from app.workers import runner
from tests.unit.test_agent import AWB, freeze, start  # noqa: F401 - fixtures


@pytest.fixture
def db(tmp_path):
    """A file, so that every thread has its own connection, as with PostgreSQL."""
    url = f"sqlite:///{(tmp_path / 'lease.db').as_posix()}"
    made = create_engine(url, connect_args={"timeout": 30})
    Base.metadata.create_all(made)
    factory = sessionmaker(bind=made, autoflush=False, expire_on_commit=False)
    database.set_session_factory(factory)
    yield factory
    database.set_session_factory(None)
    made.dispose()


@pytest.fixture
def quick(monkeypatch):
    monkeypatch.setattr(leases, "LEASE", timedelta(seconds=0.6))
    monkeypatch.setattr(leases, "RENEW_SECONDS", 0.15)


async def messages(sender: str) -> list[str]:
    statement = select(Message.body).where(Message.sender == sender).order_by(Message.created_at)
    return await run_db(lambda s: list(s.scalars(statement)))


async def locked(chat):
    statement = select(Conversation.locked_until).where(Conversation.id == chat.id)
    return await run_db(lambda s: s.scalar(statement))


def slow_tms(chat, seconds: float):
    """The TMS applies the write at once but answers late."""
    real = chat.client.write

    async def write(*args):
        body = await real(*args)
        await asyncio.sleep(seconds)
        return body

    chat.client.write = write


async def crash(chat, text: str) -> None:
    """The process dies while it waits: no cleanup of any kind runs."""

    class Died(BaseException):
        pass

    async def die(*_):
        raise Died

    keep = leases.Lease.close, chat.client.get_shipment

    async def nothing(self) -> None:
        self._task.cancel()

    leases.Lease.close, chat.client.get_shipment = nothing, die
    with pytest.raises(Died):
        await chat.say(text)
    leases.Lease.close, chat.client.get_shipment = keep


async def test_a_crash_blocks_the_chat_only_until_the_short_lease_ends(start, quick) -> None:  # noqa: F811
    chat = await start()
    await chat.say("tomorrow evening")
    await crash(chat, "yes")
    assert await locked(chat) is not None
    async with asyncio.timeout(3):
        assert "booked" in await chat.say("yes")
    assert chat.fake.events(AWB) == ["REATTEMPT_SCHEDULED"]
    assert await run_db(lambda s: s.scalar(select(func.count(Action.id)))) == 1


def test_the_real_lease_is_short_and_renewed_often() -> None:
    assert leases.LEASE <= timedelta(seconds=20)
    assert leases.RENEW_SECONDS * 3 < leases.LEASE.total_seconds()
    assert leases.LEASE.total_seconds() < engine.LEASE_WAIT_SECONDS


async def test_a_slow_turn_keeps_its_lease(start, quick) -> None:  # noqa: F811
    chat = await start()
    await chat.say("tomorrow evening")
    slow_tms(chat, 1.5)  # much longer than the lease
    first = asyncio.create_task(chat.say("yes"))
    await asyncio.sleep(0.9)
    second = asyncio.create_task(chat.say("what is happening"))
    assert "booked" in await first
    await second
    order = await run_db(
        lambda s: list(s.scalars(select(Message.body).order_by(Message.created_at)))
    )
    booked = next(i for i, body in enumerate(order) if body.startswith("Done!"))
    assert booked < order.index("what is happening")  # one after the other
    assert chat.fake.events(AWB) == ["REATTEMPT_SCHEDULED"]


async def test_whoever_lost_the_lease_changes_nothing(start, quick, monkeypatch) -> None:  # noqa: F811
    """A frozen process wakes up after someone else has answered the customer."""
    chat = await start()
    await chat.say("tomorrow evening")
    monkeypatch.setattr(leases, "RENEW_SECONDS", 60)  # it cannot renew
    slow_tms(chat, 1.2)
    frozen = asyncio.create_task(chat.say("yes"))
    await asyncio.sleep(0.8)
    del chat.client.write
    assert "booked" in await chat.say("yes")
    before = await messages("agent"), (await chat.row())[0].context
    with pytest.raises(AppError) as caught:
        await frozen
    assert caught.value.status_code == 409
    assert (await messages("agent"), (await chat.row())[0].context) == before
    assert chat.fake.events(AWB) == ["REATTEMPT_SCHEDULED"]
    assert len(set(chat.fake.write_keys)) == 1


async def test_without_the_lease_no_write_is_sent(start, quick, monkeypatch) -> None:  # noqa: F811
    chat = await start()
    await chat.say("tomorrow evening")
    monkeypatch.setattr(leases, "RENEW_SECONDS", 60)
    real = engine.read_message

    async def late(*args):
        result = await real(*args)
        await asyncio.sleep(0.8)
        return result

    monkeypatch.setattr(engine, "read_message", late)
    with pytest.raises(AppError):
        await chat.say("yes")
    assert chat.fake.write_keys == []


async def test_releasing_never_opens_the_lease_of_someone_else(start) -> None:  # noqa: F811
    chat = await start()
    mine, _ = await leases.take(chat.id, lambda s: None)
    theirs = utcnow() + timedelta(seconds=30)
    await run_db(lambda s: s.execute(update(Conversation).values(locked_until=theirs)))
    await mine.close()
    assert await locked(chat) is not None
    with pytest.raises(AppError):
        await run_db(mine.finish)


async def test_ten_messages_at_once_make_one_booking(start) -> None:  # noqa: F811
    chat = await start()
    await chat.say("tomorrow evening")
    await asyncio.gather(*(chat.say("yes") for _ in range(10)))
    assert chat.fake.events(AWB) == ["REATTEMPT_SCHEDULED"]
    assert len(chat.fake.write_keys) == 1
    assert len([m for m in await messages("agent") if m.startswith("Done!")]) == 1
    assert await locked(chat) is None


async def test_the_worker_answers_what_a_crash_left_behind(start, quick) -> None:  # noqa: F811
    chat = await start()
    await chat.say("tomorrow evening")
    await crash(chat, "yes")
    assert await runner.answer_crashed_turns(chat.client) == 0  # the lease may still be alive
    past = utcnow() - timedelta(seconds=30)
    await run_db(lambda s: s.execute(update(Conversation).values(locked_until=past)))
    assert await runner.answer_crashed_turns(chat.client) == 1
    assert (await messages("agent"))[-1].startswith("Done!")
    assert chat.fake.events(AWB) == ["REATTEMPT_SCHEDULED"]
    assert await runner.answer_crashed_turns(chat.client) == 0
    # The customer repeats it: still one booking.
    await chat.say("yes")
    assert len(chat.fake.write_keys) == 1


async def test_a_stop_that_crashed_is_still_a_stop(start) -> None:  # noqa: F811
    chat = await start()
    await crash(chat, "STOP")
    past = utcnow() - timedelta(seconds=30)
    await run_db(
        lambda s: s.execute(update(Conversation).values(locked_until=past, human_takeover=True))
    )
    await runner.answer_crashed_turns(chat.client)
    assert chat.shipment["opted_out"] is True


async def test_evaluation_chats_are_left_to_their_caller(start) -> None:  # noqa: F811
    chat = await start()
    past = utcnow() - timedelta(seconds=30)
    await run_db(lambda s: s.execute(update(Conversation).values(locked_until=past)))
    await run_db(lambda s: s.execute(update(NdrCase).values(source="eval")))
    assert await runner.answer_crashed_turns(chat.client) == 0
