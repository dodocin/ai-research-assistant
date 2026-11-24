"""The declarative base all ORM models inherit from.

Alembic imports this module's metadata to autogenerate migrations, so every
model module must be imported here (or somewhere imported here) to be seen.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Shared declarative base for all radar ORM models."""


# Import model modules below so their tables register on ``Base.metadata``.
# (None yet — the `documents` and `pages` tables arrive in M1.)
