"""Gemini, then Groq, then the local rules."""

import asyncio
import json
from datetime import date

import httpx
import pytest
from fakeredis import FakeAsyncRedis, FakeServer

from app.agent.intent.reader import ReadContext, read_message
from app.agent.intent.schema import IntentName, ModelReading
from app.agent.llm.base import LLMError, LLMUsage
from app.agent.llm.breaker import PAUSE_MAX, Breaker
from app.agent.llm.gemini import GeminiProvider
from app.agent.llm.groq import GroqProvider, strict
from app.agent.llm.router import LlmRouter, Route, cost_inr, get_llm
from app.agent.prompts.understand import SCHEMA
from app.core.config import get_settings
from app.core.redis import SharedState
from app.services.conversations import handle_customer_message
from tests.unit.test_agent import freeze, start  # noqa: F401 - fixtures

READING = {"intent": "question", "language": "en", "confidence": 0.9, "reply": "We can check."}
MESSAGE = "Rahul here 9876543210 rahul@mail.com, who are you people exactly"
PRIVATE = ["Rahul", "9876543210", "rahul@mail.com"]


def gemini(answer) -> GeminiProvider:
    return GeminiProvider("gemini-key", httpx.MockTransport(answer))


def groq(answer) -> GroqProvider:
    return GroqProvider("groq-key", httpx.MockTransport(answer))


def gemini_says(data) -> httpx.Response:
    parts = [{"text": json.dumps(data)}]
    return httpx.Response(200, json={"candidates": [{"content": {"parts": parts}}]})


def groq_says(data) -> httpx.Response:
    message = {"content": json.dumps(data)}
    usage = {"prompt_tokens": 800, "completion_tokens": 60}
    return httpx.Response(200, json={"choices": [{"message": message}], "usage": usage})


def chain(first, second, **more) -> LlmRouter:
    return LlmRouter([Route(gemini(first), "g"), Route(groq(second), "q")], 5, **more)


def timed_out(request):
    raise httpx.ReadTimeout("slow", request=request)


@pytest.mark.parametrize(
    "broken",
    [
        lambda _: httpx.Response(503),
        lambda _: httpx.Response(429, headers={"Retry-After": "20"}),
        lambda _: httpx.Response(401),
        lambda _: httpx.Response(404),
        lambda _: httpx.Response(200, text="<html>"),
        lambda _: httpx.Response(200, json={"candidates": []}),
        lambda _: gemini_says({"intent": "transfer_money"}),
        lambda _: gemini_says(["not", "an", "object"]),
        timed_out,
    ],
)
async def test_groq_answers_whatever_is_wrong_with_gemini(broken) -> None:
    router = chain(broken, lambda _: groq_says(READING))
    intent, usage = await read_message(router, "who are you people exactly", ReadContext())
    assert (intent.name, intent.source, intent.fallback) == (IntentName.QUESTION, "llm", False)
    assert [(u.provider, u.ok) for u in usage] == [("gemini", False), ("groq", True)]


async def test_the_rules_answer_when_both_are_down() -> None:
    router = chain(timed_out, lambda _: httpx.Response(500))
    intent, usage = await read_message(router, "please come tomorrow evening", ReadContext())
    assert intent.name is IntentName.RESCHEDULE and intent.slot == "evening"
    assert intent.fallback and [u.ok for u in usage] == [False, False]


async def test_gemini_is_enough_when_it_works() -> None:
    def never(_):
        raise AssertionError("Groq must not be called")

    result, usage = await chain(lambda _: gemini_says(READING), never).generate_json("", "", SCHEMA)
    assert result.data == READING and len(usage) == 1


async def test_neither_provider_receives_personal_data() -> None:
    sent: list[str] = []

    def record(status):
        def answer(request: httpx.Request) -> httpx.Response:
            sent.append(request.content.decode())
            return httpx.Response(status)

        return answer

    context = ReadContext(
        private=PRIVATE, history=["customer: [PRIVATE] called"], facts={"brand": "Plum"}
    )
    await read_message(chain(record(500), record(500)), MESSAGE, context)
    assert len(sent) == 2
    for body in sent:
        assert "who are you" in body
        assert not [value for value in PRIVATE if value in body]
        assert "gemini-key" not in body and "groq-key" not in body


async def test_a_timeout_skips_the_other_models_of_that_provider() -> None:
    asked = []

    def slow(request):
        asked.append(request.url.path)
        raise httpx.ReadTimeout("slow", request=request)

    provider = gemini(slow)
    router = LlmRouter(
        [
            Route(provider, "a"),
            Route(provider, "b"),
            Route(groq(lambda _: groq_says(READING)), "q"),
        ],
        5,
    )
    result, _ = await router.generate_json("", "", SCHEMA)
    assert result.usage.provider == "groq" and len(asked) == 1


async def test_groq_gets_strict_json_and_reads_limits() -> None:
    seen = {}

    def answer(request):
        seen.update(json.loads(request.content))
        return httpx.Response(429, headers={"Retry-After": "7.5"})

    with pytest.raises(LLMError) as caught:
        await groq(answer).generate_json("openai/gpt-oss-120b", "s", "p", SCHEMA, 5)
    assert (caught.value.code, caught.value.retry_after) == ("HTTP_429", 7.5)
    assert "groq-key" not in repr(caught.value)
    assert seen["response_format"]["json_schema"]["strict"] is True


def test_the_strict_schema_follows_the_gemini_one() -> None:
    made = strict(SCHEMA)
    assert made["additionalProperties"] is False
    assert set(made["required"]) == set(made["properties"]) == set(SCHEMA["properties"])
    assert made["properties"]["slot"]["type"] == ["string", "null"]
    assert None in made["properties"]["slot"]["enum"]
    assert None not in made["properties"]["intent"]["enum"]


async def test_nulls_from_groq_do_not_cost_the_confidence() -> None:
    data = {**READING, "day_offset": None, "slot": None, "refusal_reason": None}
    result = await groq(lambda _: groq_says(data)).generate_json("m", "", "", SCHEMA, 5)
    assert result.data == READING
    assert ModelReading.lenient(result.data).confidence == 0.9


def test_an_unknown_model_is_never_cheap() -> None:
    known = LLMUsage("groq", "openai/gpt-oss-20b", True, 1_000_000, 0)
    unknown = LLMUsage("groq", "brand-new", True, 1_000_000, 0)
    assert cost_inr(unknown, 90) > cost_inr(known, 90)


# -- circuit breaker -----------------------------------------------------------------------


class Clock:
    now = 1000.0

    def __call__(self) -> float:
        return self.now


def shared(server: FakeServer) -> SharedState:
    return SharedState(FakeAsyncRedis(server=server, decode_responses=True), "ndr:test:")


async def test_the_pause_grows_and_ends_with_a_good_answer() -> None:
    clock = Clock()
    breaker, pauses = Breaker(clock=clock), []
    for _ in range(8):
        pauses.append(await breaker.failed("m", LLMError("HTTP_503")))
        clock.now += pauses[-1] + 1
    assert pauses[0] <= 5 < pauses[4] and max(pauses) <= PAUSE_MAX
    await breaker.succeeded("m")
    assert breaker.view("m")["state"] == "ready"


async def test_a_delay_named_by_the_provider_is_respected() -> None:
    assert await Breaker().failed("m", LLMError("HTTP_429", retry_after=37)) >= 37


async def test_requests_that_fail_together_count_once() -> None:
    breaker = Breaker()
    pauses = [await breaker.failed("m", LLMError("HTTP_503")) for _ in range(10)]
    assert max(pauses) <= 5


async def test_only_one_request_tests_a_model_that_was_down() -> None:
    clock = Clock()
    breaker = Breaker(clock=clock)
    clock.now += await breaker.failed("m", LLMError("HTTP_503")) + 1
    assert [await breaker.admit("m", 5) for _ in range(4)] == [True, False, False, False]
    await breaker.succeeded("m")
    assert await breaker.admit("m", 5)


async def test_a_second_process_learns_that_a_model_is_down() -> None:
    server, clock = FakeServer(), Clock()
    one, two = Breaker(shared(server), clock), Breaker(shared(server), clock)
    pause = await one.failed("m", LLMError("HTTP_503"))
    await two.refresh(["m"])
    assert not await two.admit("m", 5)
    # One trial for both processes together, and the good news travels as well.
    clock.now += pause + 1
    trials = await asyncio.gather(one.admit("m", 5), two.admit("m", 5))
    assert sorted(trials) == [False, True]
    await one.succeeded("m")
    await two.refresh(["m"])
    assert two.view("m")["state"] == "ready"


async def test_the_breaker_works_alone_when_redis_is_down() -> None:
    server = FakeServer()
    breaker = Breaker(shared(server))
    server.connected = False
    await breaker.failed("m", LLMError("HTTP_503"))
    await breaker.refresh(["m"])
    assert not await breaker.admit("m", 5)


async def test_fifty_customers_during_an_outage_do_not_hammer_the_provider() -> None:
    calls = {"gemini": 0, "groq": 0}

    def down(_):
        calls["gemini"] += 1
        return httpx.Response(503)

    def up(_):
        calls["groq"] += 1
        return groq_says(READING)

    router = chain(down, up)
    for _ in range(5):
        answers = await asyncio.gather(*(router.generate_json("", "", SCHEMA) for _ in range(10)))
        assert all(result.usage.provider == "groq" for result, _ in answers)
    assert calls["groq"] == 50 and calls["gemini"] <= 10


def test_model_dates_are_still_checked_by_the_rules() -> None:
    from app.agent.intent.reader import merge
    from app.agent.intent.rules import read

    today = date(2026, 12, 26)
    local, _ = read("tomorrow evening", today)
    model = ModelReading.lenient({"intent": "reschedule", "day_offset": 9, "slot": "morning"})
    merged = merge(local, model, today)
    assert (merged.date, merged.slot) == (date(2026, 12, 27), "evening")


def test_the_configured_order(monkeypatch) -> None:
    monkeypatch.setenv("LLM_API_KEY", "a")
    monkeypatch.setenv("LLM_MODEL", "g1")
    monkeypatch.setenv("LLM_FALLBACK_MODELS", "g1,g2")
    monkeypatch.setenv("GROQ_API_KEY", "b")
    monkeypatch.setenv("GROQ_MODELS", "q1")
    get_settings.cache_clear()
    get_llm.cache_clear()
    assert [r.name for r in get_llm().routes] == ["gemini:g1", "groq:q1", "gemini:g2"]


async def test_only_gemini_may_word_a_reply() -> None:
    invented = {**READING, "reply": "Yes, you can open the parcel first."}
    text = "can I open the parcel first"
    router = chain(lambda _: httpx.Response(503), lambda _: groq_says(invented))
    assert (await read_message(router, text, ReadContext()))[0].reply == ""
    router = chain(lambda _: gemini_says(READING), timed_out)
    assert (await read_message(router, text, ReadContext()))[0].reply == READING["reply"]


async def test_a_question_nobody_can_answer_goes_to_the_team(start) -> None:  # noqa: F811
    chat = await start()
    router = chain(lambda _: httpx.Response(503), lambda _: groq_says(READING))
    said = await handle_customer_message(
        chat.id, "can I open the parcel first", chat.client, router
    )
    assert "operations team will check" in said[0] and "Which day" in said[0]
