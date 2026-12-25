import pytest
from sqlalchemy import select

from app.core.database import run_db
from app.models import Action, NdrCase
from app.services.ingestion import store_events
from app.services.writeback import execute_write, make_key
from tests.support.fake_tms import FakeTms

AWB = "DLVT000000"
SLOT = {"date": "2026-12-28", "slot": "morning", "note": "n"}


@pytest.fixture
async def case(db):
    fake = FakeTms()
    await run_db(lambda s: store_events(s, fake.ndrs))
    return fake, await run_db(lambda s: s.scalar(select(NdrCase.id)))


async def actions():
    return await run_db(lambda s: list(s.scalars(select(Action).order_by(Action.created_at))))


@pytest.mark.parametrize(
    "faults", [[], ["500"], ["lost"], ["lost_timeout"], ["429"], ["500", "500", "lost_timeout"]]
)
async def test_one_booking_whatever_the_fault(case, faults) -> None:
    fake, case_id = case
    fake.faults = list(faults)
    result = await execute_write(fake.client(), case_id, AWB, "reattempt", SLOT)
    assert result.ok
    assert fake.events(AWB) == ["REATTEMPT_SCHEDULED"]
    assert len(set(fake.write_keys)) == 1
    assert [a.status for a in await actions()] == ["succeeded"]


async def test_repeating_a_confirmed_write_sends_nothing(case) -> None:
    fake, case_id = case
    for _ in range(3):
        assert (await execute_write(fake.client(), case_id, AWB, "reattempt", SLOT)).ok
    assert len(fake.write_keys) == 1


async def test_a_b_a_really_ends_at_a(case) -> None:
    fake, case_id = case
    for slot in ("morning", "evening", "morning"):
        write = {**SLOT, "slot": slot}
        assert (await execute_write(fake.client(), case_id, AWB, "reattempt", write)).ok
    assert fake.shipments[AWB]["next_attempt"]["slot"] == "morning"
    assert len(set(fake.write_keys)) == 3


async def test_outage_is_unknown_and_a_later_retry_reuses_the_key(case) -> None:
    fake, case_id = case
    fake.faults = ["500"] * 5
    result = await execute_write(fake.client(), case_id, AWB, "reattempt", SLOT)
    assert result.status == "unknown" and fake.events(AWB) == []
    key = (await actions())[0].idempotency_key
    assert (await execute_write(fake.client(), case_id, AWB, "reattempt", SLOT)).ok
    assert fake.write_keys == [key] and len(await actions()) == 1


async def test_rejection_is_failed_not_retried(case) -> None:
    fake, case_id = case
    sunday = {**SLOT, "date": "2026-12-27"}
    result = await execute_write(fake.client(), case_id, AWB, "reattempt", sunday)
    assert (result.status, result.code) == ("failed", "SUNDAY") and len(fake.write_keys) == 1


async def test_no_write_after_opt_out(case) -> None:
    fake, case_id = case
    assert (await execute_write(fake.client(), case_id, AWB, "opt_out", {})).ok
    result = await execute_write(fake.client(), case_id, AWB, "reattempt", SLOT)
    assert result.code == "OPTED_OUT" and len(fake.write_keys) == 1


def test_key_depends_on_payload() -> None:
    assert make_key("N", "rto", {"a": 1}, 0) != make_key("N", "rto", {"a": 2}, 0)
