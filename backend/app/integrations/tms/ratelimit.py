import asyncio
import time
from collections import deque
from collections.abc import Awaitable, Callable

from app.core.redis import SharedState
from app.models.base import new_uuid

WINDOW_SECONDS = 60.0


class SlidingWindowLimiter:
    """At most `limit` calls in any `window` seconds, for one API key in one process."""

    def __init__(
        self,
        limit: int,
        window: float = WINDOW_SECONDS,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self.limit = limit
        self.window = window
        self._clock = clock
        self._sleep = sleep
        self._calls: deque[float] = deque()
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        async with self._lock:
            while True:
                now = self._forget_old()
                if len(self._calls) < self.limit:
                    self._calls.append(now)
                    return
                await self._sleep(self.window - (now - self._calls[0]) + 0.05)

    def record(self) -> None:
        """Count a call that someone else allowed."""
        self._calls.append(self._forget_old())

    async def pause(self, seconds: float) -> None:
        """The caller waits by itself. There is nobody else to tell."""

    def _forget_old(self) -> float:
        now = self._clock()
        while self._calls and now - self._calls[0] >= self.window:
            self._calls.popleft()
        return now


# Decide and record in one step, on the clock of the Redis server, so processes cannot race.
# Returns 0 when the call may go, otherwise the milliseconds until it is worth asking again.
_ADMIT = """
local pause = redis.call('PTTL', KEYS[2])
if pause > 0 then return pause end
local limit, soft = tonumber(ARGV[1]), tonumber(ARGV[2])
local minimum, window = tonumber(ARGV[3]), tonumber(ARGV[4])
local member, mark = ARGV[5], ARGV[6]
local t = redis.call('TIME')
local now = t[1] * 1000 + math.floor(t[2] / 1000)
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - window)
local members = redis.call('ZRANGE', KEYS[1], 0, -1)
local total, own = #members, 0
for _, m in ipairs(members) do if string.sub(m, 1, 1) == mark then own = own + 1 end end
if total < limit and (total < soft or own < minimum) then
  redis.call('ZADD', KEYS[1], now, member)
  redis.call('PEXPIRE', KEYS[1], window)
  return 0
end
local room = limit
if own >= minimum then room = math.min(limit, soft) end
local nth = redis.call('ZRANGE', KEYS[1], total - room, total - room, 'WITHSCORES')
return math.max(1, math.ceil(nth[2] + window - now))
"""


class SharedLimiter:
    """One budget per TMS key for every process, with customers first.

    Background work may fill the window only up to its own share, so a customer turn finds room
    and may use whatever the worker leaves. A small minimum keeps the worker moving when
    customers are busy. Without Redis each process falls back to its fixed share.
    """

    BACKGROUND_MINIMUM = 6
    CHECK_AGAIN_SECONDS = 2.0

    def __init__(
        self,
        state: SharedState,
        name: str,
        local: SlidingWindowLimiter,
        limit: int,
        background: bool = False,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._state = state
        self._keys = [state.key(f"tms:{{{name}}}:calls"), state.key(f"tms:{{{name}}}:pause")]
        self._local = local
        self._limit = limit
        self._soft = min(local.limit, limit) if background else limit
        self._minimum = min(self.BACKGROUND_MINIMUM, self._soft) if background else limit
        self._mark = "b" if background else "c"
        self._sleep = sleep
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        async with self._lock:  # first come, first served inside this process
            while True:
                wait = await self._state.run(self._ask, None)
                if wait is None:
                    return await self._local.acquire()
                if wait == 0:
                    return self._local.record()
                await self._sleep(min(wait / 1000, self.CHECK_AGAIN_SECONDS) + 0.02)

    async def _ask(self, redis) -> int:
        window = int(self._local.window * 1000)
        member = f"{self._mark}{new_uuid()}"
        args = (self._limit, self._soft, self._minimum, window, member, self._mark)
        return int(await redis.eval(_ADMIT, 2, *self._keys, *args))

    async def pause(self, seconds: float) -> None:
        """The TMS said 429: every process that uses this key waits."""
        milliseconds = max(1, int(seconds * 1000))
        await self._state.run(lambda r: r.set(self._keys[1], "1", px=milliseconds), None)
