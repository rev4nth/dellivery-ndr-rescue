"""brand settings and voice calls

Additive only: two new tables.

Revision ID: 5d1f8a37c2be
Revises: 2a7c51e0b9d4
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "5d1f8a37c2be"
down_revision: str | None = "2a7c51e0b9d4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TS = sa.DateTime(timezone=True)
JSONB = postgresql.JSONB(astext_type=sa.Text())


def stamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", TS, nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", TS, nullable=False, server_default=sa.text("now()")),
    ]


def upgrade() -> None:
    op.create_table(
        "brand_settings",
        sa.Column("brand", sa.String(120), primary_key=True),
        sa.Column("tone", sa.String(20), nullable=False),
        sa.Column("actions", JSONB, nullable=False),
        sa.Column("languages", JSONB, nullable=False),
        sa.Column("voice_call", sa.Boolean(), nullable=False),
        sa.Column("updated_by", sa.String(120), nullable=False),
        *stamps(),
    )
    op.create_table(
        "voice_calls",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column(
            "conversation_id",
            sa.UUID(as_uuid=False),
            sa.ForeignKey("conversations.id"),
            nullable=False,
        ),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("requested_by", sa.String(120), nullable=False),
        sa.Column("ring_until", TS, nullable=False),
        sa.Column("answered_at", TS),
        sa.Column("ended_at", TS),
        *stamps(),
    )
    op.create_index("ix_voice_calls_conversation_id", "voice_calls", ["conversation_id"])


def downgrade() -> None:
    op.drop_table("voice_calls")
    op.drop_table("brand_settings")
