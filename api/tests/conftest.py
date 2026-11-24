"""Shared test fixtures.

M1 tables are plain relational tables (no vector columns yet), so tests run
against in-memory SQLite — fast and Docker-free. A vector-backed Postgres
fixture arrives alongside the embeddings work in M2.
"""

from collections.abc import Callable, Iterator
from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from radar.config import settings
from radar.db import models  # noqa: F401  (register tables on Base.metadata)
from radar.db.base import Base
from radar.db.session import get_session
from radar.main import app


@pytest.fixture
def engine() -> Iterator[Engine]:
    eng = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,  # one shared in-memory connection
    )
    Base.metadata.create_all(eng)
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
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def make_pdf() -> Callable[[list[str]], bytes]:
    """Return a factory that builds a PDF (as bytes) with one page per string."""

    def _make(pages: list[str]) -> bytes:
        doc = pymupdf.open()
        for text in pages:
            page = doc.new_page()
            page.insert_text((72, 72), text)
        data: bytes = doc.tobytes()
        doc.close()
        return data

    return _make
