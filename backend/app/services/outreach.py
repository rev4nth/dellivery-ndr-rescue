"""First contact, the single reminder, and the hand-off to operations."""

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.conversation.state import State
from app.core.clock import aware, utcnow
from app.core.config import get_settings
from app.models import BackgroundJob, Conversation, Customer, NdrCase, Shipment
from app.models.base import new_uuid
from app.repositories.jobs import JobRepository
from app.rules.brand import DEFAULT_RULES
from app.services import voice
from app.services.brands import all_rules
from app.services.conversations import (
    add_event,
    first_name,
    open_conversation,
    send_reminder,
    stopped_phones,
)
from app.workers.jobs import JobType

WAITING = {State.AWAITING_CUSTOMER, State.COLLECTING_DETAILS, State.AWAITING_CONFIRMATION}


def _finish(jobs: list[BackgroundJob]) -> None:
    for job in jobs:
        job.status, job.locked_at, job.last_error = "done", None, None


def _add_job(session: Session, kind: str, conversation_id: str, run_after: datetime) -> None:
    # A new conversation cannot have this job yet, so skip the lookup that enqueue() does.
    session.add(
        BackgroundJob(
            id=new_uuid(),
            job_type=kind,
            payload={"conversation_id": conversation_id},
            run_after=run_after,
            dedupe_key=f"{kind}:{conversation_id}",
        )
    )


def run_outreach_batch(session: Session, limit: int = 100) -> int:
    """Send first messages. Job state and messages commit together, so none is sent twice."""
    jobs = JobRepository(session).claim(JobType.OUTREACH, utcnow(), limit)
    if not jobs:
        return 0
    case_ids = [job.payload["case_id"] for job in jobs]
    rows = session.execute(
        select(NdrCase, Shipment, Customer)
        .join(Shipment, NdrCase.shipment_id == Shipment.id)
        .join(Customer, Shipment.customer_id == Customer.id)
        .where(NdrCase.id.in_(case_ids), NdrCase.status == "outreach_queued")
    ).all()
    talking = set(
        session.scalars(
            select(Conversation.case_id).where(
                Conversation.case_id.in_(case_ids), Conversation.is_current
            )
        )
    )
    due = utcnow() + timedelta(minutes=get_settings().reminder_after_minutes)
    brands = all_rules(session)
    stopped = stopped_phones(session, [customer.phone_e164 for _, _, customer in rows])
    sent = 0
    for case, shipment, customer in rows:
        if case.id in talking:
            continue
        if shipment.opted_out or customer.phone_e164 in stopped:
            case.status = case.resolution = "opted_out"
            add_event(session, case.id, "outreach_skipped", {"reason": "opted_out"})
            continue
        conversation, _ = open_conversation(
            session, case, shipment, customer, brands.get(shipment.brand, DEFAULT_RULES)
        )
        _add_job(session, JobType.REMINDER, conversation.id, due)
        sent += 1
    _finish(jobs)
    return sent


def _waiting_conversations(session: Session, jobs: list[BackgroundJob]) -> dict[str, tuple]:
    ids = [job.payload["conversation_id"] for job in jobs]
    rows = session.execute(
        select(Conversation, NdrCase, Shipment, Customer)
        .join(NdrCase, Conversation.case_id == NdrCase.id)
        .join(Shipment, NdrCase.shipment_id == Shipment.id)
        .join(Customer, Shipment.customer_id == Customer.id)
        .where(Conversation.id.in_(ids))
        .with_for_update(of=Conversation)
    ).all()
    return {row[0].id: tuple(row) for row in rows}


def _phones(rows: dict[str, tuple]) -> list[str]:
    return [customer.phone_e164 for _, _, _, customer in rows.values()]


def _still_silent(conversation: Conversation, shipment: Shipment) -> bool:
    return (
        conversation.is_current
        and not conversation.human_takeover
        and not shipment.opted_out
        and conversation.state in WAITING
    )


def _postpone(job: BackgroundJob, conversation: Conversation, wait: timedelta) -> bool:
    """The customer wrote recently: count the silence from the last message instead."""
    due = aware(conversation.last_message_at) + wait
    if due <= utcnow():
        return False
    job.status, job.run_after, job.locked_at = "pending", due, None
    return True


def run_reminder_batch(session: Session, limit: int = 100) -> int:
    settings = get_settings()
    jobs = JobRepository(session).claim(JobType.REMINDER, utcnow(), limit)
    rows = _waiting_conversations(session, jobs) if jobs else {}
    wait = timedelta(minutes=settings.reminder_after_minutes)
    brands = all_rules(session) if jobs else {}
    stopped = stopped_phones(session, _phones(rows)) if jobs else set()
    sent = 0
    for job in jobs:
        if job.payload["conversation_id"] not in rows:
            _finish([job])  # the conversation is gone; nothing to remind
            continue
        conversation, _, shipment, customer = rows[job.payload["conversation_id"]]
        silent = _still_silent(conversation, shipment) and customer.phone_e164 not in stopped
        if silent and conversation.reminder_sent_at is None:
            if _postpone(job, conversation, wait):
                continue
            rules = brands.get(shipment.brand, DEFAULT_RULES)
            name = first_name(customer.display_name)
            send_reminder(session, conversation, name, shipment.brand, rules)
            due = utcnow() + timedelta(minutes=settings.escalate_after_minutes)
            _add_job(session, JobType.ESCALATE, conversation.id, due)
            sent += 1
        _finish([job])
    return sent


def run_escalation_batch(session: Session, limit: int = 100) -> int:
    jobs = JobRepository(session).claim(JobType.ESCALATE, utcnow(), limit)
    rows = _waiting_conversations(session, jobs) if jobs else {}
    wait = timedelta(minutes=get_settings().escalate_after_minutes)
    brands = all_rules(session) if jobs else {}
    stopped = stopped_phones(session, _phones(rows)) if jobs else set()
    moved = 0
    for job in jobs:
        if job.payload["conversation_id"] not in rows:
            _finish([job])
            continue
        conversation, case, shipment, customer = rows[job.payload["conversation_id"]]
        if _still_silent(conversation, shipment):
            if _postpone(job, conversation, wait):
                continue
            called = voice.was_called(session, conversation.id)
            wants_call = brands.get(shipment.brand, DEFAULT_RULES).voice_call
            if wants_call and not called and customer.phone_e164 not in stopped:
                # Bonus step a brand can switch on: one call before the desk takes over.
                call = voice.place(session, conversation, "Agent")
                job.status, job.locked_at = "pending", None
                job.run_after = call.ring_until + timedelta(minutes=1)
                continue
            conversation.state = State.ESCALATED
            case.status, case.escalated_at = "escalated", utcnow()
            case.escalation_reason = "no_reply_after_call" if called else "no_reply_after_reminder"
            add_event(session, case.id, "escalated", {"reason": case.escalation_reason})
            moved += 1
        _finish([job])
    return moved
