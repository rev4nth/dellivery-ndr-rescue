import json
import time
from typing import Any

import httpx

from app.agent.llm.base import LLMError, LLMResult, LLMUsage

BASE_URL = "https://generativelanguage.googleapis.com/v1beta"


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: str, transport: httpx.AsyncBaseTransport | None = None) -> None:
        # The key travels in a header so it can never appear in a logged URL.
        self._http = httpx.AsyncClient(
            base_url=BASE_URL, headers={"x-goog-api-key": api_key}, transport=transport
        )

    async def generate_json(
        self, model: str, system: str, prompt: str, schema: dict[str, Any], timeout: float
    ) -> LLMResult:
        started = time.monotonic()
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseSchema": schema,
                "temperature": 0.2,
                "maxOutputTokens": 600,
            },
        }
        try:
            response = await self._http.post(
                f"/models/{model}:generateContent", json=body, timeout=timeout
            )
        except httpx.HTTPError as exc:
            raise LLMError(type(exc).__name__) from exc
        if response.status_code != 200:
            raise LLMError(f"HTTP_{response.status_code}", retired=response.status_code == 404)
        try:
            payload = response.json()
            text = "".join(
                part.get("text", "") for part in payload["candidates"][0]["content"]["parts"]
            )
            data = json.loads(text)
        except (KeyError, IndexError, ValueError) as exc:
            raise LLMError("BAD_OUTPUT") from exc
        usage = payload.get("usageMetadata", {})
        return LLMResult(
            data=data,
            usage=LLMUsage(
                provider=self.name,
                model=model,
                ok=True,
                prompt_tokens=usage.get("promptTokenCount", 0),
                output_tokens=usage.get("candidatesTokenCount", 0)
                + usage.get("thoughtsTokenCount", 0),
                latency_ms=int((time.monotonic() - started) * 1000),
            ),
        )
