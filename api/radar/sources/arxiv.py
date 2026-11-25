"""Query the arXiv API and parse its Atom response into PDF candidates.

arXiv returns an Atom feed, which feedparser reads. Each result becomes a 'pdf'
candidate — arXiv items are PDFs, so they flow straight into the PDF pipeline.
"""

import time
from datetime import date
from urllib.parse import urlencode

import feedparser

from radar.sources.base import Candidate

API_URL = "http://export.arxiv.org/api/query"


def query_url(query: str, *, max_results: int = 20) -> str:
    """Build an arXiv API URL. `query` is a search_query like 'cat:cs.CL'."""
    params = {
        "search_query": query,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
        "max_results": str(max_results),
    }
    return f"{API_URL}?{urlencode(params)}"


def _entry_date(entry: object) -> date | None:
    parsed = getattr(entry, "published_parsed", None)
    if isinstance(parsed, time.struct_time):
        return date(parsed.tm_year, parsed.tm_mon, parsed.tm_mday)
    return None


def _pdf_link(entry: object) -> str | None:
    for link in getattr(entry, "links", []):
        if link.get("type") == "application/pdf" or link.get("title") == "pdf":
            return str(link.get("href"))
    # Fall back to deriving the PDF URL from the abstract page.
    page = getattr(entry, "link", "")
    if "/abs/" in page:
        return page.replace("/abs/", "/pdf/")
    return None


def parse_response(content: str | bytes) -> list[Candidate]:
    parsed = feedparser.parse(content)
    candidates: list[Candidate] = []
    for entry in parsed.entries:
        pdf = _pdf_link(entry)
        if not pdf:
            continue
        candidates.append(
            Candidate(
                kind="pdf",
                external_url=pdf,
                title=entry.get("title"),
                published_date=_entry_date(entry),
                summary=entry.get("summary"),
            )
        )
    return candidates
