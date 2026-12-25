import httpx
import pytest

from app.agent.intent.schema import ModelReading
from app.agent.llm.base import LLMError, LLMResult, LLMUsage
from app.agent.llm.gemini import GeminiProvider, parse_object
from app.agent.llm.router import PAUSE_MAX, LlmRouter


class Scripted:
    """Plays one outcome per call: an error, or data."""

    name = "scripted"

    def __init__(self, *outcomes) -> None:
        self.outcomes, self.calls = list(outcomes), []

    async def generate_json(self, model, system, prompt, schema, timeout) -> LLMResult:
        self.calls.append((model, timeout))
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, LLMError):
            raise outcome
        return LLMResult(outcome, LLMUsage(self.name, model, True))


async def ask(router: LlmRouter):
    return await router.generate_json("", "", {})


async def test_second_model_answers_when_the_first_fails() -> None:
    provider = Scripted(LLMError("HTTP_503"), {"intent": "confirm"})
    result, usage = await ask(LlmRouter(provider, ["a", "b"], 5))
    assert result.data == {"intent": "confirm"}
    assert [(u.model, u.ok) for u in usage] == [("a", False), ("b", True)]


async def test_pause_grows_and_ends_with_a_good_answer() -> None:
    router = LlmRouter(Scripted(), ["a"], 5)
    pauses = [router._pause("a", LLMError("HTTP_503")) for _ in range(8)]
    assert pauses[0] <= 5 and pauses[4] > pauses[0] and max(pauses) <= PAUSE_MAX
    router.provider = Scripted({"intent": "confirm"})
    await ask(router)
    assert router._failures == {}


async def test_named_delay_is_respected() -> None:
    router = LlmRouter(Scripted(), ["a"], 5)
    assert router._pause("a", LLMError("HTTP_429", retry_after=37)) >= 37


async def test_unusable_output_does_not_bench_the_model() -> None:
    provider = Scripted(LLMError("BAD_OUTPUT"), {"intent": "deny"})
    router = LlmRouter(provider, ["a"], 5)
    assert (await ask(router))[0] is None
    assert (await ask(router))[0].data == {"intent": "deny"}


async def test_benched_and_retired_models_are_not_called() -> None:
    provider = Scripted(LLMError("HTTP_404", retired=True), LLMError("HTTP_429"))
    router = LlmRouter(provider, ["gone", "busy"], 5)
    await ask(router)
    assert (await ask(router)) == (None, [])
    assert len(provider.calls) == 2


async def test_all_attempts_share_one_time_budget() -> None:
    provider = Scripted(LLMError("ReadTimeout"), {"intent": "confirm"})
    await ask(LlmRouter(provider, ["a", "b"], timeout=6, budget=4))
    assert all(timeout <= 4 for _, timeout in provider.calls)


@pytest.mark.parametrize(
    "text", ['{"a": 1}', '```json\n{"a": 1}\n```', 'Here you go: {"a": 1} Thanks!']
)
def test_json_is_recovered_from_wrapping(text) -> None:
    assert parse_object(text) == {"a": 1}


@pytest.mark.parametrize("text", ["", "no json", "[1]", "{broken"])
def test_anything_else_is_rejected(text) -> None:
    with pytest.raises(ValueError):
        parse_object(text)


async def test_gemini_retry_delay_is_read_and_the_key_is_not_in_the_error() -> None:
    body = {"error": {"details": [{"retryDelay": "17s"}]}}
    transport = httpx.MockTransport(lambda _: httpx.Response(429, json=body))
    with pytest.raises(LLMError) as caught:
        await GeminiProvider("top-secret", transport).generate_json("m", "", "", {}, 1)
    assert (caught.value.code, caught.value.retry_after) == ("HTTP_429", 17)
    assert "top-secret" not in repr(caught.value)


def test_out_of_range_optional_fields_are_dropped() -> None:
    reading = ModelReading.lenient(
        {"intent": "reschedule", "day_offset": -3, "slot": "night", "confidence": 7}
    )
    assert (reading.intent, reading.day_offset, reading.slot) == ("reschedule", None, None)
    assert ModelReading.lenient({"intent": "transfer_money"}) is None
    assert ModelReading.lenient({}) is None
