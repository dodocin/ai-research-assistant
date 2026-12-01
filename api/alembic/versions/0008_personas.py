"""personas table (M6)

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-30

Editable reader lenses for summaries. Rows are seeded at runtime
(``ensure_default_personas``) so the defaults exist on a fresh database.
"""

import sqlalchemy as sa

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "personas",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("key", sa.String(length=32), nullable=False),
        sa.Column("label", sa.String(length=64), nullable=False),
        sa.Column("focus", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("key", name="uq_personas_key"),
    )


def downgrade() -> None:
    op.drop_table("personas")
