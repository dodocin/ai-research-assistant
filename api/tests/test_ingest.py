"""The ingest service: correct page count, text on every page, de-duplication."""

from collections.abc import Callable
from pathlib import Path

from sqlalchemy.orm import Session

from radar.db.models import Document
from radar.ingest.service import ingest_pdf


def test_ingest_stores_document_and_pages(
    session: Session,
    make_pdf: Callable[[list[str]], bytes],
    tmp_path: Path,
) -> None:
    pdf = make_pdf([f"Content of page {i}" for i in range(1, 6)])

    result = ingest_pdf(session, pdf, source="paper.pdf", storage_dir=tmp_path)

    assert result.created is True
    doc = result.document
    assert doc.id is not None
    assert doc.page_count == 5
    assert len(doc.pages) == 5
    # Pages are 1-based, ordered, and each carries its own text.
    for i, page in enumerate(doc.pages, start=1):
        assert page.page_number == i
        assert f"page {i}" in page.text
    # The raw file was written to storage, addressed by its hash.
    assert Path(doc.storage_path).is_file()
    assert doc.content_hash in doc.storage_path


def test_ingest_falls_back_to_filename_for_title(
    session: Session,
    make_pdf: Callable[[list[str]], bytes],
    tmp_path: Path,
) -> None:
    result = ingest_pdf(session, make_pdf(["x"]), source="my-report.pdf", storage_dir=tmp_path)
    assert result.document.title == "my-report"


def test_ingest_is_idempotent_by_content_hash(
    session: Session,
    make_pdf: Callable[[list[str]], bytes],
    tmp_path: Path,
) -> None:
    pdf = make_pdf(["same bytes"])

    first = ingest_pdf(session, pdf, source="a.pdf", storage_dir=tmp_path)
    second = ingest_pdf(session, pdf, source="a-again.pdf", storage_dir=tmp_path)

    assert first.created is True
    assert second.created is False
    assert first.document.id == second.document.id
    assert session.query(Document).count() == 1
