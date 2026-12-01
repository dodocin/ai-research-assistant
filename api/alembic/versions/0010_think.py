"""think_exchanges + thinking_moves tables (M6)

Revision ID: 0010
Revises: 0009
Create Date: 2026-11-30

Active-reading exchanges (quiz / what_if / push_back) and the thinking moves the
reader made, each justified by quoted words.
"""

import sqlalchemy as sa

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "think_exchanges",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "document_id",
            sa.Integer(),
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("mode", sa.String(length=16), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column("state", sa.JSON(), nullable=True),
        sa.Column("score", sa.Integer(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_think_exchanges_document_id", "think_exchanges", ["document_id"])
    op.create_table(
        "thinking_moves",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "exchange_id",
            sa.Integer(),
            sa.ForeignKey("think_exchanges.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("move", sa.String(length=32), nullable=False),
        sa.Column("quote", sa.Text(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_thinking_moves_exchange_id", "thinking_moves", ["exchange_id"])


def downgrade() -> None:
    op.drop_index("ix_thinking_moves_exchange_id", table_name="thinking_moves")
    op.drop_table("thinking_moves")
    op.drop_index("ix_think_exchanges_document_id", table_name="think_exchanges")
    op.drop_table("think_exchanges")
