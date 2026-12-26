"""The customer waits for at most one AI budget, whatever the providers do."""

import asyncio
import contextlib
import time

import httpx
import pytest

from app.agent.intent.reader import ReadContext, read_message
from app.agent.intent.schema import IntentName
from app.agent.llm.gemini import GeminiProvider
from app.agent.llm.groq import GroqProvider
from app.agent.llm.router import LlmRouter, Route

TIMEOUT, BUDGET, SLACK = 0.6, 1.6, 0.35
HEAD = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 90000000\r\n\r\n"


class Bad:
    """A real local server that misbehaves in one chosen way."""

    def __init__(self, how: str) -> None:
        self.how, self.open, self.asked = how, 0, 0

    async def handle(self, reader, writer) -> None:
        self.asked += 1
        self.open += 1
        with contextlib.suppress(ConnectionError, OSError):
            if self.how == "silent":
                await reader.read()
            elif self.how == "half a header":
                writer.write(HEAD[:30])
                await reader.read()
            elif self.how == "slow headers":
                for byte in HEAD:
                    writer.write(bytes([byte]))
                    await writer.drain()
                    await asyncio.sleep(0.1)
            elif self.how in {"drip", "flood"}:
                writer.write(HEAD)
                while not reader.at_eof():
                    writer.write(b" " * (65536 if self.how == "flood" else 1))
                    await writer.drain()
                    await asyncio.sleep(0 if self.how == "flood" else 0.1)
        self.open -= 1
        writer.close()


class Redirect(httpx.AsyncHTTPTransport):
    def __init__(self, port: int) -> None:
        super().__init__()
        self.port = port

    async def handle_async_request(self, request):
        request.url = request.url.copy_with(scheme="http", host="127.0.0.1", port=self.port)
        return await super().handle_async_request(request)


@contextlib.asynccontextmanager
async def router(how: str):
    bad = Bad(how)
    server = await asyncio.start_server(bad.handle, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    gemini = GeminiProvider("k", Redirect(port))
    groq = GroqProvider("k", Redirect(port))
    yield LlmRouter([Route(gemini, "g"), Route(groq, "q")], TIMEOUT, BUDGET), bad
    server.close()
    server.close_clients()


KINDS = ["silent", "half a header", "slow headers", "drip", "flood"]


@pytest.mark.parametrize("how", KINDS)
async def test_the_rules_answer_when_the_budget_is_spent(how) -> None:
    async with router(how) as (chain, bad):
        started = time.monotonic()
        async with asyncio.timeout(5):
            intent, usage = await read_message(chain, "please come tomorrow evening", ReadContext())
        assert time.monotonic() - started < BUDGET + SLACK
        assert intent.name is IntentName.RESCHEDULE and intent.fallback
        assert [u.provider for u in usage] == ["gemini", "groq"] and not any(u.ok for u in usage)
        # Nothing keeps running in the background.
        for _ in range(20):
            await asyncio.sleep(0.05)
            if not bad.open:
                break
        assert bad.asked == 2 and bad.open == 0


async def test_shared_state_counts_towards_the_budget() -> None:
    async with router("silent") as (chain, _):

        async def slow(_) -> None:
            await asyncio.sleep(5)

        chain.breaker.refresh = slow
        started = time.monotonic()
        async with asyncio.timeout(3):
            assert await chain.generate_json("", "", {}) == (None, [])
        assert time.monotonic() - started < BUDGET + SLACK


async def test_a_customer_who_leaves_is_not_mistaken_for_a_timeout() -> None:
    async with router("silent") as (chain, _):
        task = asyncio.create_task(chain.generate_json("", "", {}))
        await asyncio.sleep(0.1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert chain.breaker.view("gemini:g")["state"] == "ready"


async def test_a_refused_gemini_key_is_left_alone_for_long() -> None:
    body = {"error": {"code": 400, "details": [{"reason": "API_KEY_INVALID"}]}}
    provider = GeminiProvider("k", httpx.MockTransport(lambda _: httpx.Response(400, json=body)))
    chain = LlmRouter([Route(provider, "g")], TIMEOUT)
    _, usage = await chain.generate_json("", "", {})
    assert usage[0].error == "HTTP_401"
    assert chain.breaker.view("gemini:g")["retry_in_seconds"] > 500
