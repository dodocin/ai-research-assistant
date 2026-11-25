"""Polling: pull candidates from curated sources into the review inbox.

Nothing here ingests anything — it only *discovers* and queues items as
'pending'. You admit them later. Dedup (by URL, against the inbox and existing
documents) and per-source keyword filters keep the queue clean and on-topic.

The ``fetch`` callable is injected so tests run offline.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from radar.config import settings
from radar.db.models import Document, InboxItem, Source
from radar.sources import arxiv, rss
from radar.sources.base import Candidate
from radar.sources.fetch import fetch_text

Fetcher = Callable[[str], str]


@dataclass(frozen=True)
class SourcePollResult:
    source_id: int
    name: str
    new_items: int
    error: str | None  # set when this source failed (others still ran)


def _keywords(raw: str | None) -> list[str]:
    return [k.strip().lower() for k in (raw or "").split(",") if k.strip()]


def matches_filters(text: str, include: str | None, exclude: str | None) -> bool:
    lowered = text.lower()
    if any(k in lowered for k in _keywords(exclude)):
        return False
    includes = _keywords(include)
    if includes:
        return any(k in lowered for k in includes)
    return True


def candidates_for(source: Source, fetch: Fetcher) -> list[Candidate]:
    if source.kind == "rss":
        content = fetch(source.config)
        cands = rss.parse_feed(content)
        if cands:
            return cands
        # The config may be a page, not a feed — discover its feed and retry.
        feed_url = rss.discover_feed_url(content, source.config)
        return rss.parse_feed(fetch(feed_url)) if feed_url else []
    if source.kind == "arxiv":
        return arxiv.parse_response(fetch(arxiv.query_url(source.config)))
    if source.kind == "url":
        return [Candidate("url", source.config, None, None, None)]
    raise ValueError(f"Unknown source kind: {source.kind!r}")


def _is_duplicate(session: Session, url: str) -> bool:
    if session.scalar(select(InboxItem.id).where(InboxItem.external_url == url)):
        return True
    if session.scalar(select(Document.id).where(Document.source == url)):
        return True
    return False


def poll_source(session: Session, source: Source, fetch: Fetcher = fetch_text) -> list[InboxItem]:
    """Discover new items from one source and queue them as pending."""
    created: list[InboxItem] = []
    # Newest-first feeds: keep only the most recent items so a big archive
    # doesn't flood the inbox in one poll.
    candidates = candidates_for(source, fetch)[: settings.poll_max_items_per_source]
    for cand in candidates:
        haystack = f"{cand.title or ''} {cand.summary or ''}"
        if not matches_filters(haystack, source.include_keywords, source.exclude_keywords):
            continue
        if _is_duplicate(session, cand.external_url):
            continue
        item = InboxItem(
            source_id=source.id,
            kind=cand.kind,
            external_url=cand.external_url,
            title=cand.title,
            published_date=cand.published_date,
            summary=cand.summary,
            status="pending",
        )
        session.add(item)
        created.append(item)
    source.last_polled_at = datetime.now(UTC)
    session.commit()
    return created


def poll_all(session: Session, fetch: Fetcher = fetch_text) -> list[SourcePollResult]:
    """Poll every enabled source. A source that fails is recorded, not fatal —
    one bad feed never blocks the others."""
    sources = session.scalars(select(Source).where(Source.enabled.is_(True))).all()
    results: list[SourcePollResult] = []
    for source in sources:
        try:
            created = poll_source(session, source, fetch)
            results.append(SourcePollResult(source.id, source.name, len(created), None))
        except Exception as exc:
            session.rollback()  # discard this source's partial work
            results.append(SourcePollResult(source.id, source.name, 0, str(exc)))
    return results
