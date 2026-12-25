"""Operational metrics computed only from recorded cases, messages, writes and model usage."""

from statistics import median
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agent.conversation.state import State
from app.core.clock import aware
from app.core.config import get_settings
from app.models import (
    Action,
    BackgroundJob,
    Conversation,
    LlmCall,
    Message,
    NdrCase,
    Shipment,
    SyncCheckpoint,
)

# "Rescued" means the TMS confirmed a fix. The TMS does not report the final delivery.
RESCUED = ("reattempt", "address_update", "prepaid")


def _pct(part: int, whole: int) -> float | None:
    return round(100 * part / whole, 1) if whole else None


def _minutes(values: list[float]) -> float | None:
    return round(median(values), 1) if values else None


def compute(session: Session, source: str = "pilot") -> dict[str, Any]:
    settings = get_settings()
    rows = session.execute(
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
        )
        .join(Shipment, NdrCase.shipment_id == Shipment.id)
        .where(NdrCase.source == source)
    ).all()
    contacted = [r for r in rows if r.first_contacted_at]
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
    to_resolve = minutes("resolved_at", "first_contacted_at", resolved)

    live = (
        select(Conversation.state, Conversation.language, Conversation.human_takeover, func.count())
        .join(NdrCase, Conversation.case_id == NdrCase.id)
        .where(NdrCase.source == source, Conversation.is_current)
        .group_by(Conversation.state, Conversation.language, Conversation.human_takeover)
    )
    states: dict[str, int] = {}
    languages: dict[str, int] = {}
    takeovers = 0
    for state, language, taken, count in session.execute(live):
        states[state] = states.get(state, 0) + count
        languages[language] = languages.get(language, 0) + count
        takeovers += count if taken else 0
    waiting = (State.AWAITING_CUSTOMER, State.COLLECTING_DETAILS, State.AWAITING_CONFIRMATION)

    replied = session.scalar(
        select(func.count(func.distinct(Conversation.case_id)))
        .join(NdrCase, Conversation.case_id == NdrCase.id)
        .where(NdrCase.source == source, Conversation.last_customer_message_at.is_not(None))
    )
    calls, tokens_in, tokens_out, llm_cost = session.execute(
        select(
            func.count(LlmCall.id),
            func.coalesce(func.sum(LlmCall.prompt_tokens), 0),
            func.coalesce(func.sum(LlmCall.output_tokens), 0),
            func.coalesce(func.sum(LlmCall.cost_inr), 0.0),
        )
        .join(Conversation, LlmCall.conversation_id == Conversation.id)
        .join(NdrCase, Conversation.case_id == NdrCase.id)
        .where(NdrCase.source == source)
    ).one()
    sent = session.scalar(
        select(func.count(Message.id))
        .join(Conversation, Message.conversation_id == Conversation.id)
        .join(NdrCase, Conversation.case_id == NdrCase.id)
        .where(NdrCase.source == source, Message.direction == "outbound")
    )
    writes = dict(
        session.execute(
            select(Action.status, func.count())
            .join(NdrCase, Action.case_id == NdrCase.id)
            .where(NdrCase.source == source)
            .group_by(Action.status)
        ).all()
    )
    cost = float(llm_cost) + sent * settings.message_cost_inr
    return {
        "source": source,
        "totals": {
            "cases": len(rows),
            "contacted": len(contacted),
            "customer_replied": replied,
            "resolved": len(resolved),
            "rescued": len(rescued),
            "rto_confirmed": len(rto),
            "opted_out": sum(r.resolution == "opted_out" for r in rows),
            "escalated": sum(r.status == "escalated" for r in rows),
            "pending_conversations": sum(states.get(state, 0) for state in waiting),
            "human_takeovers": takeovers,
        },
        "rates": {
            "rescued_pct_of_replied": _pct(len(rescued), replied),
            "rescued_pct_of_contacted": _pct(len(rescued), len(contacted)),
            "rto_pct_of_cases": _pct(len(rto), len(rows)),
            "contacted_within_30_min_of_attempt_pct": _pct(
                sum(m <= 30 for m in from_attempt), len(from_attempt)
            ),
            "contacted_within_30_min_of_ingest_pct": _pct(
                sum(m <= 30 for m in from_ingest), len(from_ingest)
            ),
        },
        "timings_min": {
            "median_attempt_to_contact": _minutes(from_attempt),
            "median_ingest_to_contact": _minutes(from_ingest),
            "median_contact_to_resolution": _minutes(to_resolve),
        },
        "cost": {
            "total_inr": round(cost, 4),
            "per_rescue_inr": round(cost / len(rescued), 4) if rescued else None,
            "llm_calls": calls,
            "prompt_tokens": int(tokens_in),
            "output_tokens": int(tokens_out),
            "outbound_messages": sent,
            "message_cost_inr": settings.message_cost_inr,
            "estimate": True,
        },
        "writes": writes,
        "by_reason": _breakdown(rows, "reason_code"),
        "by_brand": _breakdown(rows, "brand"),
        "by_resolution": _count(rows, "resolution"),
        "by_status": _count(rows, "status"),
        "by_language": languages,
        "targets": {
            "baseline_rto_pct": 31,
            "target_rto_pct": 24,
            "target_reattempt_success_pct": 70,
            "target_resolution_min": 120,
            "target_contact_min": 30,
            "cost_threshold_inr": 10,
        },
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
        group = groups.setdefault(key, {"key": key, "cases": 0, "rescued": 0, "rto": 0})
        group["cases"] += 1
        group["rescued"] += row.resolution in RESCUED
        group["rto"] += row.resolution == "rto"
    return sorted(groups.values(), key=lambda g: -g["cases"])


def worker_status(session: Session) -> dict[str, Any]:
    checkpoint = session.scalar(select(SyncCheckpoint))
    jobs: dict[str, dict[str, int]] = {}
    for kind, status, count in session.execute(
        select(BackgroundJob.job_type, BackgroundJob.status, func.count()).group_by(
            BackgroundJob.job_type, BackgroundJob.status
        )
    ):
        jobs.setdefault(kind, {})[status] = count
    return {
        "ingestion": {
            "status": checkpoint.status if checkpoint else "never_run",
            "last_completed_at": checkpoint.last_completed_at if checkpoint else None,
            "updated_at": checkpoint.updated_at if checkpoint else None,
            "detail": checkpoint.detail if checkpoint else {},
        },
        "jobs": jobs,
    }
