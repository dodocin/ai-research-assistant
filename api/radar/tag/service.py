"""Apply a tagger to a document and store the result.

``tag_document`` tags and commits. ``try_tag_document`` is the best-effort form
used right after ingestion — a tagging failure (or a missing key) must never
stop a document from being ingested, so it swallows errors and returns False.
"""

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from radar.config import settings
from radar.db.models import Document, Page
from radar.tag.base import Tagger

logger = logging.getLogger(__name__)


def _document_text(session: Session, document_id: int, limit: int) -> str:
    pages = session.scalars(
        select(Page).where(Page.document_id == document_id).order_by(Page.page_number)
    ).all()
    return "\n".join(p.text for p in pages)[:limit]


def tag_document(session: Session, document: Document, tagger: Tagger) -> None:
    text = _document_text(session, document.id, settings.tag_excerpt_chars)
    result = tagger.tag(document.title or document.source, text)
    document.summary = result.summary or None
    document.tags = result.tags or None
    session.commit()


def try_tag_document(session: Session, document: Document, tagger: Tagger) -> bool:
    """Best-effort tagging: never raise. Returns True if it tagged."""
    try:
        tag_document(session, document, tagger)
        return True
    except Exception as exc:
        logger.warning("Tagging failed for document %s: %s", document.id, exc)
        session.rollback()
        return False
