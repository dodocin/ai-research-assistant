"""Shared test fixtures.

Two database backends, on purpose:

- **SQLite** (``engine``/``session``/``client``) — fast, in-memory, Docker-free.
  Used for everything that doesn't need vectors: extraction, ingest, the M1
  document endpoints. It only creates the non-vector tables.

- **Postgres** (``pg_engine``/``pg_session``/``pg_client``) — a throwaway
  ``*_test`` database with the real pgvector extension. Used for chunk storage
  and vector search, which SQLite can't represent. These tests skip
  automatically when Postgres isn't reachable.

Embeddings in tests use ``FakeEmbedder`` (deterministic, offline) so the suite
never downloads or runs the real model.
"""

from collections.abc import Callable, Iterator
from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, make_url, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from radar.config import settings
from radar.db import models  # noqa: F401  (register tables on Base.metadata)
from radar.db.base import Base
from radar.db.models import (
    Document,
    InboxItem,
    Page,
    Persona,
    ReaderSummary,
    Reflection,
    Setting,
    Source,
    ThinkExchange,
    ThinkingMove,
    Trace,
)
from radar.db.session import get_session
from radar.embed import get_embedder
from radar.embed.fake import FakeEmbedder
from radar.llm import get_chat_model
from radar.llm.fake import FakeChatModel
from radar.main import app
from radar.tag import get_tagger
from radar.tag.fake import FakeTagger
from radar.think import get_think_engine
from radar.think.fake import FakeThinkEngine

# ---------------------------------------------------------------------------
# SQLite backend — non-vector tables only
# ---------------------------------------------------------------------------

# Non-vector tables run on fast in-memory SQLite (the vector-backed chunks table
# needs Postgres; chat/search tests use the pg_* fixtures).
_SQLITE_TABLES = [
    Document.__table__,
    Page.__table__,
    Source.__table__,
    InboxItem.__table__,
    ReaderSummary.__table__,
    Persona.__table__,
    Reflection.__table__,
    ThinkExchange.__table__,
    ThinkingMove.__table__,
    Setting.__table__,
    Trace.__table__,
]


@pytest.fixture
def engine() -> Iterator[Engine]:
    eng = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,  # one shared in-memory connection
    )
    # Only the relational tables — the vector-backed ``chunks`` table needs pgvector.
    Base.metadata.create_all(eng, tables=_SQLITE_TABLES)
    yield eng
    eng.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with Session(engine) as sess:
        yield sess


@pytest.fixture
def client(engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    # Store raw files under a throwaway tmp dir, not the real storage dir.
    monkeypatch.setattr(settings, "storage_dir", tmp_path)

    def override_get_session() -> Iterator[Session]:
        with Session(engine) as sess:
            yield sess

    app.dependency_overrides[get_session] = override_get_session
    app.dependency_overrides[get_embedder] = lambda: FakeEmbedder()
    app.dependency_overrides[get_chat_model] = lambda: FakeChatModel()
    app.dependency_overrides[get_tagger] = lambda: FakeTagger()
    app.dependency_overrides[get_think_engine] = lambda: FakeThinkEngine()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Postgres backend — real pgvector, for chunks and search
# ---------------------------------------------------------------------------


def _ensure_test_database() -> str:
    """Create a ``<db>_test`` database next to the configured one; return its URL.

    Skips the whole Postgres test suite if the server can't be reached.
    """
    base = make_url(settings.database_url)
    test_db = f"{base.database}_test"
    admin_url = base.render_as_string(hide_password=False)
    try:
        admin = create_engine(admin_url, isolation_level="AUTOCOMMIT")
        with admin.connect() as conn:
            exists = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": test_db}
            ).scalar()
            if not exists:
                conn.execute(text(f'CREATE DATABASE "{test_db}"'))
        admin.dispose()
    except OperationalError as exc:
        pytest.skip(f"Postgres not available for vector tests: {exc}")
    return base.set(database=test_db).render_as_string(hide_password=False)


@pytest.fixture(scope="session")
def pg_engine() -> Iterator[Engine]:
    url = _ensure_test_database()
    eng = create_engine(url)
    with eng.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(eng)  # all tables, including chunks
    yield eng
    Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture
def pg_session(pg_engine: Engine) -> Iterator[Session]:
    with Session(pg_engine) as sess:
        yield sess
        # Isolate tests: wipe documents (cascades to pages + chunks).
        sess.rollback()
        sess.execute(text("TRUNCATE documents RESTART IDENTITY CASCADE"))
        sess.commit()


@pytest.fixture
def pg_client(
    pg_engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    monkeypatch.setattr(settings, "storage_dir", tmp_path)

    def override_get_session() -> Iterator[Session]:
        with Session(pg_engine) as sess:
            yield sess

    app.dependency_overrides[get_session] = override_get_session
    app.dependency_overrides[get_embedder] = lambda: FakeEmbedder()
    app.dependency_overrides[get_chat_model] = lambda: FakeChatModel()
    app.dependency_overrides[get_tagger] = lambda: FakeTagger()
    app.dependency_overrides[get_think_engine] = lambda: FakeThinkEngine()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    with Session(pg_engine) as sess:
        sess.execute(text("TRUNCATE documents RESTART IDENTITY CASCADE"))
        sess.commit()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


@pytest.fixture
def make_pdf() -> Callable[[list[str]], bytes]:
    """Return a factory that builds a PDF (as bytes) with one page per string."""

    def _make(pages: list[str]) -> bytes:
        doc = pymupdf.open()
        for text_ in pages:
            page = doc.new_page()
            page.insert_text((72, 72), text_)
        data: bytes = doc.tobytes()
        doc.close()
        return data

    return _make
