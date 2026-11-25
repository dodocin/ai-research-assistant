"""Parse an RSS/Atom feed into candidates (pure — feed content in, items out).

Also discovers a feed URL from an ordinary HTML page, so a user can paste a
site's page (``openai.com/news/``) instead of hunting for its ``rss.xml``.
"""

import re
import time
from datetime import date
from urllib.parse import urljoin

import feedparser

from radar.sources.base import Candidate

_FEED_LINK = re.compile(
    r'<link[^>]+type=["\']application/(?:rss|atom)\+xml["\'][^>]*>', re.IGNORECASE
)
_HREF = re.compile(r'href=["\']([^"\']+)["\']', re.IGNORECASE)


def discover_feed_url(html: str, base_url: str) -> str | None:
    """Find a feed URL in a page's ``<link rel=alternate type=.../rss+xml>``."""
    match = _FEED_LINK.search(html)
    if match:
        href = _HREF.search(match.group(0))
        if href:
            return str(urljoin(base_url, href.group(1)))
    return None


def _entry_date(entry: object) -> date | None:
    parsed = getattr(entry, "published_parsed", None) or getattr(entry, "updated_parsed", None)
    if isinstance(parsed, time.struct_time):
        return date(parsed.tm_year, parsed.tm_mon, parsed.tm_mday)
    return None


def parse_feed(content: str | bytes) -> list[Candidate]:
    """Each feed entry becomes a 'url' candidate (a web article to extract)."""
    parsed = feedparser.parse(content)
    candidates: list[Candidate] = []
    for entry in parsed.entries:
        link = entry.get("link")
        if not link:
            continue
        candidates.append(
            Candidate(
                kind="url",
                external_url=link,
                title=entry.get("title"),
                published_date=_entry_date(entry),
                summary=entry.get("summary"),
            )
        )
    return candidates
