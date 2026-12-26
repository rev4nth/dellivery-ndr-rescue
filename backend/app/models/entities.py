from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB as PG_JSONB
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, new_uuid

# PostgreSQL stores JSONB. The SQLite variant exists only for the offline test suite.
JSONB = PG_JSONB().with_variant(JSON(), "sqlite")


def utcnow() -> datetime:
    return datetime.now(UTC)


class Customer(TimestampMixin, Base):
    __tablename__ = "customers"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    phone_e164: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    preferred_language: Mapped[str | None] = mapped_column(String(16), nullable=True)

    shipments: Mapped[list["Shipment"]] = relationship(back_populates="customer")
    opt_outs: Mapped[list["OptOut"]] = relationship(back_populates="customer")


class Shipment(TimestampMixin, Base):
    __tablename__ = "shipments"
    __table_args__ = (
        Index("ix_shipments_brand", "brand"),
        Index("ix_shipments_pincode", "pincode"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    awb: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), nullable=False)
    brand: Mapped[str] = mapped_column(String(120), nullable=False)
    payment_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    cod_amount: Mapped[int] = mapped_column(Integer, nullable=False)
    address_line1: Mapped[str] = mapped_column(Text, nullable=False)
    landmark: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    pincode: Mapped[str] = mapped_column(String(12), nullable=False)
    tms_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    opted_out: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    items: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    next_attempt: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    payment_link: Mapped[str | None] = mapped_column(Text, nullable=True)

    customer: Mapped[Customer] = relationship(back_populates="shipments")
    cases: Mapped[list["NdrCase"]] = relationship(back_populates="shipment")
    opt_outs: Mapped[list["OptOut"]] = relationship(back_populates="shipment")


class NdrCase(TimestampMixin, Base):
    __tablename__ = "ndr_cases"
    __table_args__ = (
        Index("ix_ndr_cases_status_attempted_at", "status", "attempted_at"),
        Index("ix_ndr_cases_reason_code", "reason_code"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    ndr_id: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    shipment_id: Mapped[str] = mapped_column(ForeignKey("shipments.id"), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(40), nullable=False)
    courier_remark: Mapped[str] = mapped_column(Text, nullable=False)
    attempt_no: Mapped[int] = mapped_column(Integer, nullable=False)
    attempted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="ingested")
    resolution: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # "pilot" for the desk's own TMS key, "eval" for cases started through the evaluation hooks.
    # "archive" for pilot cases of a TMS address that no longer exists; the console hides them.
    source: Mapped[str] = mapped_column(
        String(16), nullable=False, default="pilot", server_default="pilot"
    )
    first_contacted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    escalated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    escalation_reason: Mapped[str | None] = mapped_column(String(80))

    shipment: Mapped[Shipment] = relationship(back_populates="cases")
    conversations: Mapped[list["Conversation"]] = relationship(back_populates="case")
    actions: Mapped[list["Action"]] = relationship(back_populates="case")
    timeline_events: Mapped[list["TimelineEvent"]] = relationship(back_populates="case")


class Conversation(TimestampMixin, Base):
    __tablename__ = "conversations"
    __table_args__ = (
        # One live conversation per case. A restarted evaluation run retires the previous one.
        Index(
            "uq_conversations_current_case",
            "case_id",
            unique=True,
            postgresql_where=text("is_current"),
            sqlite_where=text("is_current"),
        ),
        Index("ix_conversations_state_last", "state", "last_message_at"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    case_id: Mapped[str] = mapped_column(ForeignKey("ndr_cases.id"), nullable=False)
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="en")
    state: Mapped[str] = mapped_column(String(40), nullable=False, default="outreach_pending")
    human_takeover: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reminder_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    is_current: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    # Collected slots, pending actions and counters. Holds customer PII; never sent to the LLM.
    context: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'")
    )
    last_intent: Mapped[str | None] = mapped_column(String(40))
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_customer_message_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Cross-process turn lease so two messages never run the same conversation at once.
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    case: Mapped[NdrCase] = relationship(back_populates="conversations")
    messages: Mapped[list["Message"]] = relationship(back_populates="conversation")
    takeovers: Mapped[list["Takeover"]] = relationship(back_populates="conversation")


class VoiceCall(TimestampMixin, Base):
    """A call that rings in the customer's web chat. No phone number is dialled."""

    __tablename__ = "voice_calls"
    __table_args__ = (Index("ix_voice_calls_conversation_id", "conversation_id"),)

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), nullable=False)
    # ringing, answered, completed, missed, declined
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ringing")
    requested_by: Mapped[str] = mapped_column(String(120), nullable=False)
    ring_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class BrandSettings(TimestampMixin, Base):
    """What a brand changed from the defaults. A brand without a row uses the defaults."""

    __tablename__ = "brand_settings"

    brand: Mapped[str] = mapped_column(String(120), primary_key=True)
    tone: Mapped[str] = mapped_column(String(20), nullable=False)
    actions: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    languages: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    voice_call: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_by: Mapped[str] = mapped_column(String(120), nullable=False)


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (Index("ix_messages_conversation_created", "conversation_id", "created_at"),)

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), nullable=False)
    direction: Mapped[str] = mapped_column(String(16), nullable=False)
    sender: Mapped[str] = mapped_column(String(16), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    meta: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )

    conversation: Mapped[Conversation] = relationship(back_populates="messages")


class Action(TimestampMixin, Base):
    __tablename__ = "actions"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    case_id: Mapped[str] = mapped_column(ForeignKey("ndr_cases.id"), nullable=False, index=True)
    action_type: Mapped[str] = mapped_column(String(32), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    request_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    tms_response: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    case: Mapped[NdrCase] = relationship(back_populates="actions")


class TimelineEvent(Base):
    __tablename__ = "timeline_events"
    __table_args__ = (Index("ix_timeline_case_created", "case_id", "created_at"),)

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    case_id: Mapped[str] = mapped_column(ForeignKey("ndr_cases.id"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    detail: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )

    case: Mapped[NdrCase] = relationship(back_populates="timeline_events")


class BackgroundJob(TimestampMixin, Base):
    __tablename__ = "background_jobs"
    __table_args__ = (Index("ix_background_jobs_status_run_after", "status", "run_after"),)

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    job_type: Mapped[str] = mapped_column(String(40), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    run_after: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Unique while set: a second enqueue of the same logical job is a no-op.
    dedupe_key: Mapped[str | None] = mapped_column(String(120), unique=True)


class SyncCheckpoint(TimestampMixin, Base):
    __tablename__ = "sync_checkpoints"

    name: Mapped[str] = mapped_column(String(40), primary_key=True)
    next_page: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="idle")
    detail: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    last_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LlmCall(Base):
    """Usage ledger for cost per rescue. Stores no prompt or reply text."""

    __tablename__ = "llm_calls"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    conversation_id: Mapped[str | None] = mapped_column(ForeignKey("conversations.id"), index=True)
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    model: Mapped[str] = mapped_column(String(60), nullable=False)
    ok: Mapped[bool] = mapped_column(Boolean, nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cost_inr: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    error: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )


class OptOut(Base):
    __tablename__ = "opt_outs"
    __table_args__ = (UniqueConstraint("shipment_id", name="uq_opt_outs_shipment_id"),)

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), nullable=False)
    shipment_id: Mapped[str] = mapped_column(ForeignKey("shipments.id"), nullable=False)
    source: Mapped[str] = mapped_column(String(40), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    customer: Mapped[Customer] = relationship(back_populates="opt_outs")
    shipment: Mapped[Shipment] = relationship(back_populates="opt_outs")


class Takeover(Base):
    __tablename__ = "takeovers"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("conversations.id"), nullable=False, index=True
    )
    actor: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    conversation: Mapped[Conversation] = relationship(back_populates="takeovers")
