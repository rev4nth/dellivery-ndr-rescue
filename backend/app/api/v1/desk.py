from datetime import date
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.api.deps import refuse_demo
from app.core.config import get_settings
from app.core.database import read_db, run_db
from app.core.logging import get_logger
from app.integrations.tms.registry import client_for_key
from app.rules.brand import ACTIONS, LANGUAGES, BrandRules, in_order
from app.services import brands, desk, metrics, voice
from app.services.conversations import answer_waiting

router = APIRouter()
logger = get_logger(__name__)

Source = Annotated[str, Query(pattern="^(pilot|eval)$")]
Short = Annotated[str | None, Query(max_length=60)]


class Operator(BaseModel):
    actor: str = Field(min_length=1, max_length=120)


class TakeOver(Operator):
    reason: str | None = Field(default=None, max_length=200)


class ManualMessage(Operator):
    text: str = Field(min_length=1, max_length=2000)


class BrandChange(Operator):
    brand: str = Field(min_length=1, max_length=120)
    tone: Literal["standard", "friendly", "formal"]
    actions: list[Literal["reattempt", "address_update", "prepaid", "rto"]] = Field(min_length=1)
    languages: list[Literal["en", "hi", "hinglish", "ta"]] = Field(min_length=1)
    voice_call: bool


@router.get("/cases")
async def cases(
    source: Source = "pilot",
    status: Short = None,
    state: Short = None,
    reason: Short = None,
    language: Short = None,
    brand: Short = None,
    escalated: bool | None = None,
    replied: bool | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    q: Short = None,
    page: Annotated[int, Query(ge=1)] = 1,
    per_page: Annotated[int, Query(ge=1, le=100)] = 50,
) -> dict[str, Any]:
    filters = dict(locals())
    return await read_db(lambda s: desk.list_cases(s, **filters))


@router.get("/cases/{case_id}")
async def case(case_id: UUID) -> dict[str, Any]:
    return await read_db(lambda s: desk.case_detail(s, str(case_id)))


@router.get("/metrics")
async def get_metrics(
    source: Source = "pilot", date_from: date | None = None, date_to: date | None = None
) -> dict[str, Any]:
    return await metrics.load(source, date_from, date_to)


@router.get("/activity")
async def activity(
    limit: Annotated[int, Query(ge=1, le=50)] = 12,
) -> list[dict[str, Any]]:
    return await read_db(lambda s: desk.activity(s, limit))


@router.get("/worker")
async def worker() -> dict[str, Any]:
    return await read_db(metrics.worker_status)


@router.post("/conversations/{conversation_id}/takeover", status_code=204)
async def takeover(conversation_id: UUID, body: TakeOver) -> None:
    await run_db(lambda s: desk.take_over(s, str(conversation_id), body.actor, body.reason))


@router.post("/conversations/{conversation_id}/notes", status_code=204)
async def note(conversation_id: UUID, body: ManualMessage) -> None:
    await run_db(lambda s: desk.add_note(s, str(conversation_id), body.actor, body.text))


@router.post("/conversations/{conversation_id}/release", status_code=204)
async def release(conversation_id: UUID, body: Operator) -> None:
    await run_db(lambda s: desk.release(s, str(conversation_id), body.actor))
    settings = get_settings()
    if not settings.tms_configured:
        return
    try:
        client = client_for_key(settings.tms_api_key, settings.tms_api_rpm)
        await answer_waiting(str(conversation_id), client)
    except Exception as exc:  # noqa: BLE001 - the hand-back itself has worked
        logger.error("no answer after hand-back: %s", type(exc).__name__)


@router.post("/conversations/{conversation_id}/messages", status_code=204)
async def manual_message(conversation_id: UUID, body: ManualMessage) -> None:
    await run_db(lambda s: desk.send_manual(s, str(conversation_id), body.actor, body.text))


@router.post("/conversations/{conversation_id}/call", status_code=204)
async def call(conversation_id: UUID, body: Operator) -> None:
    await run_db(lambda s: voice.request(s, str(conversation_id), body.actor))


@router.get("/brands")
async def list_brands() -> list[dict[str, Any]]:
    return await read_db(brands.list_brands)


@router.post("/brands", status_code=204, dependencies=[Depends(refuse_demo)])
async def save_brand(body: BrandChange) -> None:
    rules = BrandRules(
        tone=body.tone,
        actions=in_order(body.actions, ACTIONS),
        languages=in_order(body.languages, LANGUAGES),
        voice_call=body.voice_call,
    )
    await run_db(lambda s: brands.save(s, body.brand, rules, body.actor))
