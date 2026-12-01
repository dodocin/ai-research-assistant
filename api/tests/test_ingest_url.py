"""Add-by-link: arXiv enrichment, PDF sniffing, and article fallback."""

from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from radar.config import settings
from radar.ingest.service import ingest_url

ARXIV_META = (
    '<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><entry>'
    "<title>The Real Paper Title</title><author><name>Jane Doe</name></author>"
    "</entry></feed>"
)

ARTICLE_HTML = (
    b"<html><head><title>Post</title></head><body><article>"
    b"<p>A reasonably long article paragraph with enough content for the extractor "
    b"to pull out as the main body text of this page.</p>"
    b"<p>A second paragraph adds more substance so extraction reliably succeeds.</p>"
    b"</article></body></html>"
)


def test_arxiv_link_uses_pdf_and_real_metadata(
    session: Session,
    make_pdf: Callable[[list[str]], bytes],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(settings, "storage_dir", tmp_path)
    pdf = make_pdf(["page one", "page two"])
    result = ingest_url(
        session,
        "https://arxiv.org/abs/2406.13352",
        fetch_pdf=lambda _u: pdf,
        fetch_meta=lambda _u: ARXIV_META,
    )
    assert result.created is True
    assert result.document.source_type == "pdf"
    assert result.document.title == "The Real Paper Title"
    assert result.document.authors == "Jane Doe"


def test_direct_pdf_link_is_sniffed_as_pdf(
    session: Session,
    make_pdf: Callable[[list[str]], bytes],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(settings, "storage_dir", tmp_path)
    pdf = make_pdf(["content"])  # pymupdf output starts with %PDF
    result = ingest_url(session, "https://example.com/paper", fetch_pdf=lambda _u: pdf)
    assert result.document.source_type == "pdf"


def test_article_link_falls_back_to_web(
    session: Session, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(settings, "storage_dir", tmp_path)
    result = ingest_url(session, "https://example.com/post", fetch_pdf=lambda _u: ARTICLE_HTML)
    assert result.document.source_type == "url"
    assert "article paragraph" in result.document.pages[0].text


def test_by_url_endpoint_rejects_non_http(client: TestClient) -> None:
    assert client.post("/documents/by-url", json={"url": "not-a-url"}).status_code == 400
