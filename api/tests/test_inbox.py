"""The review inbox: admitting (web + pdf) and skipping, plus web extraction."""

from collections.abc import Callable

from sqlalchemy.orm import Session

from radar.db.models import InboxItem
from radar.inbox import admit_item, pending_items, skip_item
from radar.ingest.service import ingest_web

ARTICLE_HTML = """<html><head><title>Context Engineering</title></head><body>
<article>
<h1>Context Engineering</h1>
<p>Context engineering is about curating the tokens a model sees during
inference. It matters because context windows are finite and attention degrades
as they fill up.</p>
<p>Compaction summarizes earlier content into a fresh window. Note-taking
records durable facts outside the window. Together these keep an agent coherent
across long, multi-step tasks.</p>
</article></body></html>"""


def test_ingest_web_creates_a_single_page_url_document(session: Session, tmp_path: object) -> None:
    result = ingest_web(
        session,
        "https://example.com/context-engineering",
        fetch_html=lambda _u: ARTICLE_HTML,
        storage_dir=tmp_path,  # type: ignore[arg-type]
    )
    doc = result.document
    assert result.created is True
    assert doc.source_type == "url"
    assert doc.page_count == 1
    assert "context engineering" in doc.pages[0].text.lower()


def test_ingest_web_is_idempotent_by_content_hash(session: Session, tmp_path: object) -> None:
    kwargs = dict(fetch_html=lambda _u: ARTICLE_HTML, storage_dir=tmp_path)
    first = ingest_web(session, "https://example.com/a", **kwargs)  # type: ignore[arg-type]
    second = ingest_web(session, "https://example.com/b", **kwargs)  # type: ignore[arg-type]
    assert first.created is True
    assert second.created is False
    assert first.document.id == second.document.id


def test_admit_web_item_ingests_and_marks_admitted(
    session: Session, monkeypatch, tmp_path: object
) -> None:
    from radar.config import settings

    monkeypatch.setattr(settings, "storage_dir", tmp_path)
    item = InboxItem(
        kind="url",
        external_url="https://example.com/post",
        title="A Post",
        status="pending",
    )
    session.add(item)
    session.commit()

    doc = admit_item(session, item, fetch_html=lambda _u: ARTICLE_HTML)
    assert item.status == "admitted"
    assert item.document_id == doc.id
    assert doc.source_type == "url"


def test_admit_pdf_item_uses_the_pdf_pipeline(
    session: Session, make_pdf: Callable[[list[str]], bytes], monkeypatch, tmp_path: object
) -> None:
    from radar.config import settings

    monkeypatch.setattr(settings, "storage_dir", tmp_path)
    pdf = make_pdf(["page one", "page two"])
    item = InboxItem(
        kind="pdf",
        external_url="https://arxiv.org/pdf/2611.00001v1",
        title="A Paper",
        status="pending",
    )
    session.add(item)
    session.commit()

    doc = admit_item(session, item, fetch_pdf=lambda _u: pdf)
    assert item.status == "admitted"
    assert doc.source_type == "pdf"
    assert doc.page_count == 2


def test_skip_removes_item_from_pending(session: Session) -> None:
    item = InboxItem(kind="url", external_url="https://example.com/x", status="pending")
    session.add(item)
    session.commit()

    skip_item(session, item)
    assert item.status == "skipped"
    assert list(pending_items(session)) == []
