"""reflections table (M6)

Revision ID: 0009
Revises: 0008
Create Date: 2026-11-30

The reader's own note per document ("What changes for me?"), starrable, feeding
the Insights page and Obsidian export.
"""

import sqlalchemy as sa

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "reflections",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "document_id",
            sa.Integer(),
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("starred", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("document_id", name="uq_reflections_document"),
    )
    op.create_index("ix_reflections_document_id", "reflections", ["document_id"])


def downgrade() -> None:
    op.drop_index("ix_reflections_document_id", table_name="reflections")
    op.drop_table("reflections")
