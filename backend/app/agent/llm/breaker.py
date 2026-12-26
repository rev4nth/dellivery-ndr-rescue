"""Leave a failing model alone, then let one request test it before everyone returns.

closed (used) -> open (left alone, longer after every failure) -> half-open (one trial) -> closed.
With Redis the state is shared by all processes and survives a restart. Without Redis each
process keeps its own.
"""

import json
import random
import time
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass

from app.agent.llm.base import LLMError
from app.core.redis import SharedState

PAUSE_BASE, PAUSE_MAX = 5.0, 120.0
REFUSED = {"HTTP_401", "HTTP_403"}  # a wrong key does not fix itself
REFUSED_PAUSE = 600.0
RETIRED_PAUSE = 86_400.0
REMEMBER = 600  # seconds the failure count outlives the pause


@dataclass
class Trouble:
    failures: int
    until: float  # wall clock, so that every process understands it
    code: str


class Breaker:
    def __init__(
        self, state: SharedState | None = None, clock: Callable[[], float] = time.time
    ) -> None:
        self._state = state or SharedState(None)
        self._clock = clock
        self._trouble: dict[str, Trouble] = {}
        self._trials: dict[str, float] = {}

    async def refresh(self, routes: Iterable[str]) -> None:
        """Learn what other processes found out. Keeps the local view if Redis is away."""
        routes = list(routes)
        if not routes or not self._state.available:
            return
        saved = await self._state.run(lambda r: r.mget([self._key(x) for x in routes]), None)
        if saved is None:
            return
        for route, text in zip(routes, saved, strict=True):
            if text:
                self._trouble[route] = Trouble(**json.loads(text))
            else:
                self._trouble.pop(route, None)

    async def admit(self, route: str, trial_seconds: float) -> bool:
        """True if this request may use the model."""
        trouble = self._trouble.get(route)
        if trouble is None:
            return True
        now = self._clock()
        if trouble.until > now or self._trials.get(route, 0) > now:
            return False
        self._trials[route] = now + trial_seconds
        lock, hold = self._key(route) + ":trial", int(trial_seconds * 1000)
        # Default True: without Redis the local trial above is the only one that matters.
        return bool(await self._state.run(lambda r: r.set(lock, "1", nx=True, px=hold), True))

    async def succeeded(self, route: str) -> None:
        self._trials.pop(route, None)
        if self._trouble.pop(route, None) is not None:
            key = self._key(route)
            await self._state.run(lambda r: r.delete(key, key + ":trial"), 0)

    async def failed(self, route: str, exc: LLMError) -> float:
        """Record a failure. Returns the seconds the model will be left alone."""
        now = self._clock()
        self._trials.pop(route, None)
        known = self._trouble.get(route)
        if known and known.until > now:
            return known.until - now  # requests that failed together count once
        failures = (known.failures if known else 0) + 1
        pause = self._pause(failures, exc)
        trouble = Trouble(failures, now + pause, exc.code)
        self._trouble[route] = trouble
        key, text = self._key(route), json.dumps(asdict(trouble))

        async def publish(redis) -> None:
            await redis.set(key, text, ex=int(pause) + REMEMBER)
            await redis.delete(key + ":trial")

        await self._state.run(publish, None)
        return pause

    def view(self, route: str) -> dict:
        trouble = self._trouble.get(route)
        if trouble is None:
            return {"state": "ready", "retry_in_seconds": None, "reason": None}
        left = trouble.until - self._clock()
        return {
            "state": "paused" if left > 0 else "testing",
            "retry_in_seconds": max(0, round(left)),
            "reason": trouble.code,
        }

    def _key(self, route: str) -> str:
        return self._state.key(f"llm:{{{route}}}")

    @staticmethod
    def _pause(failures: int, exc: LLMError) -> float:
        if exc.retired:
            return RETIRED_PAUSE
        if exc.code in REFUSED:
            return REFUSED_PAUSE
        ceiling = min(PAUSE_MAX, PAUSE_BASE * 2 ** min(failures - 1, 10))
        return max(exc.retry_after or 0.0, random.uniform(ceiling / 2, ceiling))
