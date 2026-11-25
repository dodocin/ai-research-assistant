"""Library maintenance: removing documents.

Removing a document is the inverse of admitting one. It deletes the document
(its pages and chunks cascade away), deletes the stored raw file, and returns
any inbox item that produced it to 'pending' — so an admit can be undone and the
item reviewed again.
"""

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from radar.db.models import Document, InboxItem


def remove_document(session: Session, document: Document) -> None:
    # Return any inbox items that admitted this document to the review queue.
    items = session.scalars(select(InboxItem).where(InboxItem.document_id == document.id)).all()
    for item in items:
        item.status = "pending"
        item.document_id = None

    # Delete the raw stored file (best-effort).
    try:
        Path(document.storage_path).unlink(missing_ok=True)
    except OSError:
        pass

    session.delete(document)  # pages + chunks cascade
    session.commit()
