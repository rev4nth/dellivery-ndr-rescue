import httpx
import pytest

from app.integrations.tms import TmsClient, TmsClientConfig, TmsRejected, TmsUnavailable
from app.integrations.tms.ratelimit import SlidingWindowLimiter
from tests.support.fake_tms import FakeTms, make_ndr


async def test_pages_until_next_page_is_null() -> None:
    fake = FakeTms([make_ndr(i) for i in range(120)])
    pages = [body async for body in fake.client().iter_ndr_pages()]
    assert [len(p["data"]) for p in pages] == [50, 50, 20]


async def test_read_retries_500_then_succeeds() -> None:
    fake = FakeTms()
    fake.read_faults = ["500", "500"]
    assert (await fake.client().get_shipment("DLVT000000"))["status"] == "NDR"


async def test_read_gives_up_as_unavailable() -> None:
    fake = FakeTms()
    fake.read_faults = ["500"] * 20
    with pytest.raises(TmsUnavailable):
        await fake.client().get_shipment("DLVT000000")


async def test_4xx_is_not_retried() -> None:
    fake = FakeTms()
    with pytest.raises(TmsRejected) as caught:
        await fake.client().get_shipment("NOPE")
    assert caught.value.code == "NOT_FOUND" and len(fake.requests) == 1


async def test_429_waits_for_retry_after() -> None:
    waits: list[float] = []
    answers = [httpx.Response(429, headers={"Retry-After": "7"}), httpx.Response(200, json={})]

    async def sleep(seconds: float) -> None:
        waits.append(seconds)

    transport = httpx.MockTransport(lambda _: answers.pop(0))
    client = TmsClient(TmsClientConfig("https://t", "k"), transport=transport, sleep=sleep)
    await client.get_shipment("X")
    assert waits == [7.0]


async def test_limiter_never_exceeds_the_window() -> None:
    now = [0.0]

    async def sleep(seconds: float) -> None:
        now[0] += seconds

    limiter = SlidingWindowLimiter(30, clock=lambda: now[0], sleep=sleep)
    stamps = []
    for _ in range(95):
        await limiter.acquire()
        stamps.append(now[0])
    assert all(stamps[i + 30] - stamps[i] >= 60 for i in range(len(stamps) - 30))


def test_config_repr_hides_key() -> None:
    assert "supersecret" not in repr(TmsClientConfig("https://t", "supersecret"))
