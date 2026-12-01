"""Reader personas (M6): the editable lenses behind reader-specific summaries.

Seeded with sensible defaults, but observable and editable by the user — the
``focus`` text is exactly what steers each summary, so it lives in the DB, not
hard-coded in a prompt.
"""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from radar.db.models import Persona

DEFAULT_PERSONAS = [
    {
        "key": "engineer",
        "label": "Engineer",
        "focus": (
            "Write for an engineer: focus on how it works — methods, architecture, "
            "techniques, and the technical specifics someone would implement or evaluate."
        ),
        "position": 0,
    },
    {
        "key": "pm",
        "label": "PM",
        "focus": (
            "Write for a product manager: focus on what it enables — use cases, "
            "tradeoffs, limitations, and the decisions a PM would weigh."
        ),
        "position": 1,
    },
    {
        "key": "executive",
        "label": "Exec",
        "focus": (
            "Write for an executive: focus on the bottom line — outcomes, impact, cost, "
            "risks, and strategic implications for a decision-maker."
        ),
        "position": 2,
    },
]


def ensure_default_personas(session: Session) -> None:
    """Seed the default personas once, if none exist yet."""
    if session.scalar(select(Persona.id).limit(1)) is not None:
        return
    for data in DEFAULT_PERSONAS:
        session.add(Persona(**data))
    session.commit()


def list_personas(session: Session) -> Sequence[Persona]:
    ensure_default_personas(session)
    return session.scalars(select(Persona).order_by(Persona.position, Persona.id)).all()


def get_persona(session: Session, key: str) -> Persona | None:
    ensure_default_personas(session)
    return session.scalar(select(Persona).where(Persona.key == key))
