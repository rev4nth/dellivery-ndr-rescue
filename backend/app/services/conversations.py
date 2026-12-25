"""Runs one conversation turn: load, understand, decide, act, persist."""

import asyncio
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import timedelta
from itertools import takewhile
from typing import Any

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.agent.conversation.agent import Agent
from app.agent.conversation.state import Memory, Outcome, ShipmentFacts, State
from app.agent.conversation.texts import greet, opener, say
from app.agent.intent import CustomerIntent, IntentName, rules
from app.agent.intent.reader import ReadContext, read_message
from app.agent.llm import LlmRouter, LLMUsage, get_llm
from app.agent.llm.router import cost_inr
from app.agent.nlu.redact import redact
from app.core.clock import now_ist, utcnow
from app.core.config import get_settings
from app.core.database import read_db, run_db
from app.core.errors import AppError
from app.core.logging import get_logger
from app.integrations.tms import TmsClient
from app.models import (
    BrandSettings,
    Conversation,
    Customer,
    LlmCall,
    Message,
    NdrCase,
    OptOut,
    Shipment,
    TimelineEvent,
)
from app.models.base import new_uuid
from app.repositories.jobs import JobRepository
from app.rules.brand import DEFAULT_RULES, BrandRules
from app.services.brands import rules_from
from app.services.writeback import WriteResult, execute_write
from app.workers.jobs import JobType

logger = get_logger(__name__)

LEASE = timedelta(seconds=120)
LEASE_WAIT_SECONDS = 60.0
HISTORY = 6
SILENT_STATES = {State.OPTED_OUT}
# After a hand-back a "thanks" or "ok" was meant for the operator, so the agent leaves it alone.
WORTH_ANSWERING = {
    IntentName.RESCHEDULE,
    IntentName.ADDRESS_UPDATE,
    IntentName.PREPAID,
    IntentName.PAYMENT_QUESTION,
    IntentName.REFUSAL,
    IntentName.QUESTION,
    IntentName.DISCOUNT_OR_REFUND,
    IntentName.HUMAN,
    IntentName.OPT_OUT,
}


@dataclass
class Snapshot:
    conversation_id: str
    state: str
    language: str
    human_takeover: bool
    memory: Memory
    facts: ShipmentFacts
    history: list[str]
    private: list[str]
    source: str


def first_name(display_name: str) -> str:
    return next(iter(display_name.split()), "")


def facts_for(
    case: NdrCase, shipment: Shipment, customer: Customer, rules: BrandRules = DEFAULT_RULES
) -> ShipmentFacts:
    items = [item.get("name", "") for item in shipment.items or []]
    return ShipmentFacts(
        case_id=case.id,
        awb=shipment.awb,
        brand=shipment.brand,
        item=", ".join(filter(None, items)) or "parcel",
        amount=shipment.cod_amount,
        city=shipment.city,
        reason=case.reason_code,
        first_name=first_name(customer.display_name),
        tms_status=shipment.tms_status or "NDR",
        payment_link=shipment.payment_link or "",
        rules=rules,
    )


# -- starting a conversation ---------------------------------------------------------------


def open_conversation(
    session: Session,
    case: NdrCase,
    shipment: Shipment,
    customer: Customer,
    rules: BrandRules = DEFAULT_RULES,
) -> tuple[Conversation, str]:
    """Create the conversation and its first message. The caller checked eligibility."""
    facts = facts_for(case, shipment, customer)
    language = customer.preferred_language
    text = opener(
        case.reason_code,
        language,
        rules,
        name=facts.first_name,
        brand=facts.brand,
        item=facts.item,
        amount=facts.amount,
    )
    now = utcnow()
    # The id is set here, not by a flush, so a batch of openers becomes a few bulk statements.
    conversation = Conversation(
        id=new_uuid(),
        case_id=case.id,
        language=rules.reply_language(language or "en"),
        state=State.AWAITING_CUSTOMER,
        context=Memory().dump(),
        last_message_at=now,
    )
    session.add(conversation)
    add_message(session, conversation, "agent", text)
    case.status = "contacted"
    case.first_contacted_at = case.first_contacted_at or now
    add_event(session, case.id, "outreach_sent", {"language": language or "unknown"})
    return conversation, text


def add_message(
    session: Session, conversation: Conversation, sender: str, body: str, meta: dict | None = None
) -> None:
    now = utcnow()
    direction = "inbound" if sender == "customer" else "outbound"
    session.add(
        Message(
            conversation_id=conversation.id,
            direction=direction,
            sender=sender,
            body=body,
            meta=meta,
            created_at=now,
        )
    )
    conversation.last_message_at = now
    if sender == "customer":
        conversation.last_customer_message_at = now


def add_event(session: Session, case_id: str, event_type: str, detail: dict | None = None) -> None:
    session.add(TimelineEvent(case_id=case_id, event_type=event_type, detail=detail or {}))


# -- one customer turn ---------------------------------------------------------------------


async def handle_customer_message(
    conversation_id: str,
    text: str,
    client: TmsClient,
    llm: LlmRouter | None = None,
    channel: str = "chat",
) -> list[str]:
    """Return the replies after every action, including TMS write-back, has finished."""
    snapshot = await _with_lease(
        conversation_id, lambda s: _receive(s, conversation_id, text, channel)
    )
    silent = snapshot.state in SILENT_STATES
    if silent or (snapshot.human_takeover and not says_stop(text)):
        await _release(conversation_id)
        return []
    return await _take_turn(snapshot, text, client, llm, channel)


def says_stop(text: str) -> bool:
    """STOP works at once, also while a person has the conversation."""
    return rules.read(text, now_ist().date())[0].name is IntentName.OPT_OUT


async def answer_waiting(
    conversation_id: str, client: TmsClient, llm: LlmRouter | None = None
) -> list[str]:
    """After a hand-back: answer what the customer asked while a person had the conversation."""
    snapshot, text = await _with_lease(conversation_id, lambda s: _unanswered(s, conversation_id))
    if not text or snapshot.human_takeover or snapshot.state in SILENT_STATES:
        await _release(conversation_id)
        return []
    return await _take_turn(snapshot, text, client, llm, "chat", only=WORTH_ANSWERING)


def _unanswered(session: Session, conversation_id: str) -> tuple[Snapshot, str]:
    """Customer messages after the last reply. Evaluation chats are answered by their caller."""
    snapshot = _load(session, conversation_id)[2]
    recent = session.execute(
        select(Message.sender, Message.body)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc())
        .limit(10)
    ).all()
    waiting = [body for _, body in takewhile(lambda row: row.sender == "customer", recent)]
    return snapshot, ". ".join(reversed(waiting)) if snapshot.source == "pilot" else ""


async def _take_turn(
    snapshot: Snapshot,
    text: str,
    client: TmsClient,
    llm: LlmRouter | None,
    channel: str,
    only: set[IntentName] | None = None,
) -> list[str]:
    """Understand, decide, act and persist. The caller holds the lease; this gives it back."""
    finished = False
    try:
        context = ReadContext(
            awaiting=_asked_for(snapshot),
            language=snapshot.language,
            facts=_public_facts(snapshot),
            history=snapshot.history,
            private=snapshot.private,
        )
        intent, usage = await read_message(llm or get_llm(), text, context)
        if only is not None and intent.name not in only:
            return []
        wanted = intent.language or snapshot.language
        language = snapshot.facts.rules.reply_language(wanted)
        if language != wanted:
            intent.reply = ""  # the model answered in a language this brand does not use
        if snapshot.state == State.CLOSED and intent.name is IntentName.ABUSE:
            outcome = Outcome([], State.CLOSED)
        else:
            agent = _agent(snapshot, language, client)
            outcome = await agent.respond(intent)
        replies = await run_db(
            lambda s: _finish(s, snapshot, language, outcome, intent, usage, channel)
        )
        finished = True  # the same transaction released the lease
        return replies
    finally:
        if not finished:
            await _release(snapshot.conversation_id)


def _asked_for(snapshot: Snapshot) -> str | None:
    """What the last question was about. The opener of an address case asks for the address."""
    memory = snapshot.memory
    fresh = not (memory.awaiting or memory.topic or memory.pending or memory.done)
    if fresh and snapshot.facts.reason == "ADDRESS_ISSUE":
        return "address"
    return memory.awaiting or None


def _public_facts(snapshot: Snapshot) -> dict[str, str]:
    facts = snapshot.facts
    return {
        "brand": facts.brand,
        "item": facts.item,
        "amount due": f"{facts.amount} rupees, cash on delivery",
        "failure reason": facts.reason,
        "agent is waiting for": snapshot.memory.awaiting
        or (f"yes/no on {snapshot.memory.pending[0]['type']}" if snapshot.memory.pending else "-"),
        "already done": ", ".join(snapshot.memory.done) or "nothing",
        "conversation language": snapshot.language,
    }


def _agent(snapshot: Snapshot, language: str, client: TmsClient) -> Agent:
    facts = snapshot.facts

    async def execute(kind: str, payload: dict[str, Any]) -> WriteResult:
        return await execute_write(client, facts.case_id, facts.awb, kind, payload)

    return Agent(facts, snapshot.memory, language, execute, client.check_pincode)


async def _with_lease[T](conversation_id: str, work: Callable[[Session], T]) -> T:
    """Take the lease and run `work` in one transaction.

    The lease allows one turn at a time per conversation, across the API and worker processes.
    """

    def attempt(session: Session) -> tuple[bool | None, T | None]:
        now = utcnow()
        taken = session.execute(
            update(Conversation)
            .where(
                Conversation.id == conversation_id,
                or_(Conversation.locked_until.is_(None), Conversation.locked_until < now),
            )
            .values(locked_until=now + LEASE)
            .execution_options(synchronize_session=False)
        ).rowcount
        if taken:
            return True, work(session)
        exists = session.scalar(select(Conversation.id).where(Conversation.id == conversation_id))
        return (False if exists else None), None

    waited = 0.0
    while True:
        got, result = await run_db(attempt)
        if got:
            return result
        if got is None:
            raise AppError("NOT_FOUND", "No such conversation", 404)
        if waited >= LEASE_WAIT_SECONDS:
            raise AppError("BUSY", "The previous message is still being processed", 409)
        await asyncio.sleep(0.4)
        waited += 0.4


async def _release(conversation_id: str) -> None:
    await read_db(  # one statement
        lambda s: s.execute(
            update(Conversation)
            .where(Conversation.id == conversation_id)
            .values(locked_until=None)
            .execution_options(synchronize_session=False)
        )
    )


def _load(session: Session, conversation_id: str) -> tuple[Conversation, NdrCase, Snapshot]:
    row = session.execute(
        select(Conversation, NdrCase, Shipment, Customer, BrandSettings)
        .join(NdrCase, Conversation.case_id == NdrCase.id)
        .join(Shipment, NdrCase.shipment_id == Shipment.id)
        .join(Customer, Shipment.customer_id == Customer.id)
        .outerjoin(BrandSettings, BrandSettings.brand == Shipment.brand)
        .where(Conversation.id == conversation_id)
    ).one()
    conversation, case, shipment, customer, brand = row
    recent = session.execute(
        select(Message.sender, Message.body)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc())
        .limit(HISTORY)
    ).all()
    memory = Memory.load(conversation.context)
    private = _private_values(customer, shipment, memory)
    history = [f"{sender}: {redact(body, private)}" for sender, body in reversed(recent)]
    snapshot = Snapshot(
        conversation_id=conversation.id,
        state=conversation.state,
        language=conversation.language,
        human_takeover=conversation.human_takeover,
        memory=memory,
        facts=facts_for(case, shipment, customer, rules_from(brand)),
        history=history,
        private=private,
        source=case.source,
    )
    return conversation, case, snapshot


def _private_values(customer: Customer, shipment: Shipment, memory: Memory) -> list[str]:
    values: Iterable[str | None] = (
        customer.display_name,
        *customer.display_name.split(),
        customer.phone_e164,
        shipment.address_line1,
        shipment.landmark,
        shipment.pincode,
        memory.address.get("line1"),
        memory.address.get("landmark"),
        memory.address.get("pincode"),
    )
    return [value for value in values if value]


def _receive(session: Session, conversation_id: str, text: str, channel: str) -> Snapshot:
    conversation, case, snapshot = _load(session, conversation_id)
    add_message(session, conversation, "customer", text, _channel_meta(channel))
    add_event(session, case.id, "customer_replied", _channel_meta(channel))
    if case.status in {"contacted", "ingested", "outreach_queued"}:
        case.status = "in_conversation"
    return snapshot


def _channel_meta(channel: str) -> dict[str, str] | None:
    return {"channel": channel} if channel != "chat" else None


def _finish(
    session: Session,
    snapshot: Snapshot,
    language: str,
    outcome: Outcome,
    intent: CustomerIntent | None = None,
    usage: list[LLMUsage] | None = None,
    channel: str = "chat",
) -> list[str]:
    conversation, case = session.execute(
        select(Conversation, NdrCase)
        .join(NdrCase, Conversation.case_id == NdrCase.id)
        .where(Conversation.id == snapshot.conversation_id)
    ).one()
    conversation.locked_until = None
    if intent is not None:
        conversation.last_intent = intent.name
        detail = {
            "intent": intent.name,
            "language": language,
            "source": intent.source,
            "fallback": intent.fallback,
            "confidence": round(intent.confidence, 2),
        }
        add_event(session, case.id, "intent_detected", detail)
    for event_type, detail in outcome.events:
        add_event(session, case.id, event_type, detail)
    record_usage(session, conversation.id, usage or [])

    conversation.language = language
    conversation.context = snapshot.memory.dump()
    conversation.state = outcome.state
    _apply_outcome(session, case, snapshot, outcome)

    if conversation.human_takeover and outcome.state is not State.OPTED_OUT:
        # A person joined while we were thinking. Keep the facts, stay silent.
        add_event(session, case.id, "ai_reply_suppressed", {"reason": "human_takeover"})
        return []
    replies = [reply for reply in outcome.replies if reply]
    for reply in replies:
        add_message(session, conversation, "agent", reply, _channel_meta(channel))
    return replies


def _apply_outcome(session: Session, case: NdrCase, snapshot: Snapshot, outcome: Outcome) -> None:
    now = utcnow()
    if outcome.escalate:
        case.status, case.escalated_at = "escalated", now
        case.escalation_reason = outcome.escalate
        add_event(session, case.id, "escalated", {"reason": outcome.escalate})
        if outcome.escalate.startswith("tms_") or outcome.state is State.OPTED_OUT:
            _queue_retry(session, snapshot)
    if outcome.state is State.OPTED_OUT:
        _record_opt_out(session, case)
    if not outcome.resolution:
        return
    case.resolution = outcome.resolution
    case.resolved_at = now
    if not outcome.escalate:
        case.escalation_reason = None
        case.status = {
            State.RTO_CONFIRMED: "rto_confirmed",
            State.OPTED_OUT: "opted_out",
            State.CLOSED: "closed",
        }.get(outcome.state, "resolved")
        add_event(session, case.id, "case_closed", {"resolution": outcome.resolution})


def _queue_retry(session: Session, snapshot: Snapshot) -> None:
    if snapshot.source != "pilot":
        return  # evaluation keys live only in the API process and are never stored
    JobRepository(session).enqueue(
        JobType.WRITE_RETRY,
        {"conversation_id": snapshot.conversation_id},
        utcnow() + timedelta(minutes=2),
        dedupe_key=f"write_retry:{snapshot.conversation_id}",
    )


def stopped_phones(session: Session, phones: Iterable[str]) -> set[str]:
    """Numbers whose owner said STOP on any shipment. They must not be contacted about another."""
    return set(
        session.scalars(
            select(Customer.phone_e164)
            .join(OptOut, OptOut.customer_id == Customer.id)
            .join(NdrCase, NdrCase.shipment_id == OptOut.shipment_id)
            .where(Customer.phone_e164.in_(set(phones)), NdrCase.source == "pilot")
        )
    )


def _record_opt_out(session: Session, case: NdrCase) -> None:
    shipment = session.get_one(Shipment, case.shipment_id)
    shipment.opted_out = True
    known = session.scalar(select(OptOut.id).where(OptOut.shipment_id == shipment.id))
    if known is None:
        session.add(
            OptOut(
                customer_id=shipment.customer_id, shipment_id=shipment.id, source="customer_message"
            )
        )


def record_usage(session: Session, conversation_id: str, usage: list[LLMUsage]) -> None:
    rate = get_settings().usd_inr
    for item in usage:
        session.add(
            LlmCall(
                conversation_id=conversation_id,
                provider=item.provider,
                model=item.model,
                ok=item.ok,
                prompt_tokens=item.prompt_tokens,
                output_tokens=item.output_tokens,
                latency_ms=item.latency_ms,
                cost_inr=cost_inr(item, rate),
                error=item.error,
            )
        )


# -- worker entry points -------------------------------------------------------------------


async def retry_pending_write(conversation_id: str, client: TmsClient) -> bool:
    """Finish a write the customer already confirmed. Returns False if it is still unsettled."""
    snapshot = await _with_lease(conversation_id, lambda s: _load(s, conversation_id)[2])
    try:
        agent = _agent(snapshot, snapshot.language, client)
        if snapshot.state == State.OPTED_OUT:
            result = await agent.execute("opt_out", {})
            outcome = Outcome([], State.OPTED_OUT, "opted_out")
            if not result.ok:
                return False
        elif snapshot.memory.pending and not snapshot.human_takeover:
            outcome = await agent._run_pending()
            if outcome.escalate:
                return False
        else:
            return True
        await run_db(lambda s: _finish(s, snapshot, snapshot.language, outcome))
        return True
    finally:
        await _release(conversation_id)


def send_reminder(
    session: Session,
    conversation: Conversation,
    name: str,
    brand: str,
    rules: BrandRules = DEFAULT_RULES,
) -> None:
    text = say("reminder", conversation.language, name=name, brand=brand)
    text = greet(text, conversation.language, rules.tone, name)
    conversation.reminder_sent_at = utcnow()
    add_message(session, conversation, "agent", text, {"kind": "reminder"})
    add_event(session, conversation.case_id, "reminder_sent")
