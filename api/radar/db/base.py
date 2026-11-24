"""The declarative base all ORM models inherit from.

Alembic imports this module's metadata to autogenerate migrations, so every
model module must be imported here (or somewhere imported here) to be seen.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Shared declarative base for all radar ORM models."""


# Models live in ``radar.db.models`` and import this Base. They are imported for
# metadata registration in ``alembic/env.py`` (and wherever the app needs them),
# which avoids a circular import here.
