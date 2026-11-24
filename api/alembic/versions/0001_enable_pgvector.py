"""enable pgvector extension

The very first migration simply turns on the `vector` extension. Everything the
Radar does — storing passage embeddings, nearest-neighbour search — depends on
it, so it has to exist before any table that uses a vector column (M2).

Revision ID: 0001
Revises:
Create Date: 2026-11-24
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")


def downgrade() -> None:
    op.execute("DROP EXTENSION IF EXISTS vector")
