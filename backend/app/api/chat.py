"""Customer web chat. The random conversation id in the link is the only credential."""

from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.agent.conversation.state import State
from app.core.config import get_settings
from app.core.database import read_db, run_db
from app.core.errors import AppError
from app.integrations.tms import TmsClient
from app.integrations.tms.registry import client_for_key
from app.models import Conversation, NdrCase, Shipment
from app.services import desk, voice
from app.services.conversations import handle_customer_message

router = APIRouter(prefix="/api/chat", tags=["chat"])


class CustomerText(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    voice: bool = False


class CallAnswer(BaseModel):
    language: Literal["en", "hi", "ta"] | None = None


def _view(session, conversation_id: str) -> dict[str, Any]:
    row = session.execute(
        select(Conversation, Shipment, NdrCase.source)
        .join(NdrCase, Conversation.case_id == NdrCase.id)
        .join(Shipment, NdrCase.shipment_id == Shipment.id)
        .where(Conversation.id == conversation_id)
    ).one_or_none()
    if row is None:
        raise AppError("NOT_FOUND", "This chat link is not valid", 404)
    conversation, shipment, source = row
    # No address or phone number: whoever holds the link sees this.
    return {
        "brand": shipment.brand,
        "item": ", ".join(filter(None, (i.get("name") for i in shipment.items or []))),
        "amount": shipment.cod_amount,
        "payment_mode": shipment.payment_mode,
        "next_attempt": shipment.next_attempt,
        "returning": shipment.tms_status == "RTO_CONFIRMED",
        "awaiting_yes": conversation.state == State.AWAITING_CONFIRMATION
        and not conversation.human_takeover,
        "language": conversation.language,
        "closed": conversation.state == State.OPTED_OUT,
        "with_person": conversation.human_takeover,
        "read_only": source != "pilot",
        "messages": desk.messages(session, conversation_id),
        "call": voice.view(session, conversation),
        "must_type": voice.must_type(session, conversation_id),
    }


def _source(session, conversation_id: str) -> str:
    source = session.scalar(
        select(NdrCase.source)
        .join(Conversation, Conversation.case_id == NdrCase.id)
        .where(Conversation.id == conversation_id)
    )
    if source is None:
        raise AppError("NOT_FOUND", "This chat link is not valid", 404)
    return source


@router.get("/{conversation_id}")
async def view(conversation_id: UUID) -> dict[str, Any]:
    return await read_db(lambda s: _view(s, str(conversation_id)))


@router.post("/{conversation_id}/messages")
async def send(conversation_id: UUID, body: CustomerText) -> dict[str, Any]:
    if await read_db(lambda s: _source(s, str(conversation_id))) != "pilot":
        raise AppError("READ_ONLY", "Evaluation conversations use the evaluation hooks", 409)
    settings = get_settings()
    if not settings.tms_configured:
        raise AppError("TMS_NOT_CONFIGURED", "The TMS is not configured", 503)
    client = client_for_key(settings.tms_api_key, settings.tms_api_rpm)
    cid = str(conversation_id)
    if body.voice:
        return await _voice_turn(cid, body.text, client)
    await handle_customer_message(cid, body.text, client)
    return await read_db(lambda s: _view(s, cid))


async def _voice_turn(cid: str, text: str, client: TmsClient) -> dict[str, Any]:
    def wrap_up(session) -> dict[str, Any] | None:
        said = voice.wrap_up(session, cid, text)
        return said and {**_view(session, cid), **said}

    if ended := await run_db(wrap_up):
        return ended
    replies = await handle_customer_message(cid, text, client, channel="voice")

    def after(session) -> dict[str, Any]:
        said = voice.after_turn(session, cid, replies, text)
        return {**_view(session, cid), **said}

    return await run_db(after)


@router.post("/{conversation_id}/call/answer")
async def answer_call(conversation_id: UUID, body: CallAnswer) -> dict[str, Any]:
    def answer(session) -> dict[str, Any]:
        speak = voice.answer(session, str(conversation_id), body.language)
        session.flush()
        return {**_view(session, str(conversation_id)), "speak": speak}

    return await run_db(answer)


@router.post("/{conversation_id}/call/end", status_code=204)
async def end_call(conversation_id: UUID) -> None:
    """Decline a ringing call or hang up an answered one."""
    await run_db(lambda s: voice.hang_up(s, str(conversation_id)))
