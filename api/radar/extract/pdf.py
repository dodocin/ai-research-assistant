"""PDF text + metadata extraction via PyMuPDF.

The one rule that matters: text comes out **page by page**, in order, so every
passage can later be traced back to the page it appeared on. That page fidelity
is what makes citations possible.
"""

from dataclasses import dataclass

import pymupdf

from radar.extract.clean import clean_text


@dataclass(frozen=True)
class ExtractedPdf:
    """The result of reading a PDF: its metadata and one text string per page."""

    title: str | None
    authors: str | None
    page_count: int
    pages: list[str]  # pages[i] is the text of page (i + 1), 1-based


def _clean(value: str | None) -> str | None:
    """Normalise a metadata string; empty/whitespace becomes None."""
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def extract_pdf(data: bytes) -> ExtractedPdf:
    """Extract per-page text and document metadata from raw PDF bytes.

    Reading from a bytes stream (rather than a path) keeps extraction decoupled
    from storage — the caller decides where the raw file lives.
    """
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        page_count = doc.page_count
        pages = [clean_text(page.get_text()) for page in doc]
        meta = doc.metadata or {}

    return ExtractedPdf(
        title=_clean(meta.get("title")),
        authors=_clean(meta.get("author")),
        page_count=page_count,
        pages=pages,
    )
