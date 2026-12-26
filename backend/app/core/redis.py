"""Optional coordination between processes and across restarts.

Nothing here is a source of truth: every fact lives in PostgreSQL. When Redis is missing, slow or
down, `run` returns the default at once and the caller works on its own, as with one process.
Store no customer data here. The connection may be unencrypted, so secrets are sealed first.
"""

import time
from collections.abc import Awaitable, Callable
from functools import lru_cache
from typing import Any

from redis.asyncio import BlockingConnectionPool, Redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff
from redis.exceptions import RedisError

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

SKIP_BASE, SKIP_MAX = 5.0, 60.0  # seconds without trying, doubling while Redis stays down
MAX_CONNECTIONS = 8  # the small hosted plan allows 30 for all processes together


class SharedState:
    def __init__(self, client: Redis | None, prefix: str = "ndr:test:") -> None:
        self._client = client
        self.prefix = prefix
        self._failures = 0
        self._skip_until = 0.0

    @property
    def configured(self) -> bool:
        return self._client is not None

    @property
    def available(self) -> bool:
        return self.configured and time.monotonic() >= self._skip_until

    def key(self, name: str) -> str:
        return self.prefix + name

    async def run[T](self, work: Callable[[Redis], Awaitable[T]], default: T) -> T:
        """Do one thing in Redis, or return `default` if that is not possible right now."""
        if self._client is None or not self.available:
            return default
        try:
            result = await work(self._client)
        except (RedisError, OSError, TimeoutError) as exc:
            if not self.available:
                return default  # requests that failed together count once
            pause = min(SKIP_MAX, SKIP_BASE * 2 ** min(self._failures, 10))
            self._failures += 1
            self._skip_until = time.monotonic() + pause
            # The type only: a connection error can quote the address.
            logger.warning("Redis unavailable: %s, next try in %.0fs", type(exc).__name__, pause)
            return default
        if self._failures:
            logger.info("Redis is back")
            self._failures = 0
        return result

    async def status(self) -> dict[str, Any]:
        started = time.monotonic()
        connected = await self.run(lambda r: r.ping(), False)
        latency = round((time.monotonic() - started) * 1000, 1)
        return {
            "configured": self.configured,
            "connected": bool(connected),
            "latency_ms": latency if connected else None,
        }

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()


def connect(url: str, prefix: str, timeout: float) -> SharedState:
    pool = BlockingConnectionPool.from_url(
        url,
        max_connections=MAX_CONNECTIONS,
        timeout=timeout,
        socket_timeout=timeout,
        socket_connect_timeout=timeout,
        health_check_interval=30,
        # One immediate retry replaces a connection the server closed while it was idle.
        retry=Retry(NoBackoff(), 1),
        decode_responses=True,
    )
    return SharedState(Redis(connection_pool=pool), prefix)


@lru_cache
def get_state() -> SharedState:
    settings = get_settings()
    if not settings.redis_url:
        return SharedState(None)
    prefix = f"ndr:{settings.app_env.lower()}:"
    return connect(settings.redis_url, prefix, settings.redis_timeout_seconds)


async def close_state() -> None:
    if get_state.cache_info().currsize:
        await get_state().aclose()
        get_state.cache_clear()
