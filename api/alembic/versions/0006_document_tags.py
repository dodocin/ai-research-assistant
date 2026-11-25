"""summary + tags on documents (M5)

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-25

A cheap model fills these in after ingest: a short summary and a few topic tags,
which power the library filters.
"""

import sqlalchemy as sa

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("documents", sa.Column("summary", sa.Text(), nullable=True))
    op.add_column("documents", sa.Column("tags", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("documents", "tags")
    op.drop_column("documents", "summary")
