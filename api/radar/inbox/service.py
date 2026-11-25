"""Admit or skip inbox items.

Admitting is the only path from a discovered candidate to a real document: it
ingests the item (PDF via the PDF pipeline, web article via trafilatura) and
marks it admitted. Skipping just marks it so it stops showing up. Either way,
you — not the poller — decide what enters the library.

Network fetchers are injected so this is testable offline.
"""

from collections.abc import Callable, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from radar.db.models import Document, InboxItem
from radar.ingest.service import ingest_pdf, ingest_web
from radar.sources.fetch import fetch_bytes, fetch_text


def pending_items(session: Session) -> Sequence[InboxItem]:
    stmt = (
        select(InboxItem)
        .where(InboxItem.status == "pending")
        .order_by(InboxItem.discovered_at.desc())
    )
    return session.scalars(stmt).all()


def admit_item(
    session: Session,
    item: InboxItem,
    *,
    fetch_pdf: Callable[[str], bytes] = fetch_bytes,
    fetch_html: Callable[[str], str] = fetch_text,
) -> Document:
    """Ingest the item into the library and mark it admitted (idempotent)."""
    if item.status == "admitted" and item.document_id is not None:
        existing = session.get(Document, item.document_id)
        if existing is not None:
            return existing

    if item.kind == "pdf":
        result = ingest_pdf(session, fetch_pdf(item.external_url), source=item.external_url)
    else:
        result = ingest_web(
            session,
            item.external_url,
            fetch_html=fetch_html,
            title=item.title,
            published_date=item.published_date,
        )

    item.status = "admitted"
    item.document_id = result.document.id
    session.commit()
    return result.document


def skip_item(session: Session, item: InboxItem) -> None:
    item.status = "skipped"
    session.commit()
