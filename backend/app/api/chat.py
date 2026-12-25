"""Customer web chat. The random conversation id in the link is the only credential."""

from typing import Any
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import run_db
from app.core.errors import AppError
from app.integrations.tms.registry import client_for_key
from app.models import Conversation, NdrCase, Shipment
from app.services import desk
from app.services.conversations import handle_customer_message

router = APIRouter(prefix="/api/chat", tags=["chat"])


class CustomerText(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


def _view(session, conversation_id: str) -> dict[str, Any]:
    row = session.execute(
        select(Conversation, Shipment.brand, NdrCase.source)
        .join(NdrCase, Conversation.case_id == NdrCase.id)
        .join(Shipment, NdrCase.shipment_id == Shipment.id)
        .where(Conversation.id == conversation_id)
    ).one_or_none()
    if row is None:
        raise AppError("NOT_FOUND", "This chat link is not valid", 404)
    conversation, brand, source = row
    return {
        "brand": brand,
        "language": conversation.language,
        "closed": conversation.state == "opted_out",
        "with_person": conversation.human_takeover,
        "read_only": source != "pilot",
        "messages": desk.messages(session, conversation_id),
    }


@router.get("/{conversation_id}")
async def view(conversation_id: UUID) -> dict[str, Any]:
    return await run_db(lambda s: _view(s, str(conversation_id)))


@router.post("/{conversation_id}/messages")
async def send(conversation_id: UUID, body: CustomerText) -> dict[str, Any]:
    chat = await run_db(lambda s: _view(s, str(conversation_id)))
    if chat["read_only"]:
        raise AppError("READ_ONLY", "Evaluation conversations use the evaluation hooks", 409)
    settings = get_settings()
    if not settings.tms_configured:
        raise AppError("TMS_NOT_CONFIGURED", "The TMS is not configured", 503)
    client = client_for_key(settings.tms_api_key, settings.tms_api_rpm)
    await handle_customer_message(str(conversation_id), body.text, client)
    return await run_db(lambda s: _view(s, str(conversation_id)))
