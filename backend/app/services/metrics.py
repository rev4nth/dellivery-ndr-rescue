"""Operational metrics computed only from recorded cases, messages, writes and model usage."""

import asyncio
from datetime import date, datetime, time, timedelta
from statistics import median
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.agent.conversation.state import State
from app.core.clock import IST, aware, utcnow
from app.core.config import get_settings
from app.core.database import read_db
from app.models import (
    Action,
    BackgroundJob,
    Conversation,
    LlmCall,
    Message,
    NdrCase,
    Shipment,
    SyncCheckpoint,
    TimelineEvent,
)

# "Rescued" means the TMS confirmed a fix. The TMS does not report the final delivery.
RESCUED = ("reattempt", "address_update", "prepaid")
WAITING = (State.AWAITING_CUSTOMER, State.COLLECTING_DETAILS, State.AWAITING_CONFIRMATION)
MIN_POINTS, MAX_POINTS = 12, 48


def _pct(part: int, whole: int) -> float | None:
    return round(100 * part / whole, 1) if whole else None


def _minutes(values: list[float]) -> float | None:
    return round(median(values), 1) if values else None


async def load(source: str, start: date | None = None, end: date | None = None) -> dict[str, Any]:
    """Two independent halves in parallel: the database is far away."""
    cases, usage = await asyncio.gather(
        read_db(lambda s: _case_rows(s, source, start, end)),
        read_db(lambda s: _usage(s, source, start, end)),
    )
    return _build(source, cases, usage)


def compute(
    session: Session, source: str = "pilot", start: date | None = None, end: date | None = None
) -> dict[str, Any]:
    rows = _case_rows(session, source, start, end)
    return _build(source, rows, _usage(session, source, start, end))


def _scope(statement: Select, source: str, start: date | None, end: date | None) -> Select:
    """Cases of one source, by the day (IST) on which we received them."""
    statement = statement.where(NdrCase.source == source)
    if start:
        statement = statement.where(NdrCase.created_at >= datetime.combine(start, time.min, IST))
    if end:
        after = datetime.combine(end + timedelta(days=1), time.min, IST)
        statement = statement.where(NdrCase.created_at < after)
    return statement


def _case_rows(session: Session, source: str, start: date | None, end: date | None) -> list:
    statement = (
        select(
            NdrCase.status,
            NdrCase.resolution,
            NdrCase.reason_code,
            NdrCase.attempted_at,
            NdrCase.created_at,
            NdrCase.first_contacted_at,
            NdrCase.resolved_at,
            NdrCase.escalated_at,
            Shipment.brand,
            Conversation.state,
            Conversation.language,
            Conversation.human_takeover,
            Conversation.last_customer_message_at,
        )
        .join(Shipment, NdrCase.shipment_id == Shipment.id)
        .outerjoin(Conversation, (Conversation.case_id == NdrCase.id) & Conversation.is_current)
    )
    return list(session.execute(_scope(statement, source, start, end)).all())


def _usage(session: Session, source: str, start: date | None, end: date | None) -> dict[str, Any]:
    def scoped(statement: Select) -> list:
        return list(session.execute(_scope(statement, source, start, end)).all())

    calls = scoped(
        select(
            LlmCall.ok,
            LlmCall.error,
            LlmCall.latency_ms,
            LlmCall.prompt_tokens,
            LlmCall.output_tokens,
            LlmCall.cost_inr,
        )
        .join(Conversation, LlmCall.conversation_id == Conversation.id)
        .join(NdrCase, Conversation.case_id == NdrCase.id)
    )
    sent = scoped(
        select(func.count(Message.id))
        .join(Conversation, Message.conversation_id == Conversation.id)
        .join(NdrCase, Conversation.case_id == NdrCase.id)
        .where(Message.direction == "outbound")
    )
    writes = scoped(
        select(Action.action_type, Action.status, func.count())
        .join(NdrCase, Action.case_id == NdrCase.id)
        .group_by(Action.action_type, Action.status)
    )
    readings = scoped(
        select(TimelineEvent.detail)
        .join(NdrCase, TimelineEvent.case_id == NdrCase.id)
        .where(TimelineEvent.event_type == "intent_detected")
    )
    return {
        "calls": calls,
        "sent": sent[0][0],
        "writes": writes,
        "readings": [detail or {} for (detail,) in readings],
    }


def _build(source: str, rows: list, usage: dict[str, Any]) -> dict[str, Any]:
    contacted = [r for r in rows if r.first_contacted_at]
    replied = [r for r in rows if r.last_customer_message_at]
    rescued = [r for r in rows if r.resolution in RESCUED]
    rto = [r for r in rows if r.resolution == "rto"]
    resolved = [r for r in rows if r.resolved_at]

    def minutes(later: str, earlier: str, among: list) -> list[float]:
        return [
            (aware(getattr(r, later)) - aware(getattr(r, earlier))).total_seconds() / 60
            for r in among
        ]

    from_attempt = minutes("first_contacted_at", "attempted_at", contacted)
    from_ingest = minutes("first_contacted_at", "created_at", contacted)
    to_resolve = minutes(
        "resolved_at", "first_contacted_at", [r for r in resolved if r in contacted]
    )

    writes: dict[str, int] = {}
    by_action: dict[str, dict[str, int]] = {}
    for action, status, count in usage["writes"]:
        writes[status] = writes.get(status, 0) + count
        by_action.setdefault(action, {})[status] = count
    settled = sum(writes.get(status, 0) for status in ("succeeded", "failed", "unknown"))

    return {
        "source": source,
        "totals": {
            "cases": len(rows),
            "contacted": len(contacted),
            "customer_replied": len(replied),
            "resolved": len(resolved),
            "rescued": len(rescued),
            "rto_confirmed": len(rto),
            "opted_out": sum(r.resolution == "opted_out" for r in rows),
            "escalated": sum(r.status == "escalated" for r in rows),
            "pending_conversations": sum(r.state in WAITING for r in rows),
            "human_takeovers": sum(bool(r.human_takeover) for r in rows),
        },
        "rates": {
            "rescued_pct_of_replied": _pct(len(rescued), len(replied)),
            "rescued_pct_of_contacted": _pct(len(rescued), len(contacted)),
            "replied_pct_of_contacted": _pct(len(replied), len(contacted)),
            "rto_pct_of_cases": _pct(len(rto), len(rows)),
            "contacted_within_30_min_of_attempt_pct": _pct(
                sum(m <= 30 for m in from_attempt), len(from_attempt)
            ),
            "contacted_within_30_min_of_ingest_pct": _pct(
                sum(m <= 30 for m in from_ingest), len(from_ingest)
            ),
            "tms_write_success_pct": _pct(writes.get("succeeded", 0), settled),
        },
        "timings_min": {
            "median_attempt_to_contact": _minutes(from_attempt),
            "median_ingest_to_contact": _minutes(from_ingest),
            "median_contact_to_resolution": _minutes(to_resolve),
        },
        "cost": _cost(usage, len(rescued)),
        "ai": _ai(usage),
        "writes": writes,
        "writes_by_action": by_action,
        "trend": _trend(rows),
        "by_reason": _breakdown(rows, "reason_code"),
        "by_brand": _breakdown(rows, "brand"),
        "by_language_performance": _breakdown([r for r in rows if r.language], "language"),
        "by_resolution": _count(rows, "resolution"),
        "by_status": _count(rows, "status"),
        "by_language": _count(rows, "language"),
        "targets": {
            "baseline_rto_pct": 31,
            "target_rto_pct": 24,
            "target_reattempt_success_pct": 70,
            "target_resolution_min": 120,
            "target_contact_min": 30,
            "cost_threshold_inr": 10,
        },
    }


def _cost(usage: dict[str, Any], rescued: int) -> dict[str, Any]:
    settings = get_settings()
    ai = sum(float(call.cost_inr) for call in usage["calls"])
    messaging = usage["sent"] * settings.message_cost_inr
    total = ai + messaging
    return {
        "ai_inr": round(ai, 4),
        "messaging_inr": round(messaging, 4),
        "total_inr": round(total, 4),
        "per_rescue_inr": round(total / rescued, 4) if rescued else None,
        # A fixed monthly bill, not spread over cases. None means nobody entered it.
        "infra_monthly_inr": settings.infra_monthly_inr or None,
        "llm_calls": len(usage["calls"]),
        "prompt_tokens": sum(call.prompt_tokens for call in usage["calls"]),
        "output_tokens": sum(call.output_tokens for call in usage["calls"]),
        "outbound_messages": usage["sent"],
        "message_cost_inr": settings.message_cost_inr,
        "estimate": True,
    }


def _ai(usage: dict[str, Any]) -> dict[str, Any]:
    """How customer messages were read. A fallback means the model was asked and did not help."""
    calls, readings = usage["calls"], usage["readings"]
    good = [call for call in calls if call.ok]
    errors: dict[str, int] = {}
    for call in calls:
        if not call.ok:
            errors[call.error or "UNKNOWN"] = errors.get(call.error or "UNKNOWN", 0) + 1
    by_model = sum(reading.get("source") == "llm" for reading in readings)
    # Readings stored before fallbacks were tracked have no flag and count as plain rules.
    fallback = sum(bool(reading.get("fallback")) for reading in readings)
    return {
        "messages_read": len(readings),
        "read_by_model": by_model,
        "read_by_rules": len(readings) - by_model - fallback,
        "fallback_to_rules": fallback,
        "fallback_pct": _pct(fallback, by_model + fallback),
        "calls_ok": len(good),
        "calls_failed": len(calls) - len(good),
        "median_latency_ms": round(median(call.latency_ms for call in good)) if good else None,
        "errors": errors,
    }


def _trend(rows: list) -> dict[str, Any]:
    """Counts per hour, or per day once the span is longer than two days (IST)."""
    marks = {
        "contacted": [r.first_contacted_at for r in rows if r.first_contacted_at],
        "rescued": [r.resolved_at for r in rows if r.resolved_at and r.resolution in RESCUED],
        "closed": [r.resolved_at for r in rows if r.resolved_at and r.resolution not in RESCUED],
        "escalated": [r.escalated_at for r in rows if r.escalated_at],
    }
    times = [aware(at).astimezone(IST) for series in marks.values() for at in series]
    if not times:
        return {"unit": "hour", "points": []}
    daily = max(times) - min(times) > timedelta(days=2)
    step = timedelta(days=1) if daily else timedelta(hours=1)

    def bucket(at: datetime) -> datetime:
        at = aware(at).astimezone(IST).replace(minute=0, second=0, microsecond=0)
        return at.replace(hour=0) if daily else at

    last = bucket(max(times))
    # At least twelve steps, so a single busy hour is seen against the quiet ones before it.
    first = min(bucket(min(times)), last - step * (MIN_POINTS - 1))
    first = max(first, last - step * (MAX_POINTS - 1))
    points = {first + step * n: dict.fromkeys(marks, 0) for n in range((last - first) // step + 1)}
    for name, series in marks.items():
        for at in series:
            if (slot := bucket(at)) in points:
                points[slot][name] += 1
    return {
        "unit": "day" if daily else "hour",
        "points": [{"at": at, **counts} for at, counts in points.items()],
    }


def _count(rows: list, field: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rows:
        if value := getattr(row, field):
            counts[value] = counts.get(value, 0) + 1
    return counts


def _breakdown(rows: list, field: str) -> list[dict[str, Any]]:
    groups: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = getattr(row, field)
        group = groups.setdefault(
            key, {"key": key, "cases": 0, "replied": 0, "rescued": 0, "rto": 0}
        )
        group["cases"] += 1
        group["replied"] += bool(row.last_customer_message_at)
        group["rescued"] += row.resolution in RESCUED
        group["rto"] += row.resolution == "rto"
    return sorted(groups.values(), key=lambda g: -g["cases"])


def worker_status(session: Session) -> dict[str, Any]:
    checkpoint = session.scalar(select(SyncCheckpoint))
    jobs: dict[str, dict[str, int]] = {}
    due = 0
    now = utcnow()
    for kind, status, count, next_run in session.execute(
        select(
            BackgroundJob.job_type,
            BackgroundJob.status,
            func.count(),
            func.min(BackgroundJob.run_after),
        ).group_by(BackgroundJob.job_type, BackgroundJob.status)
    ):
        jobs.setdefault(kind, {})[status] = count
        # Jobs wait a few seconds at most, so an old due job means the worker is not working.
        if status == "pending" and next_run and aware(next_run) < now - timedelta(minutes=5):
            due += 1
    recent = session.execute(
        select(LlmCall.ok, LlmCall.model, LlmCall.error, LlmCall.created_at)
        .order_by(LlmCall.created_at.desc())
        .limit(20)
    ).all()
    good = next((call for call in recent if call.ok), None)
    return {
        "ingestion": {
            "status": checkpoint.status if checkpoint else "never_run",
            "last_completed_at": checkpoint.last_completed_at if checkpoint else None,
            "updated_at": checkpoint.updated_at if checkpoint else None,
            "detail": checkpoint.detail if checkpoint else {},
        },
        "jobs": jobs,
        "overdue_queues": due,
        "model": {
            "configured": get_settings().llm_configured,
            "recent_calls": len(recent),
            "recent_ok": sum(call.ok for call in recent),
            "last_ok_at": good.created_at if good else None,
            "last_error": recent[0].error if recent and not recent[0].ok else None,
        },
    }
