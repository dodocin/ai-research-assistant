"""Ingestion orchestration.

Ties the steps together for a single PDF:

    hash → de-dup check → store raw → extract per page → write documents + pages

Kept free of FastAPI and Typer so both the HTTP endpoint and the CLI can call
the exact same code path.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from radar.config import settings
from radar.db.models import Document, Page
from radar.extract.pdf import extract_pdf
from radar.extract.web import extract_html
from radar.ingest.storage import compute_hash, store_raw
from radar.sources import arxiv
from radar.sources.fetch import fetch_bytes, fetch_text

_ARXIV_ID = re.compile(r"arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5})(?:v\d+)?", re.IGNORECASE)


@dataclass(frozen=True)
class IngestResult:
    """What came back from an ingest call."""

    document: Document
    created: bool  # False when the document already existed (de-duplicated)


def ingest_pdf(
    session: Session,
    data: bytes,
    source: str,
    storage_dir: Path | None = None,
) -> IngestResult:
    """Ingest one PDF given its raw bytes and a human-readable source label.

    Idempotent by content hash: ingesting the same bytes twice returns the
    existing document with ``created=False`` instead of duplicating it.
    """
    storage_dir = storage_dir or settings.storage_dir
    content_hash = compute_hash(data)

    existing = session.scalar(select(Document).where(Document.content_hash == content_hash))
    if existing is not None:
        return IngestResult(document=existing, created=False)

    extracted = extract_pdf(data)
    path = store_raw(data, content_hash, storage_dir)

    # Fall back to the source filename when the PDF carries no title metadata.
    title = extracted.title or Path(source).stem

    document = Document(
        title=title,
        source_type="pdf",
        source=source,
        authors=extracted.authors,
        page_count=extracted.page_count,
        content_hash=content_hash,
        storage_path=str(path),
        pages=[Page(page_number=i, text=text) for i, text in enumerate(extracted.pages, start=1)],
    )
    session.add(document)
    session.commit()
    session.refresh(document)
    return IngestResult(document=document, created=True)


def ingest_url(
    session: Session,
    url: str,
    *,
    fetch_pdf: Callable[[str], bytes] = fetch_bytes,
    fetch_meta: Callable[[str], str] = fetch_text,
) -> IngestResult:
    """Add a single document from any link: arXiv, a direct PDF, or an article.

    arXiv links go straight to the PDF and get their real title/authors from the
    arXiv API. Other links are content-sniffed: ``%PDF`` → PDF pipeline, else the
    bytes are treated as HTML and run through the web extractor.
    """
    match = _ARXIV_ID.search(url)
    if match:
        arxiv_id = match.group(1)
        result = ingest_pdf(session, fetch_pdf(f"https://arxiv.org/pdf/{arxiv_id}"), source=url)
        if result.created:
            title, authors = arxiv.parse_metadata(fetch_meta(arxiv.metadata_url(arxiv_id)))
            result.document.title = title or result.document.title
            result.document.authors = authors or result.document.authors
            session.commit()
        return result

    data = fetch_pdf(url)
    if data[:5] == b"%PDF-":
        return ingest_pdf(session, data, source=url)

    html = data.decode("utf-8", errors="replace")
    return ingest_web(session, url, fetch_html=lambda _u: html)


def ingest_web(
    session: Session,
    url: str,
    *,
    fetch_html: Callable[[str], str],
    storage_dir: Path | None = None,
    title: str | None = None,
    published_date: date | None = None,
) -> IngestResult:
    """Ingest a web article: fetch the page, extract clean text, store it.

    A web article has no pages, so it becomes a single-page document. Idempotent
    by content hash (of the extracted text). ``fetch_html`` is injected so this
    stays testable offline.
    """
    storage_dir = storage_dir or settings.storage_dir
    html = fetch_html(url)
    extracted = extract_html(html)
    if not extracted.text:
        raise ValueError("No article text could be extracted from the page.")

    content_hash = compute_hash(extracted.text.encode("utf-8"))
    existing = session.scalar(select(Document).where(Document.content_hash == content_hash))
    if existing is not None:
        return IngestResult(document=existing, created=False)

    path = store_raw(html.encode("utf-8"), content_hash, storage_dir, suffix=".html")

    document = Document(
        title=title or extracted.title or url,
        source_type="url",
        source=url,
        authors=extracted.author,
        published_date=published_date or extracted.published_date,
        page_count=1,
        content_hash=content_hash,
        storage_path=str(path),
        pages=[Page(page_number=1, text=extracted.text)],
    )
    session.add(document)
    session.commit()
    session.refresh(document)
    return IngestResult(document=document, created=True)
