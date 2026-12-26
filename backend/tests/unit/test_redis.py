"""Redis makes things faster and better coordinated. Losing it must not lose anything."""

import asyncio
import time

import pytest
from fakeredis import FakeAsyncRedis, FakeServer

from app.core import redis as shared
from app.core.config import get_settings
from app.core.redis import SharedState, connect
from app.integrations.tms.ratelimit import SharedLimiter, SlidingWindowLimiter
from app.services import eval_keys, metrics
from app.services.writeback import execute_write
from tests.support.fake_tms import FakeTms, make_ndr
from tests.unit.test_writeback import AWB, SLOT, actions, case  # noqa: F401 - fixtures

SECRET = "tms-key-of-the-caller"


@pytest.fixture
def server() -> FakeServer:
    return FakeServer()


def state(server: FakeServer) -> SharedState:
    return SharedState(FakeAsyncRedis(server=server, decode_responses=True), "ndr:test:")


@pytest.fixture
def live(server, monkeypatch) -> SharedState:
    """The whole application uses this Redis."""
    made = state(server)
    for module in ("app.services.eval_keys", "app.services.metrics", "app.integrations.tms.client"):
        monkeypatch.setattr(f"{module}.get_state", lambda: made)
    return made


async def everything(server: FakeServer) -> str:
    raw = FakeAsyncRedis(server=server, decode_responses=True)
    found = []
    for key in await raw.keys("*"):
        kind = await raw.type(key)
        value = await (raw.zrange(key, 0, -1) if kind == "zset" else raw.get(key))
        found.append(f"{key}={value}")
    return "\n".join(found)


# -- the connection ------------------------------------------------------------------------


async def test_an_outage_is_noticed_once_and_then_costs_nothing(server) -> None:
    redis, tries = state(server), []
    server.connected = False

    async def work(client):
        tries.append(1)
        return await client.ping()

    assert [await redis.run(work, "alone") for _ in range(50)] == ["alone"] * 50
    assert len(tries) == 1


async def test_requests_that_fail_together_pause_redis_once(server) -> None:
    redis = state(server)
    server.connected = False
    await asyncio.gather(*(redis.run(lambda r: r.ping(), None) for _ in range(20)))
    assert redis._failures == 1


async def test_it_comes_back_by_itself(server) -> None:
    redis = state(server)
    server.connected = False
    assert await redis.run(lambda r: r.ping(), False) is False
    server.connected, redis._skip_until = True, 0
    assert await redis.run(lambda r: r.ping(), False) is True
    assert redis._failures == 0


async def test_a_server_that_does_not_answer_costs_at_most_the_timeout() -> None:
    async def silent(reader, writer) -> None:
        await reader.read()

    listener = await asyncio.start_server(silent, "127.0.0.1", 0)
    port = listener.sockets[0].getsockname()[1]
    redis = connect(f"redis://:hidden@127.0.0.1:{port}", "x:", 0.1)
    started = time.monotonic()
    assert await redis.run(lambda r: r.get("a"), "alone") == "alone"
    assert time.monotonic() - started < 1
    await redis.aclose()
    listener.close()


async def test_the_address_is_not_logged(caplog) -> None:
    redis = connect("redis://user:hidden@127.0.0.1:1", "x:", 0.1)
    await redis.run(lambda r: r.ping(), False)
    assert "Redis unavailable" in caplog.text
    assert "hidden" not in caplog.text and "127.0.0.1" not in caplog.text


# -- the TMS budget ------------------------------------------------------------------------


def limiter(server, limit: int, background=False, window=60.0, sleep=asyncio.sleep):
    local = SlidingWindowLimiter(limit, window=window, sleep=sleep)
    return SharedLimiter(state(server), "key", local, 30, background, sleep)


async def admitted(one: SharedLimiter, tries: int = 40) -> int:
    """How many calls may go right now."""
    return sum([await one._ask(one._state._client) == 0 for _ in range(tries)])


async def test_many_processes_never_exceed_the_limit(server) -> None:
    processes = [limiter(server, 12) for _ in range(4)] + [limiter(server, 18, background=True)]
    counts = await asyncio.gather(*(admitted(one) for one in processes))
    assert sum(counts) == 30


async def test_customers_find_room_while_the_worker_is_busy(server) -> None:
    assert await admitted(limiter(server, 18, background=True)) == 18
    assert await admitted(limiter(server, 12)) == 12


async def test_customers_may_use_what_the_worker_leaves(server) -> None:
    assert await admitted(limiter(server, 12)) == 30


async def test_the_worker_keeps_a_minimum(server) -> None:
    assert await admitted(limiter(server, 12), tries=24) == 24
    assert await admitted(limiter(server, 18, background=True)) == 6


async def test_the_shared_window_slides(server) -> None:
    one, stamps = limiter(server, 12, window=0.5), []
    started = time.monotonic()
    for _ in range(65):
        await one.acquire()
        stamps.append(time.monotonic() - started)
    assert all(stamps[i + 30] - stamps[i] >= 0.45 for i in range(35))
    assert stamps[-1] < 3


async def test_without_redis_each_process_keeps_to_its_own_share(server) -> None:
    waits: list[float] = []

    async def sleep(seconds: float) -> None:
        waits.append(seconds)
        raise TimeoutError  # the next call would have to wait

    one = limiter(server, 12, sleep=sleep)
    server.connected = False
    for _ in range(12):
        await one.acquire()
    with pytest.raises(TimeoutError):
        await one.acquire()
    assert waits[0] > 50


async def test_calls_made_with_redis_still_count_after_it_fails(server) -> None:
    async def sleep(_: float) -> None:
        raise TimeoutError

    one = limiter(server, 12, sleep=sleep)
    for _ in range(12):
        await one.acquire()
    server.connected = False
    with pytest.raises(TimeoutError):
        await one.acquire()


async def test_one_429_makes_every_process_wait(server) -> None:
    await limiter(server, 12).pause(20)
    other = limiter(server, 18, background=True)
    assert 19_000 < await other._ask(other._state._client) <= 20_000


async def test_the_tms_client_uses_the_shared_budget(live, server) -> None:
    await FakeTms([make_ndr()]).client(shared=True).get_shipment(AWB)
    stored = await everything(server)
    assert ":calls" in stored and "secret-key" not in stored


# -- evaluation keys -----------------------------------------------------------------------


@pytest.fixture
def token(monkeypatch):
    monkeypatch.setenv("OPS_API_TOKEN", "server-secret")
    get_settings.cache_clear()
    eval_keys._keys.clear()
    yield
    eval_keys._keys.clear()


async def test_an_evaluation_chat_survives_a_new_backend(live, server, token) -> None:
    await eval_keys.remember("c1", SECRET)
    eval_keys._keys.clear()  # the old process is gone
    assert await eval_keys.recall("c1") == SECRET
    assert SECRET not in await everything(server)


async def test_a_sealed_key_opens_only_its_own_conversation(live, server, token) -> None:
    await eval_keys.remember("c1", SECRET)
    raw = FakeAsyncRedis(server=server, decode_responses=True)
    await raw.set("ndr:test:eval-key:c2", await raw.get("ndr:test:eval-key:c1"))
    await raw.set("ndr:test:eval-key:c3", "garbage")
    eval_keys._keys.clear()
    assert await eval_keys.recall("c2") is None
    assert await eval_keys.recall("c3") is None


async def test_sealed_keys_expire(live, server, token) -> None:
    await eval_keys.remember("c1", SECRET)
    raw = FakeAsyncRedis(server=server, decode_responses=True)
    assert 0 < await raw.ttl("ndr:test:eval-key:c1") <= eval_keys.KEEP_SECONDS


async def test_without_redis_or_a_token_the_key_stays_in_memory(live, server, token, monkeypatch):
    server.connected = False
    await eval_keys.remember("c1", SECRET)
    assert await eval_keys.recall("c1") == SECRET
    server.connected, live._skip_until = True, 0
    monkeypatch.setenv("OPS_API_TOKEN", "")
    get_settings.cache_clear()
    await eval_keys.remember("c2", SECRET)
    assert "c2" not in await everything(server)


# -- metrics -------------------------------------------------------------------------------


async def test_metrics_are_computed_once_for_many_viewers(db, live, server, monkeypatch) -> None:
    runs = []
    real = metrics._load

    async def counted(*args):
        runs.append(1)
        return await real(*args)

    monkeypatch.setattr(metrics, "_load", counted)
    first = await metrics.load("pilot")
    assert [await metrics.load("pilot") for _ in range(5)] == [first] * 5
    assert len(runs) == 1
    await metrics.load("eval")
    server.connected = False
    assert await metrics.load("pilot") == first
    assert len(runs) == 3


# -- a full customer turn ------------------------------------------------------------------


async def test_a_booking_is_written_once_when_redis_dies_half_way(
    case,  # noqa: F811
    live,
    server,
) -> None:
    fake, case_id = case
    fake.faults = ["lost"]
    client = fake.client(shared=True)  # built while Redis is on, so it uses the shared budget
    assert isinstance(client._limiter, SharedLimiter)
    original = client._http.request

    async def request(method, path, **more):
        if method == "POST":
            server.connected = False  # exactly while the write is on its way
        return await original(method, path, **more)

    client._http.request = request
    for _ in range(2):
        assert (await execute_write(client, case_id, AWB, "reattempt", SLOT)).ok
    assert fake.events(AWB) == ["REATTEMPT_SCHEDULED"]
    assert len(fake.write_keys) == 1
    assert {action.status for action in await actions()} == {"succeeded"}


def test_no_redis_url_means_no_redis() -> None:
    assert shared.get_state().configured is False


async def test_only_clients_of_the_real_tms_share_a_budget(live, monkeypatch) -> None:
    from app.integrations.tms import build_tms_client_config
    from app.integrations.tms.registry import client_for_key, close_clients

    monkeypatch.setenv("TMS_BASE_URL", "https://t")
    monkeypatch.setenv("TMS_API_KEY", "k")
    get_settings.cache_clear()
    assert isinstance(client_for_key("k", 12)._limiter, SharedLimiter)
    worker = build_tms_client_config(get_settings(), 18, background=True)
    assert worker.shared and worker.background
    assert isinstance(FakeTms().client()._limiter, SlidingWindowLimiter)
    await close_clients()
