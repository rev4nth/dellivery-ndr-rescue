"""TMS keys of evaluation conversations.

They are the caller's secrets: never in the database, never in a log. This process keeps them in
memory. With Redis a sealed copy, readable only with this server's own token and gone after a few
hours, lets a conversation continue when the backend is replaced.
"""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings
from app.core.redis import get_state

MAX_KEYS = 5000
KEEP_SECONDS = 6 * 3600

_keys: dict[str, str] = {}


def _box() -> Fernet | None:
    secret = get_settings().ops_api_token
    if not secret:
        return None  # nothing to seal with, so nothing leaves this process
    digest = hashlib.sha256(b"ndr-rescue eval keys v1:" + secret.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def _name(conversation_id: str) -> str:
    return get_state().key(f"eval-key:{conversation_id}")


async def remember(conversation_id: str, api_key: str) -> None:
    _hold(conversation_id, api_key)
    if (box := _box()) and get_state().available:
        # The id is sealed in as well, so a copied entry cannot open another conversation.
        sealed = box.encrypt(f"{conversation_id}\n{api_key}".encode()).decode()
        name = _name(conversation_id)
        await get_state().run(lambda r: r.set(name, sealed, ex=KEEP_SECONDS), None)


async def recall(conversation_id: str) -> str | None:
    if key := _keys.get(conversation_id):
        return key
    if (box := _box()) is None:
        return None
    sealed = await get_state().run(lambda r: r.get(_name(conversation_id)), None)
    if not sealed:
        return None
    try:
        owner, _, api_key = box.decrypt(sealed.encode()).decode().partition("\n")
    except InvalidToken:
        return None
    if owner != conversation_id:
        return None
    _hold(conversation_id, api_key)
    return api_key


def _hold(conversation_id: str, api_key: str) -> None:
    while len(_keys) >= MAX_KEYS:
        _keys.pop(next(iter(_keys)))
    _keys[conversation_id] = api_key
