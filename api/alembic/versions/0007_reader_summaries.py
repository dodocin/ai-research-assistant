"""reader_summaries table (M6)

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-30

Persona-specific grounded summaries (engineer / pm / executive), cached per
document so they aren't regenerated on every view.
"""

import sqlalchemy as sa

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "reader_summaries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "document_id",
            sa.Integer(),
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("persona", sa.String(length=32), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("citations", sa.JSON(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("document_id", "persona", name="uq_reader_summary_doc_persona"),
    )
    op.create_index("ix_reader_summaries_document_id", "reader_summaries", ["document_id"])


def downgrade() -> None:
    op.drop_index("ix_reader_summaries_document_id", table_name="reader_summaries")
    op.drop_table("reader_summaries")
