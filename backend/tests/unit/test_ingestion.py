import pytest
from sqlalchemy import func, select

from app.core.database import run_db
from app.integrations.tms import TmsUnavailable
from app.models import BackgroundJob, NdrCase, Shipment, SyncCheckpoint
from app.services.ingestion import poll_open_ndrs
from tests.support.fake_tms import FakeTms, make_ndr


async def count(model) -> int:
    return await run_db(lambda s: s.scalar(select(func.count()).select_from(model)))


async def test_poll_stores_each_ndr_once(db) -> None:
    fake = FakeTms([make_ndr(i) for i in range(120)])
    assert (await poll_open_ndrs(fake.client()))["created"] == 120
    assert (await poll_open_ndrs(fake.client()))["created"] == 0
    assert await count(NdrCase) == await count(BackgroundJob) == 120
    items = await run_db(lambda s: s.scalar(select(Shipment.items)))
    assert items[0]["name"] == "Kurta"


async def test_interrupted_poll_resumes(db) -> None:
    fake = FakeTms([make_ndr(i) for i in range(170)])
    client = fake.client()
    original = client.list_ndrs

    async def dies_on_three(page: int):
        if page == 3:
            raise TmsUnavailable("down")
        return await original(page)

    client.list_ndrs = dies_on_three
    with pytest.raises(TmsUnavailable):
        await poll_open_ndrs(client)
    checkpoint = await run_db(lambda s: s.scalar(select(SyncCheckpoint)))
    assert (checkpoint.status, checkpoint.next_page) == ("failed", 3)
    client.list_ndrs = original
    result = await poll_open_ndrs(client)
    assert result["pages"] == 3 and await count(NdrCase) == 170
