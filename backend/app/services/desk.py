"""Operations desk: case list, case detail and human takeover."""

from datetime import date, datetime, time
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.agent.conversation.state import State
from app.core.clock import IST, utcnow
from app.core.errors import AppError
from app.models import (
    Action,
    Conversation,
    Customer,
    Message,
    NdrCase,
    Shipment,
    Takeover,
    TimelineEvent,
)
from app.services.conversations import add_event, add_message
from app.utils.pii import mask_name, mask_phone


def list_cases(
    session: Session,
    *,
    source: str = "pilot",
    status: str | None = None,
    state: str | None = None,
    reason: str | None = None,
    language: str | None = None,
    brand: str | None = None,
    escalated: bool | None = None,
    replied: bool | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    q: str | None = None,
    page: int = 1,
    per_page: int = 50,
) -> dict[str, Any]:
    statement = (
        select(NdrCase, Shipment, Customer, Conversation, func.count().over().label("total"))
        .join(Shipment, NdrCase.shipment_id == Shipment.id)
        .join(Customer, Shipment.customer_id == Customer.id)
        .outerjoin(Conversation, (Conversation.case_id == NdrCase.id) & Conversation.is_current)
        .where(NdrCase.source == source)
    )
    filters = {
        NdrCase.status: status,
        Conversation.state: state,
        NdrCase.reason_code: reason,
        Conversation.language: language,
        Shipment.brand: brand,
    }
    for column, value in filters.items():
        if value:
            statement = statement.where(column == value)
    if escalated is not None:
        condition = NdrCase.status == "escalated"
        statement = statement.where(condition if escalated else ~condition)
    if replied:
        statement = statement.where(Conversation.last_customer_message_at.is_not(None))
    if date_from:
        statement = statement.where(
            NdrCase.attempted_at >= datetime.combine(date_from, time.min, IST)
        )
    if date_to:
        statement = statement.where(
            NdrCase.attempted_at <= datetime.combine(date_to, time.max, IST)
        )
    if q:
        needle = q.strip().upper().replace("%", "").replace("_", "")
        statement = statement.where(
            or_(Shipment.awb.like(f"%{needle}%"), NdrCase.ndr_id.like(f"%{needle}%"))
        )
    recent = func.coalesce(Conversation.last_customer_message_at, NdrCase.first_contacted_at)
    rows = session.execute(
        statement.order_by(
            Conversation.last_customer_message_at.is_(None),
            recent.desc(),
            NdrCase.attempted_at.desc(),
            NdrCase.id,
        )
        .limit(per_page)
        .offset((page - 1) * per_page)
    ).all()
    return {
        "data": [_row(*row[:4]) for row in rows],
        "page": page,
        "per_page": per_page,
        "total": rows[0].total if rows else 0,
    }


def _row(
    case: NdrCase, shipment: Shipment, customer: Customer, conversation: Conversation | None
) -> dict[str, Any]:
    return {
        "id": case.id,
        "ndr_id": case.ndr_id,
        "awb": shipment.awb,
        "brand": shipment.brand,
        "customer": mask_name(customer.display_name),
        "phone": mask_phone(customer.phone_e164),
        "city": shipment.city,
        "reason": case.reason_code,
        "courier_remark": case.courier_remark,
        "attempt_no": case.attempt_no,
        "status": case.status,
        "resolution": case.resolution,
        "escalation_reason": case.escalation_reason,
        "tms_status": shipment.tms_status,
        "payment_mode": shipment.payment_mode,
        "cod_amount": shipment.cod_amount,
        "opted_out": shipment.opted_out,
        "attempted_at": case.attempted_at,
        "created_at": case.created_at,
        "resolved_at": case.resolved_at,
        "conversation": conversation
        and {
            "id": conversation.id,
            "state": conversation.state,
            "language": conversation.language,
            "last_intent": conversation.last_intent,
            "human_takeover": conversation.human_takeover,
            "last_message_at": conversation.last_message_at,
            "last_customer_message_at": conversation.last_customer_message_at,
        },
    }


def case_detail(session: Session, case_id: str) -> dict[str, Any]:
    row = session.execute(
        select(NdrCase, Shipment, Customer, Conversation, Takeover)
        .join(Shipment, NdrCase.shipment_id == Shipment.id)
        .join(Customer, Shipment.customer_id == Customer.id)
        .outerjoin(Conversation, (Conversation.case_id == NdrCase.id) & Conversation.is_current)
        .outerjoin(
            Takeover,
            (Takeover.conversation_id == Conversation.id) & (Takeover.status == "active"),
        )
        .where(NdrCase.id == case_id)
        .limit(1)
    ).one_or_none()
    if row is None:
        raise AppError("NOT_FOUND", "No such case", 404)
    case, shipment, customer, conversation, takeover = row
    detail = _row(case, shipment, customer, conversation)
    detail["shipment"] = {
        "items": shipment.items or [],
        "address": {
            "line1": shipment.address_line1,
            "landmark": shipment.landmark,
            "city": shipment.city,
            "pincode": shipment.pincode,
        },
        "next_attempt": shipment.next_attempt,
        "payment_link": shipment.payment_link,
    }
    memory = conversation.context if conversation else {}
    detail["collected"] = {
        "date": memory.get("date") or None,
        "slot": memory.get("slot") or None,
        "address": memory.get("address") or {},
        "awaiting": memory.get("awaiting") or None,
        "pending": [step["type"] for step in memory.get("pending") or []],
        "done": memory.get("done") or [],
    }
    detail["messages"] = messages(session, conversation.id) if conversation else []
    detail["actions"] = [
        {
            "id": a.id,
            "type": a.action_type,
            "status": a.status,
            "idempotency_key": a.idempotency_key,
            "request": a.request_payload,
            "error": a.last_error,
            "created_at": a.created_at,
            "updated_at": a.updated_at,
        }
        for a in session.scalars(
            select(Action).where(Action.case_id == case_id).order_by(Action.created_at)
        )
    ]
    detail["timeline"] = [
        {"id": e.id, "type": e.event_type, "detail": e.detail, "at": e.created_at}
        for e in session.scalars(
            select(TimelineEvent)
            .where(TimelineEvent.case_id == case_id)
            .order_by(TimelineEvent.created_at)
        )
    ]
    detail["takeover"] = takeover and {
        "actor": takeover.actor,
        "started_at": takeover.started_at,
        "reason": next(
            (
                event["detail"].get("reason")
                for event in reversed(detail["timeline"])
                if event["type"] == "takeover_started"
            ),
            None,
        ),
    }
    return detail


def messages(session: Session, conversation_id: str) -> list[dict[str, Any]]:
    return [
        {
            "id": m.id,
            "sender": m.sender,
            "text": m.body,
            "at": m.created_at,
            "voice": (m.meta or {}).get("channel") == "voice",
        }
        for m in session.scalars(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at)
        )
    ]


ROUTINE = ("ndr_received", "outreach_sent", "intent_detected", "validation")


def activity(session: Session, limit: int = 12) -> list[dict[str, Any]]:
    """The latest things that happened on pilot cases, without routine steps."""
    rows = session.execute(
        select(TimelineEvent, NdrCase.id, Shipment.awb, Shipment.brand)
        .join(NdrCase, TimelineEvent.case_id == NdrCase.id)
        .join(Shipment, NdrCase.shipment_id == Shipment.id)
        .where(NdrCase.source == "pilot", TimelineEvent.event_type.not_in(ROUTINE))
        .order_by(TimelineEvent.created_at.desc())
        .limit(limit)
    )
    return [
        {
            "id": event.id,
            "case_id": case_id,
            "awb": awb,
            "brand": brand,
            "type": event.event_type,
            "detail": {k: v for k, v in (event.detail or {}).items() if k not in ("text", "note")},
            "at": event.created_at,
        }
        for event, case_id, awb, brand in rows
    ]


def _conversation(session: Session, conversation_id: str) -> tuple[Conversation, NdrCase]:
    row = session.execute(
        select(Conversation, NdrCase)
        .join(NdrCase, Conversation.case_id == NdrCase.id)
        .where(Conversation.id == conversation_id)
        .with_for_update(of=Conversation)
    ).one_or_none()
    if row is None:
        raise AppError("NOT_FOUND", "No such conversation", 404)
    return row[0], row[1]


def _owner(session: Session, conversation_id: str) -> str | None:
    return session.scalar(
        select(Takeover.actor)
        .where(Takeover.conversation_id == conversation_id, Takeover.status == "active")
        .order_by(Takeover.started_at.desc())
        .limit(1)
    )


def take_over(
    session: Session, conversation_id: str, actor: str, reason: str | None = None
) -> None:
    conversation, case = _conversation(session, conversation_id)
    if conversation.human_takeover:
        owner = _owner(session, conversation_id)
        if owner == actor:
            return
        raise AppError("TAKEN_OVER", f"{owner} already has this conversation", 409)
    conversation.human_takeover = True
    session.add(Takeover(conversation_id=conversation.id, actor=actor))
    detail = {"actor": actor, **({"reason": reason} if reason else {})}
    add_event(session, case.id, "takeover_started", detail)


def add_note(session: Session, conversation_id: str, actor: str, text: str) -> None:
    """An internal note. The customer and the agent never see it."""
    _, case = _conversation(session, conversation_id)
    add_event(session, case.id, "operator_note", {"actor": actor, "text": text})


def release(session: Session, conversation_id: str, actor: str) -> None:
    conversation, case = _conversation(session, conversation_id)
    if not conversation.human_takeover:
        return
    conversation.human_takeover = False
    if conversation.state == State.ESCALATED:
        conversation.state = State.COLLECTING_DETAILS
    if case.status == "escalated":
        case.status, case.escalation_reason = "in_conversation", None
    for row in session.scalars(
        select(Takeover).where(
            Takeover.conversation_id == conversation.id, Takeover.status == "active"
        )
    ):
        row.status, row.ended_at = "ended", utcnow()
    add_event(session, case.id, "takeover_ended", {"actor": actor})


def send_manual(session: Session, conversation_id: str, actor: str, text: str) -> None:
    conversation, case = _conversation(session, conversation_id)
    if not conversation.human_takeover:
        raise AppError("NOT_TAKEN_OVER", "Take over the conversation first", 409)
    owner = _owner(session, conversation_id)
    if owner != actor:
        raise AppError("TAKEN_OVER", f"{owner} has this conversation", 409)
    shipment = session.get_one(Shipment, case.shipment_id)
    if shipment.opted_out or conversation.state == State.OPTED_OUT:
        raise AppError("OPTED_OUT", "This customer opted out and must not be messaged", 409)
    add_message(session, conversation, "human", text, {"actor": actor})
    add_event(session, case.id, "manual_message", {"actor": actor})
