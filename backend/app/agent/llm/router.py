"""Try the configured model, then the fallbacks. The agent keeps working if all of them fail."""

import random
import time
from functools import lru_cache
from typing import Any

from app.agent.llm.base import LLMError, LLMProvider, LLMResult, LLMUsage
from app.agent.llm.gemini import GeminiProvider
from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# USD per 1M tokens (input, output), standard paid tier, from the Gemini pricing page on
# 25 Dec 2026. Unknown models are priced at the highest listed rate so cost is never understated.
PRICES = {"gemini-3.5-flash-lite": (0.30, 2.50), "gemini-3.1-flash-lite": (0.25, 1.50)}
# Seconds a failing model is left alone. It doubles with every failure in a row.
PAUSE_BASE, PAUSE_MAX = 5.0, 120.0
REFUSED = {"HTTP_401", "HTTP_403"}  # a wrong key does not fix itself
MIN_ATTEMPT_SECONDS = 1.5


def cost_inr(usage: LLMUsage, usd_inr: float) -> float:
    into, out = PRICES.get(usage.model, max(PRICES.values()))
    return (usage.prompt_tokens * into + usage.output_tokens * out) / 1_000_000 * usd_inr


class LlmRouter:
    def __init__(
        self,
        provider: LLMProvider | None,
        models: list[str],
        timeout: float,
        budget: float | None = None,
    ) -> None:
        self.provider = provider
        self.models = list(dict.fromkeys(m for m in models if m))
        self.timeout = timeout
        self.budget = budget or timeout * 2  # for all models together: a customer is waiting
        self._failures: dict[str, int] = {}
        self._skip_until: dict[str, float] = {}

    async def generate_json(
        self, system: str, prompt: str, schema: dict[str, Any]
    ) -> tuple[LLMResult | None, list[LLMUsage]]:
        """Return the first good answer plus a usage record for every attempt."""
        attempts: list[LLMUsage] = []
        if self.provider is None:
            return None, attempts
        started = time.monotonic()
        for model in self.models:
            now = time.monotonic()
            left = self.budget - (now - started)
            if self._skip_until.get(model, 0) > now or left < min(
                MIN_ATTEMPT_SECONDS, self.timeout
            ):
                continue
            try:
                result = await self.provider.generate_json(
                    model, system, prompt, schema, min(self.timeout, left)
                )
                self._failures.pop(model, None)
                attempts.append(result.usage)
                return result, attempts
            except LLMError as exc:
                pause = self._pause(model, exc)
                self._skip_until[model] = time.monotonic() + pause
                level = logger.error if exc.code in REFUSED else logger.warning
                level("LLM %s unavailable: %s, next try in %.0fs", model, exc.code, pause)
                latency = int((time.monotonic() - now) * 1000)
                attempts.append(
                    LLMUsage(self.provider.name, model, False, latency_ms=latency, error=exc.code)
                )
        return None, attempts

    def _pause(self, model: str, exc: LLMError) -> float:
        if exc.retired:
            return float("inf")
        if exc.code == "BAD_OUTPUT":
            return 0.0  # the model is up; only this answer was unusable
        if exc.code in REFUSED:
            return 600.0
        failures = self._failures[model] = self._failures.get(model, 0) + 1
        ceiling = min(PAUSE_MAX, PAUSE_BASE * 2 ** (failures - 1))
        return max(exc.retry_after or 0.0, random.uniform(ceiling / 2, ceiling))


@lru_cache
def get_llm() -> LlmRouter:
    settings = get_settings()
    provider: LLMProvider | None = None
    if settings.llm_provider == "gemini" and settings.llm_api_key:
        provider = GeminiProvider(settings.llm_api_key)
    models = [settings.llm_model, *settings.llm_fallback_models.split(",")]
    return LlmRouter(
        provider,
        [m.strip() for m in models],
        settings.llm_timeout_seconds,
        settings.llm_budget_seconds,
    )
