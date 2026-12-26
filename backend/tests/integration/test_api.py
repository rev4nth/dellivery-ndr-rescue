"""HTTP contract tests on the offline database and fake TMS."""

import httpx
import pytest
from fakeredis import FakeAsyncRedis, FakeServer
from fastapi.testclient import TestClient

from app.agent.llm import LlmRouter
from app.agent.llm.gemini import GeminiProvider
from app.agent.llm.router import Route
from app.core import database
from app.core.config import get_settings
from app.core.redis import SharedState
from app.integrations.tms import TmsClient, TmsClientConfig
from app.services import conversations, eval_keys, evaluation, metrics
from tests.support.fake_tms import FakeTms, make_ndr

START = {"awb": "DLVT000000", "tms_api_key": "grader-secret"}


@pytest.fixture
def api(db, monkeypatch):
    monkeypatch.setenv("EVAL_HOOKS_ENABLED", "true")
    monkeypatch.setenv("OPS_API_TOKEN", "desk")
    monkeypatch.setenv("DATABASE_URL", "")
    get_settings.cache_clear()
    fake = FakeTms([make_ndr(0), make_ndr(1)])
    monkeypatch.setattr(evaluation, "client_for_key", lambda key: fake.client())
    monkeypatch.setattr(conversations, "get_llm", lambda: LlmRouter([], 1))
    from app.main import create_app

    with TestClient(create_app()) as client:
        database.set_session_factory(db)  # startup cleared it because DATABASE_URL is blank
        client.fake = fake
        yield client
    get_settings.cache_clear()


def test_eval_contract_is_exact(api, caplog) -> None:
    started = api.post("/api/eval/conversations", json=START)
    assert started.status_code == 200
    body = started.json()
    assert set(body) == {"conversation_id", "messages"}
    assert [set(m) for m in body["messages"]] == [{"text"}]
    url = f"/api/eval/conversations/{body['conversation_id']}/messages"
    turn = api.post(url, json={"text": "I never ordered this. Cancel it."})
    assert set(turn.json()) == {"messages"} and set(turn.json()["messages"][0]) == {"text"}
    api.post(url, json={"text": "Yes, correct"})
    assert api.fake.events("DLVT000000") == ["RTO_CONFIRMED"]
    assert "grader-secret" not in caplog.text


def test_eval_errors(api) -> None:
    missing = {**START, "awb": "NOPE"}
    assert api.post("/api/eval/conversations", json=missing).status_code == 404
    assert api.post("/api/eval/conversations/x/messages", json={"text": "a"}).status_code == 404


def test_restarting_the_same_awb_gives_a_fresh_conversation(api) -> None:
    ids = {
        api.post("/api/eval/conversations", json=START).json()["conversation_id"] for _ in range(3)
    }
    assert len(ids) == 3


def test_parallel_conversations_do_not_mix(api) -> None:
    urls = []
    for awb in ("DLVT000000", "DLVT000001"):
        cid = api.post("/api/eval/conversations", json={**START, "awb": awb}).json()
        urls.append(f"/api/eval/conversations/{cid['conversation_id']}/messages")
    api.post(urls[0], json={"text": "I don't want it anymore, return it"})
    api.post(urls[1], json={"text": "Can I pay online instead?"})
    api.post(urls[1], json={"text": "yes"})
    api.post(urls[0], json={"text": "yes"})
    assert api.fake.events("DLVT000000") == ["RTO_CONFIRMED"]
    assert api.fake.events("DLVT000001") == ["PAYMENT_LINK_SENT"]


def test_desk_needs_token_masks_pii_and_takes_over(api) -> None:
    cid = api.post("/api/eval/conversations", json=START).json()["conversation_id"]
    assert api.get("/api/v1/cases").status_code == 401
    api.headers["X-Ops-Token"] = "desk"
    listing = api.get("/api/v1/cases", params={"source": "eval"})
    row = listing.json()["data"][0]
    assert row["phone"] == "******6851" and row["customer"] == "Sneha Y."

    base = f"/api/v1/conversations/{cid}"
    message = {"actor": "Fatima", "text": "Hello, this is Fatima"}
    assert api.post(f"{base}/messages", json=message).status_code == 409
    assert api.post(f"{base}/takeover", json={"actor": "Fatima"}).status_code == 204
    assert api.post(f"{base}/messages", json=message).status_code == 204
    silent = api.post(f"/api/eval/conversations/{cid}/messages", json={"text": "tomorrow morning"})
    assert silent.json() == {"messages": []}
    api.post(f"{base}/release", json={"actor": "Fatima"})
    back = api.post(f"/api/eval/conversations/{cid}/messages", json={"text": "monday morning"})
    assert back.json()["messages"]

    detail = api.get(f"/api/v1/cases/{row['id']}").json()
    kinds = [event["type"] for event in detail["timeline"]]
    assert "takeover_started" in kinds and "takeover_ended" in kinds
    assert [m["sender"] for m in detail["messages"]][:3] == ["agent", "human", "customer"]


def test_desk_cannot_message_after_stop(api) -> None:
    api.headers["X-Ops-Token"] = "desk"
    cid = api.post("/api/eval/conversations", json=START).json()["conversation_id"]
    api.post(f"/api/eval/conversations/{cid}/messages", json={"text": "STOP"})
    base = f"/api/v1/conversations/{cid}"
    api.post(f"{base}/takeover", json={"actor": "F"})
    refused = api.post(f"{base}/messages", json={"actor": "F", "text": "hi"})
    assert refused.json()["error"]["code"] == "OPTED_OUT"


def test_metrics_come_from_rows(api) -> None:
    api.headers["X-Ops-Token"] = "desk"
    empty = api.get("/api/v1/metrics", params={"source": "eval"}).json()
    assert empty["totals"]["cases"] == 0 and empty["cost"]["per_rescue_inr"] is None
    cid = api.post("/api/eval/conversations", json=START).json()["conversation_id"]
    for text in ("Can I pay online?", "yes"):
        api.post(f"/api/eval/conversations/{cid}/messages", json={"text": text})
    after = api.get("/api/v1/metrics", params={"source": "eval"}).json()
    assert after["totals"]["rescued"] == 1 and after["rates"]["rescued_pct_of_replied"] == 100


def test_cors_allows_only_the_configured_console(monkeypatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "https://console.example")
    get_settings.cache_clear()
    from app.main import create_app

    client = TestClient(create_app())
    ask = {
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "x-ops-token,content-type",
    }
    allowed = client.options("/api/v1/cases", headers={"Origin": "https://console.example", **ask})
    other = client.options("/api/v1/cases", headers={"Origin": "https://evil.example", **ask})
    get_settings.cache_clear()

    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == "https://console.example"
    assert "access-control-allow-credentials" not in allowed.headers
    assert "access-control-allow-origin" not in other.headers


def test_brand_settings_need_a_token_and_are_validated(api) -> None:
    api.post("/api/eval/conversations", json=START)
    change = {
        "actor": "Fatima",
        "brand": "Nobody",
        "tone": "formal",
        "actions": ["rto"],
        "languages": ["en"],
        "voice_call": True,
    }
    desk = {"X-Ops-Token": "desk"}
    assert api.get("/api/v1/brands").status_code == 401
    assert api.post("/api/v1/brands", json=change).status_code == 401
    assert api.post("/api/v1/brands", json=change, headers=desk).status_code == 404
    for bad in ({"actions": []}, {"tone": "rude"}, {"languages": ["fr"]}):
        assert api.post("/api/v1/brands", json={**change, **bad}, headers=desk).status_code == 422


def test_a_lost_race_to_start_a_conversation_is_retried(api, monkeypatch) -> None:
    from sqlalchemy.exc import IntegrityError

    real, failures = evaluation.open_conversation, [IntegrityError("insert", {}, Exception())]

    def racy(*args, **kwargs):
        if failures:
            raise failures.pop()
        return real(*args, **kwargs)

    monkeypatch.setattr(evaluation, "open_conversation", racy)
    assert api.post("/api/eval/conversations", json=START).status_code == 200


def test_desk_endpoints_need_a_token(api) -> None:
    some_id = "00000000-0000-0000-0000-000000000000"
    for path in ("cases", f"cases/{some_id}", "metrics", "activity", "worker", "brands"):
        assert api.get(f"/api/v1/{path}").status_code == 401, path
        assert api.get(f"/api/v1/{path}", headers={"X-Ops-Token": "wrong"}).status_code == 401, path
    for action in ("takeover", "release", "messages", "notes", "call"):
        path = f"/api/v1/conversations/{some_id}/{action}"
        assert api.post(path, json={"actor": "x", "text": "y"}).status_code == 401, path


def test_eval_key_and_token_never_come_back(api) -> None:
    started = api.post("/api/eval/conversations", json=START)
    everything = started.text
    for path in ("cases?source=eval", "metrics?source=eval", "activity", "worker", "brands"):
        everything += api.get(f"/api/v1/{path}", headers={"X-Ops-Token": "desk"}).text
    everything += api.get("/health").text + api.get("/api/v1/status").text
    assert "grader-secret" not in everything and '"desk"' not in everything


def test_the_demo_token_can_work_but_not_change_brands(api, monkeypatch) -> None:
    demo = {"X-Ops-Token": "demo"}
    assert api.get("/api/v1/cases", headers=demo).status_code == 401  # off unless configured
    monkeypatch.setenv("DEMO_API_TOKEN", "demo")
    get_settings.cache_clear()
    assert api.get("/api/v1/cases", headers=demo).status_code == 200
    started = api.post("/api/eval/conversations", json=START).json()
    path = f"/api/v1/conversations/{started['conversation_id']}/takeover"
    assert api.post(path, json={"actor": "Reviewer"}, headers=demo).status_code == 204
    change = {
        "actor": "Reviewer",
        "brand": "Plum",
        "tone": "formal",
        "actions": ["rto"],
        "languages": ["en"],
        "voice_call": True,
    }
    assert api.post("/api/v1/brands", json=change, headers=demo).status_code == 403
    assert api.post("/api/v1/brands", json=change, headers={"X-Ops-Token": "desk"}).is_success
    assert api.get("/api/v1/cases", headers={"X-Ops-Token": ""}).status_code == 401


# -- Redis and AI providers ----------------------------------------------------------------


@pytest.fixture
def redis(monkeypatch):
    server = FakeServer()
    state = SharedState(FakeAsyncRedis(server=server, decode_responses=True), "ndr:test:")
    for module in ("services.eval_keys", "services.metrics", "services.health"):
        monkeypatch.setattr(f"app.{module}.get_state", lambda: state)
    return server


@pytest.mark.parametrize("redis_up", [True, False])
def test_an_evaluation_continues_after_the_backend_is_replaced(api, redis, redis_up) -> None:
    redis.connected = redis_up
    started = api.post("/api/eval/conversations", json=START).json()
    url = f"/api/eval/conversations/{started['conversation_id']}/messages"
    assert api.post(url, json={"text": "I never ordered this. Cancel it."}).status_code == 200
    eval_keys._keys.clear()  # a new process starts with an empty memory
    answer = api.post(url, json={"text": "yes"})
    assert answer.status_code == (200 if redis_up else 404)
    assert api.fake.events("DLVT000000") == (["RTO_CONFIRMED"] if redis_up else [])


def test_losing_redis_does_not_make_the_service_unhealthy(api, redis) -> None:
    assert api.get("/health").json()["redis"] == {"configured": True, "connected": True}
    redis.connected = False
    answer = api.get("/health")
    assert answer.status_code == 200 and answer.json()["status"] == "ok"
    assert answer.json()["redis"] == {"configured": True, "connected": False}


def test_the_worker_status_keeps_its_fields_and_adds_the_new_ones(api, monkeypatch) -> None:
    down = GeminiProvider("k", httpx.MockTransport(lambda _: httpx.Response(429)))
    router = LlmRouter([Route(down, "g")], 5)
    monkeypatch.setattr(metrics, "get_llm", lambda: router)
    monkeypatch.setattr(conversations, "get_llm", lambda: router)
    started = api.post("/api/eval/conversations", json=START).json()
    url = f"/api/eval/conversations/{started['conversation_id']}/messages"
    api.post(url, json={"text": "who are you people"})
    data = api.get("/api/v1/worker", headers={"X-Ops-Token": "desk"}).json()
    assert {"ingestion", "jobs", "overdue_queues", "model"} <= set(data)
    assert data["redis"]["configured"] is False
    (gemini,) = data["providers"]
    assert (gemini["name"], gemini["recent_calls"], gemini["recent_ok"]) == ("gemini", 1, 0)
    assert gemini["models"][0]["state"] == "paused"
    assert gemini["models"][0]["reason"] == "HTTP_429"


# -- two TMS addresses ---------------------------------------------------------------------


@pytest.fixture
def sandboxes(api, monkeypatch):
    """Two addresses. Each one works, refuses the key, does not know the parcel or is down."""
    state = {"": "refuses", "https://second": "works"}

    def answer(how):
        def handle(request):
            if how == "down":
                raise httpx.ConnectError("down", request=request)
            code = {"refuses": 401, "unknown": 404}[how]
            return httpx.Response(code, json={"error": {"code": how, "message": how}})

        return httpx.MockTransport(handle)

    async def no_sleep(_: float) -> None:
        return None

    def client(key, base_url=""):
        if state[base_url] == "works":
            return api.fake.client()
        config = TmsClientConfig("https://t", key, max_requests_per_minute=10_000)
        return TmsClient(config, transport=answer(state[base_url]), sleep=no_sleep)

    monkeypatch.setattr(evaluation, "client_for_key", client)
    monkeypatch.setenv("TMS_EVAL_EXTRA_URL", "https://second")
    get_settings.cache_clear()
    return state


@pytest.mark.parametrize("other", ["refuses", "down"])
@pytest.mark.parametrize("working", ["", "https://second"])
def test_a_key_of_either_address_works_for_the_whole_chat(api, sandboxes, working, other) -> None:
    sandboxes.update({"": other, "https://second": other, working: "works"})
    started = api.post("/api/eval/conversations", json=START)
    assert started.status_code == 200
    assert set(started.json()) == {"conversation_id", "messages"}
    url = f"/api/eval/conversations/{started.json()['conversation_id']}/messages"
    api.post(url, json={"text": "I never ordered this. Cancel it."})
    api.post(url, json={"text": "yes"})
    assert api.fake.events("DLVT000000") == ["RTO_CONFIRMED"]


@pytest.mark.parametrize(
    ("first", "second", "status"),
    [
        ("refuses", "refuses", 401),
        ("refuses", "down", 503),
        ("down", "refuses", 503),
        ("down", "down", 503),
        ("unknown", "refuses", 404),
        ("refuses", "unknown", 404),
    ],
)
def test_the_error_says_what_is_really_wrong(api, sandboxes, first, second, status) -> None:
    sandboxes.update({"": first, "https://second": second})
    assert api.post("/api/eval/conversations", json=START).status_code == status


def test_without_a_second_address_only_the_usual_one_is_asked(api, sandboxes, monkeypatch) -> None:
    monkeypatch.setenv("TMS_EVAL_EXTRA_URL", "")
    get_settings.cache_clear()
    assert api.post("/api/eval/conversations", json=START).status_code == 401
