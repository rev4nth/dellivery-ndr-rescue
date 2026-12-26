"""One client, and therefore one rate limiter, per TMS key in this process."""

from app.core.config import get_settings
from app.integrations.tms.client import TmsClient, TmsClientConfig

_clients: dict[tuple[str, int], TmsClient] = {}


def client_for_key(api_key: str, max_requests_per_minute: int = 30) -> TmsClient:
    cache_key = (api_key, max_requests_per_minute)
    if cache_key not in _clients:
        settings = get_settings()
        _clients[cache_key] = TmsClient(
            TmsClientConfig(
                base_url=settings.tms_base_url.rstrip("/"),
                api_key=api_key,
                max_requests_per_minute=max_requests_per_minute,
                shared=True,
            )
        )
    return _clients[cache_key]


async def close_clients() -> None:
    for client in _clients.values():
        await client.aclose()
    _clients.clear()
