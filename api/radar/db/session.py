"""Engine and session factory.

`get_session` is a FastAPI-friendly dependency that yields a session and always
closes it, even if the request raises.
"""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from radar.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """Yield a database session, closing it when the caller is done."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
