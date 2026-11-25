"""Extract clean article text (and metadata) from an HTML page with trafilatura.

The web counterpart to extract/pdf.py. A web article has no pages, so it becomes
a single-"page" document — enough for chunking, search and grounded chat.
"""

from dataclasses import dataclass
from datetime import date

import trafilatura

from radar.extract.clean import clean_text


@dataclass(frozen=True)
class ExtractedWeb:
    title: str | None
    author: str | None
    published_date: date | None
    text: str


def _parse_date(value: object) -> date | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def _clean(value: object) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def extract_html(html: str) -> ExtractedWeb:
    """Pull the main article text and basic metadata out of a page."""
    text = trafilatura.extract(html, include_comments=False, include_tables=False) or ""
    meta = trafilatura.extract_metadata(html)
    return ExtractedWeb(
        title=_clean(getattr(meta, "title", None)),
        author=_clean(getattr(meta, "author", None)),
        published_date=_parse_date(getattr(meta, "date", None)),
        text=clean_text(text).strip(),
    )
