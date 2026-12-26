import json
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

MAX_BODY = 200_000  # bytes; a normal answer has about two thousand


@dataclass(frozen=True)
class LLMUsage:
    provider: str
    model: str
    ok: bool
    prompt_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    error: str | None = None


@dataclass(frozen=True)
class LLMResult:
    data: dict[str, Any]
    usage: LLMUsage


class LLMError(Exception):
    def __init__(self, code: str, retired: bool = False, retry_after: float | None = None) -> None:
        self.code = code
        self.retry_after = retry_after  # seconds, when the provider names a delay
        self.retired = retired  # the model no longer exists for this key
        super().__init__(code)


class LLMProvider(Protocol):
    """Implement this to add another provider, for example Ollama."""

    name: str

    async def generate_json(
        self, model: str, system: str, prompt: str, schema: dict[str, Any], timeout: float
    ) -> LLMResult: ...


async def post_json(
    http: httpx.AsyncClient, path: str, body: dict[str, Any], timeout: float
) -> httpx.Response:
    """POST and read the whole answer, but never more than MAX_BODY.

    `timeout` limits each network step. The router limits the sum, because a server that keeps
    sending something never reaches a limit per step.
    """
    try:
        async with http.stream("POST", path, json=body, timeout=timeout) as response:
            data = bytearray()
            async for chunk in response.aiter_bytes():
                data += chunk
                if len(data) > MAX_BODY:
                    raise LLMError("TOO_LONG")
    except httpx.HTTPError as exc:
        raise LLMError(type(exc).__name__) from exc
    # The body is already decompressed, so only the headers we read are kept.
    headers = {k: v for k, v in response.headers.items() if k == "retry-after"}
    return httpx.Response(response.status_code, headers=headers, content=bytes(data))


def parse_object(text: str) -> dict[str, Any]:
    """Read the JSON object, also when the model wrapped it in a code fence or in a sentence."""
    try:
        data = json.loads(text)
    except ValueError:
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end <= start:
            raise
        data = json.loads(text[start : end + 1])
    if not isinstance(data, dict):
        raise ValueError("not an object")
    return data
