"""Before and after Redis and Groq, measured with the real services in a test namespace.

    cd backend && uv run python ../evaluation/scripts/bench_resilience.py

Uses REDIS_URL, GROQ_API_KEY and DATABASE_URL from .env. Reads the database, writes nothing to it,
and never calls the TMS. The TMS minute is scaled to six seconds to keep the run short.
"""

import asyncio
import sys
import time
from pathlib import Path
from statistics import median

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from app.agent.intent.reader import ReadContext, read_message  # noqa: E402
from app.agent.llm.breaker import Breaker  # noqa: E402
from app.agent.llm.gemini import GeminiProvider  # noqa: E402
from app.agent.llm.groq import GroqProvider  # noqa: E402
from app.agent.llm.router import LlmRouter, Route  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.database import init_database  # noqa: E402
from app.core.redis import SharedState, connect  # noqa: E402
from app.integrations.tms.ratelimit import SharedLimiter, SlidingWindowLimiter  # noqa: E402
from app.services import metrics  # noqa: E402

SCALE = 10
WINDOW = 60 / SCALE
CUSTOMER_CALLS = 40


async def tms_queue(state: SharedState | None) -> None:
    """A busy worker, then customers who need 40 TMS calls (about ten confirmed bookings)."""
    api, worker = SlidingWindowLimiter(12, WINDOW), SlidingWindowLimiter(18, WINDOW)
    if state:
        name = f"bench-{time.time()}"
        api = SharedLimiter(state, name, api, 30)
        worker = SharedLimiter(state, name, worker, 30, background=True)
    polled = 0

    async def poll() -> None:
        nonlocal polled
        while True:
            await worker.acquire()
            polled += 1

    task = asyncio.create_task(poll())
    await asyncio.sleep(WINDOW / 2)
    started, done, before = time.monotonic(), [], polled
    for _ in range(CUSTOMER_CALLS):
        await api.acquire()
        done.append((time.monotonic() - started) * SCALE)
    task.cancel()
    label = "shared, customers first" if state else "fixed shares"
    print(
        f"TMS queue, {label}: call 12 after {done[11]:.0f} s, call 20 after {done[19]:.0f} s, "
        f"call {CUSTOMER_CALLS} after {done[-1]:.0f} s; {polled - before} worker calls"
    )


async def outage(groq_key: str, state: SharedState) -> None:
    """Gemini answers 503. What does the customer's message become?"""
    down = GeminiProvider("x", httpx.MockTransport(lambda _: httpx.Response(503)))
    texts = ["who are you people exactly", "is this some kind of scam", "भाई कौन बोल रहे हो आप"]
    prefix = SharedState(state._client, f"{state.prefix}{time.time()}:")
    routes = [Route(down, "gemini-3.5-flash-lite")]
    for label, chain in (
        ("rules only", routes),
        ("Groq", [*routes, Route(GroqProvider(groq_key), "openai/gpt-oss-120b")]),
    ):
        router, took, read = LlmRouter(chain, 6, 9, Breaker(prefix)), [], []
        for text in texts:
            started = time.monotonic()
            intent, _ = await read_message(router, text, ReadContext())
            took.append(time.monotonic() - started)
            read.append(f"{intent.name} ({intent.source})")
        print(f"Gemini down, {label}: {median(took) * 1000:.0f} ms, read as {', '.join(read)}")


async def console(state: SharedState) -> None:
    async def timed(work, times: int) -> str:
        took = []
        for _ in range(times):
            started = time.monotonic()
            await work()
            took.append((time.monotonic() - started) * 1000)
        return f"{median(took):.0f} ms"

    metrics.get_state = lambda: state
    init_database()
    await metrics._load("pilot", None, None)
    print("Metrics from PostgreSQL:", await timed(lambda: metrics._load("pilot", None, None), 4))
    await metrics.load("pilot")
    print("Metrics from Redis:", await timed(lambda: metrics.load("pilot"), 8))
    print("One Redis round trip from here:", await timed(state.status, 10))


async def broken() -> None:
    state = connect("redis://127.0.0.1:1", "x:", 0.5)
    started = time.monotonic()
    await state.run(lambda r: r.ping(), None)
    first = time.monotonic() - started
    started = time.monotonic()
    for _ in range(1000):
        await state.run(lambda r: r.ping(), None)
    rest = (time.monotonic() - started) / 1000
    print(f"Redis down: first call {first * 1000:.0f} ms, then {rest * 1e6:.1f} µs per call")


async def main() -> None:
    settings = get_settings()
    state = connect(settings.redis_url, "ndr:bench:", 1.0)
    await asyncio.gather(tms_queue(None), tms_queue(state))
    await outage(settings.groq_api_key, state)
    await console(state)
    await broken()

    async def clean(redis) -> None:
        async for key in redis.scan_iter("ndr:bench:*"):
            await redis.delete(key)

    await state.run(clean, None)
    await state.aclose()


if __name__ == "__main__":
    asyncio.run(main())
