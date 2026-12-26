"""Groq, used when Gemini cannot answer. OpenAI-compatible API with strict JSON schemas."""

import time
from typing import Any

import httpx

from app.agent.llm.base import LLMError, LLMResult, LLMUsage, parse_object

BASE_URL = "https://api.groq.com/openai/v1"
MAX_WAIT = 3600.0  # the free plan also has a daily limit


class GroqProvider:
    name = "groq"

    def __init__(self, api_key: str, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._http = httpx.AsyncClient(
            base_url=BASE_URL, headers={"Authorization": f"Bearer {api_key}"}, transport=transport
        )

    async def generate_json(
        self, model: str, system: str, prompt: str, schema: dict[str, Any], timeout: float
    ) -> LLMResult:
        started = time.monotonic()
        body: dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "reading", "strict": True, "schema": strict(schema)},
            },
            "temperature": 0.2,
            "max_completion_tokens": 1000,  # reasoning tokens count too
        }
        if "gpt-oss" in model:
            body |= {"reasoning_effort": "low", "include_reasoning": False}
        elif "qwen" in model:
            body["reasoning_effort"] = "none"
        try:
            response = await self._http.post("/chat/completions", json=body, timeout=timeout)
        except httpx.HTTPError as exc:
            raise LLMError(type(exc).__name__) from exc
        if response.status_code == 400 and "does not match" in response.text[:2000]:
            raise LLMError("BAD_OUTPUT")
        if response.status_code != 200:
            raise LLMError(
                f"HTTP_{response.status_code}",
                retired=response.status_code == 404,
                retry_after=_retry_after(response),
            )
        try:
            payload = response.json()
            data = parse_object(payload["choices"][0]["message"]["content"])
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMError("BAD_OUTPUT") from exc
        usage = payload.get("usage") or {}
        return LLMResult(
            data={key: value for key, value in data.items() if value is not None},
            usage=LLMUsage(
                provider=self.name,
                model=model,
                ok=True,
                prompt_tokens=usage.get("prompt_tokens", 0),
                output_tokens=usage.get("completion_tokens", 0),
                latency_ms=int((time.monotonic() - started) * 1000),
            ),
        )


def strict(schema: dict[str, Any]) -> dict[str, Any]:
    """Turn the Gemini schema into the strict JSON Schema form: every field required, and
    optional ones nullable. One schema stays the single source for both providers."""
    optional = set(schema["properties"]) - set(schema.get("required", []))
    fields = {}
    for name, field in schema["properties"].items():
        kind = field["type"].lower()
        nullable = name in optional or field.get("nullable")
        fields[name] = {"type": [kind, "null"] if nullable else kind}
        if "enum" in field:
            fields[name]["enum"] = [*field["enum"], *([None] if nullable else [])]
    return {
        "type": "object",
        "properties": fields,
        "required": list(fields),
        "additionalProperties": False,
    }


def _retry_after(response: httpx.Response) -> float | None:
    try:
        return min(MAX_WAIT, float(response.headers.get("Retry-After", "")))
    except ValueError:
        return None
