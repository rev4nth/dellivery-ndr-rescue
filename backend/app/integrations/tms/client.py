"""The only module that talks to the Dellivery TMS. Documented endpoints only."""

import asyncio
import hashlib
import random
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import Settings
from app.core.logging import get_logger
from app.core.redis import get_state
from app.integrations.tms.errors import TmsRejected, TmsUnavailable
from app.integrations.tms.ratelimit import SharedLimiter, SlidingWindowLimiter

logger = get_logger(__name__)

PER_PAGE = 50
KEY_RPM = 30  # the TMS limit for one key, whoever uses it


@dataclass(frozen=True)
class TmsClientConfig:
    base_url: str
    api_key: str
    timeout_seconds: float = 8.0
    max_requests_per_minute: int = KEY_RPM  # this process, when it cannot ask the others
    background: bool = False  # gives way to customers
    shared: bool = False  # the real TMS: other processes may be using the same key
    read_attempts: int = 5
    backoff_base: float = 0.4
    backoff_cap: float = 6.0

    def __repr__(self) -> str:  # never let the key reach a log or traceback
        return f"TmsClientConfig(base_url={self.base_url!r}, key={key_fingerprint(self.api_key)})"


def key_fingerprint(api_key: str) -> str:
    return hashlib.sha256(api_key.encode()).hexdigest()[:10]


def build_tms_client_config(
    settings: Settings, max_requests_per_minute: int = KEY_RPM, background: bool = False
) -> TmsClientConfig | None:
    if not settings.tms_configured:
        return None
    return TmsClientConfig(
        base_url=settings.tms_base_url.rstrip("/"),
        api_key=settings.tms_api_key,
        max_requests_per_minute=max_requests_per_minute,
        background=background,
        shared=True,
    )


def create_http_client(
    config: TmsClientConfig, transport: httpx.AsyncBaseTransport | None = None
) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        base_url=config.base_url,
        timeout=config.timeout_seconds,
        headers={"Authorization": f"Bearer {config.api_key}", "Accept": "application/json"},
        transport=transport,
    )


class TmsClient:
    def __init__(
        self,
        config: TmsClientConfig,
        transport: httpx.AsyncBaseTransport | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self.config = config
        self._http = create_http_client(config, transport)
        local = SlidingWindowLimiter(config.max_requests_per_minute, sleep=sleep)
        self._limiter: SlidingWindowLimiter | SharedLimiter = local
        if config.shared and (state := get_state()).configured:
            name = key_fingerprint(config.api_key)
            self._limiter = SharedLimiter(state, name, local, KEY_RPM, config.background, sleep)
        self._sleep = sleep

    async def aclose(self) -> None:
        await self._http.aclose()

    # -- reads: safe to retry freely -------------------------------------------------

    async def list_ndrs(self, page: int = 1, status: str = "open") -> dict[str, Any]:
        params = {"status": status, "page": page, "per_page": PER_PAGE}
        return await self._read("/v1/ndr", params)

    async def iter_ndr_pages(self, start: int = 1) -> AsyncIterator[dict[str, Any]]:
        page: int | None = start
        while page:
            body = await self.list_ndrs(page)
            yield body
            page = body.get("next_page")

    async def get_ndr(self, awb: str) -> dict[str, Any] | None:
        rows = (await self._read("/v1/ndr", {"awb": awb})).get("data") or []
        return next((row for row in rows if row.get("awb") == awb), None)

    async def get_shipment(self, awb: str) -> dict[str, Any]:
        return await self._read(f"/v1/shipments/{awb}")

    async def check_pincode(self, pincode: str) -> dict[str, Any]:
        return await self._read(f"/v1/pincodes/{pincode}")

    # -- writes: exactly one HTTP attempt; the write-back service owns retries ---------

    async def write(
        self, awb: str, operation: str, payload: dict[str, Any], idempotency_key: str
    ) -> dict[str, Any]:
        if operation not in {"reattempt", "address", "payment-mode", "rto", "opt-out"}:
            raise ValueError(f"Undocumented TMS operation: {operation}")
        return await self._send(
            "POST",
            f"/v1/shipments/{awb}/{operation}",
            json=payload,
            headers={"Idempotency-Key": idempotency_key},
        )

    # -- transport ---------------------------------------------------------------------

    async def _read(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        for attempt in range(1, self.config.read_attempts + 1):
            try:
                return await self._send("GET", path, params=params)
            except TmsUnavailable as exc:
                if attempt == self.config.read_attempts:
                    raise
                await self.backoff(attempt, exc)
        raise AssertionError("unreachable")

    async def backoff(self, attempt: int, exc: TmsUnavailable) -> None:
        if exc.status == 429:
            return  # _send already waited for Retry-After
        ceiling = min(self.config.backoff_cap, self.config.backoff_base * 2 ** (attempt - 1))
        await self._sleep(random.uniform(ceiling / 2, ceiling))

    async def _send(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        await self._limiter.acquire()
        try:
            response = await self._http.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            logger.warning("TMS %s %s failed: %s", method, _route(path), type(exc).__name__)
            raise TmsUnavailable(type(exc).__name__, code="NETWORK") from exc

        status = response.status_code
        if status == 429:
            wait = _retry_after(response)
            logger.warning("TMS rate limited; waiting %.1fs", wait)
            await self._limiter.pause(wait)
            await self._sleep(wait)
            raise TmsUnavailable("rate limited", code="RATE_LIMITED", status=429)
        try:
            body = response.json()
        except ValueError:
            body = None
        if status >= 500 or not isinstance(body, dict):
            logger.warning("TMS %s %s returned %s", method, _route(path), status)
            raise TmsUnavailable(f"HTTP {status}", code="UPSTREAM", status=status)
        if status >= 400:
            error = body.get("error") or {}
            raise TmsRejected(
                error.get("message", f"HTTP {status}"), code=error.get("code", ""), status=status
            )
        return body


def _route(path: str) -> str:
    """A pincode is part of an address, so it must not be written to the log."""
    return "/v1/pincodes/{pincode}" if path.startswith("/v1/pincodes/") else path


def _retry_after(response: httpx.Response) -> float:
    try:
        return min(60.0, max(0.5, float(response.headers.get("Retry-After", 5))))
    except ValueError:
        return 5.0
