"""rescue workflow columns, sync checkpoints and LLM usage ledger

Additive only, except that conversations.case_id uniqueness becomes a partial
unique index over the current conversation.

Revision ID: 2a7c51e0b9d4
Revises: 068612192a04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "2a7c51e0b9d4"
down_revision: str | None = "068612192a04"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TS = sa.DateTime(timezone=True)
JSONB = postgresql.JSONB(astext_type=sa.Text())


def upgrade() -> None:
    op.add_column("shipments", sa.Column("items", JSONB))
    op.add_column("shipments", sa.Column("next_attempt", JSONB))
    op.add_column("shipments", sa.Column("payment_link", sa.Text()))

    op.add_column(
        "ndr_cases", sa.Column("source", sa.String(16), nullable=False, server_default="pilot")
    )
    op.add_column("ndr_cases", sa.Column("first_contacted_at", TS))
    op.add_column("ndr_cases", sa.Column("resolved_at", TS))
    op.add_column("ndr_cases", sa.Column("escalated_at", TS))
    op.add_column("ndr_cases", sa.Column("escalation_reason", sa.String(80)))

    op.add_column(
        "conversations",
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )
    op.add_column(
        "conversations",
        sa.Column("context", JSONB, nullable=False, server_default=sa.text("'{}'")),
    )
    op.add_column("conversations", sa.Column("last_intent", sa.String(40)))
    op.add_column("conversations", sa.Column("last_message_at", TS))
    op.add_column("conversations", sa.Column("last_customer_message_at", TS))
    op.add_column("conversations", sa.Column("locked_until", TS))
    op.drop_constraint("conversations_case_id_key", "conversations", type_="unique")
    op.create_index(
        "uq_conversations_current_case",
        "conversations",
        ["case_id"],
        unique=True,
        postgresql_where=sa.text("is_current"),
    )
    op.create_index("ix_conversations_state_last", "conversations", ["state", "last_message_at"])

    op.add_column("messages", sa.Column("meta", JSONB))
    op.add_column("background_jobs", sa.Column("dedupe_key", sa.String(120)))
    op.create_unique_constraint("background_jobs_dedupe_key_key", "background_jobs", ["dedupe_key"])

    op.create_table(
        "sync_checkpoints",
        sa.Column("name", sa.String(40), primary_key=True),
        sa.Column("next_page", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("detail", JSONB, nullable=False),
        sa.Column("last_completed_at", TS),
        sa.Column("created_at", TS, nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", TS, nullable=False, server_default=sa.text("now()")),
    )
    op.create_table(
        "llm_calls",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("conversation_id", sa.UUID(as_uuid=False), sa.ForeignKey("conversations.id")),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("model", sa.String(60), nullable=False),
        sa.Column("ok", sa.Boolean(), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False),
        sa.Column("output_tokens", sa.Integer(), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("cost_inr", sa.Float(), nullable=False),
        sa.Column("error", sa.String(80)),
        sa.Column("created_at", TS, nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_llm_calls_conversation_id", "llm_calls", ["conversation_id"])


def downgrade() -> None:
    op.drop_table("llm_calls")
    op.drop_table("sync_checkpoints")
    op.drop_constraint("background_jobs_dedupe_key_key", "background_jobs", type_="unique")
    op.drop_column("background_jobs", "dedupe_key")
    op.drop_column("messages", "meta")
    op.drop_index("ix_conversations_state_last", table_name="conversations")
    op.drop_index("uq_conversations_current_case", table_name="conversations")
    op.create_unique_constraint("conversations_case_id_key", "conversations", ["case_id"])
    for column in (
        "locked_until",
        "last_customer_message_at",
        "last_message_at",
        "last_intent",
        "context",
        "is_current",
    ):
        op.drop_column("conversations", column)
    for column in (
        "escalation_reason",
        "escalated_at",
        "resolved_at",
        "first_contacted_at",
        "source",
    ):
        op.drop_column("ndr_cases", column)
    for column in ("payment_link", "next_attempt", "items"):
        op.drop_column("shipments", column)
