"""Gemini, then Groq, then a second Gemini model if time is left. If none answers, the caller
uses the local rules.

Each model gets one attempt per message: the retry is the next model, because a customer is
waiting and an overloaded model rarely recovers within a second.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from functools import lru_cache
from typing import Any

from app.agent.llm.base import LLMError, LLMProvider, LLMResult, LLMUsage
from app.agent.llm.breaker import REFUSED, Breaker
from app.agent.llm.gemini import GeminiProvider
from app.agent.llm.groq import GroqProvider
from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.redis import get_state

logger = get_logger(__name__)

# USD per 1M tokens (input, output) on the paid plans, from the providers' pricing pages on
# 26 Dec 2026. Unknown models get the highest listed rate so cost is never understated.
PRICES = {
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-3.1-flash-lite": (0.25, 1.50),
    "openai/gpt-oss-120b": (0.33, 0.71),
    "openai/gpt-oss-20b": (0.17, 0.36),
    "qwen/qwen3.8-27b": (0.80, 4.00),
}
MIN_ATTEMPT_SECONDS = 1.5
RECORD_SECONDS = 0.1  # kept free, so that a cancelled last attempt is still recorded


def cost_inr(usage: LLMUsage, usd_inr: float) -> float:
    into, out = PRICES.get(usage.model, max(PRICES.values()))
    return (usage.prompt_tokens * into + usage.output_tokens * out) / 1_000_000 * usd_inr


@dataclass(frozen=True)
class Route:
    provider: LLMProvider
    model: str

    @property
    def name(self) -> str:
        return f"{self.provider.name}:{self.model}"


class LlmRouter:
    def __init__(
        self,
        routes: list[Route],
        timeout: float,
        budget: float | None = None,
        breaker: Breaker | None = None,
    ) -> None:
        self.routes = routes
        self.timeout = timeout
        self.budget = budget or timeout * 2  # for all models together: a customer is waiting
        self.breaker = breaker or Breaker()

    async def generate_json(
        self,
        system: str,
        prompt: str,
        schema: dict[str, Any],
        usable: Callable[[dict[str, Any]], bool] = bool,
    ) -> tuple[LLMResult | None, list[LLMUsage]]:
        """Return the first usable answer plus a usage record for every attempt.

        `budget` is a hard limit for everything in here: connecting, reading, all models and the
        shared state. When it is spent, the running request is cancelled.
        """
        attempts: list[LLMUsage] = []
        if not self.routes:
            return None, attempts
        try:
            async with asyncio.timeout(self.budget):
                return await self._first_answer(system, prompt, schema, usable, attempts), attempts
        except TimeoutError:
            logger.warning("AI budget of %.0fs is spent", self.budget)
            return None, attempts

    async def _first_answer(
        self,
        system: str,
        prompt: str,
        schema: dict[str, Any],
        usable: Callable[[dict[str, Any]], bool],
        attempts: list[LLMUsage],
    ) -> LLMResult | None:
        started = time.monotonic()
        await self.breaker.refresh(route.name for route in self.routes)
        unreachable: set[str] = set()
        for route in self.routes:
            now = time.monotonic()
            left = self.budget - RECORD_SECONDS - (now - started)
            if left < min(MIN_ATTEMPT_SECONDS, self.timeout):
                break
            limit = min(self.timeout, left)
            if route.provider.name in unreachable:
                continue
            if not await self.breaker.admit(route.name, limit + 1):
                continue
            try:
                result = await _within(
                    limit, route.provider.generate_json(route.model, system, prompt, schema, limit)
                )
            except LLMError as exc:
                latency = int((time.monotonic() - now) * 1000)
                name, model = route.provider.name, route.model
                attempts.append(LLMUsage(name, model, False, latency_ms=latency, error=exc.code))
                if exc.code == "BAD_OUTPUT":  # the model is up; only this answer was unusable
                    await self.breaker.succeeded(route.name)
                    continue
                pause = await self.breaker.failed(route.name, exc)
                level = logger.error if exc.code in REFUSED else logger.warning
                level("LLM %s unavailable: %s, next try in %.0fs", route.name, exc.code, pause)
                if exc.code in REFUSED or not exc.code.startswith("HTTP_"):
                    unreachable.add(name)  # its other models would fail the same way
                continue
            await self.breaker.succeeded(route.name)
            if usable(result.data):
                attempts.append(result.usage)
                return result
            attempts.append(replace(result.usage, ok=False, error="INVALID_OUTPUT"))
        return None

    async def health(self) -> list[dict[str, Any]]:
        """The state of every model, in the order they are tried."""
        await self.breaker.refresh(route.name for route in self.routes)
        return [
            {
                "provider": route.provider.name,
                "model": route.model,
                **self.breaker.view(route.name),
            }
            for route in self.routes
        ]


async def _within(seconds: float, answer: Awaitable[LLMResult]) -> LLMResult:
    """Cancel an attempt that takes too long, even if the provider keeps sending something."""
    try:
        async with asyncio.timeout(seconds):
            return await answer
    except TimeoutError as exc:
        raise LLMError("DEADLINE") from exc


def _names(*lists: str) -> list[str]:
    return list(dict.fromkeys(m.strip() for text in lists for m in text.split(",") if m.strip()))


@lru_cache
def get_llm() -> LlmRouter:
    settings = get_settings()
    first: list[Route] = []
    second: list[Route] = []
    if settings.llm_provider == "gemini" and settings.llm_api_key:
        gemini = GeminiProvider(settings.llm_api_key)
        names = _names(settings.llm_model, settings.llm_fallback_models)
        first = [Route(gemini, model) for model in names]
    if settings.groq_api_key:
        groq = GroqProvider(settings.groq_api_key)
        second = [Route(groq, model) for model in _names(settings.groq_models)]
    # Groq before the second Gemini model: that one often shares the trouble of the first.
    routes = first[:1] + second + first[1:]
    return LlmRouter(
        routes, settings.llm_timeout_seconds, settings.llm_budget_seconds, Breaker(get_state())
    )
