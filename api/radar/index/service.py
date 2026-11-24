"""Build the searchable index for a document.

The pipeline stage after extraction:

    pages → chunk into passages → embed each passage → store as ``chunks`` rows

Kept framework-free (no FastAPI, no Typer) and embedder-injected, so the HTTP
endpoint, the CLI and the tests all drive the same code with whatever embedder
they choose (the real local model, or the fake one in tests).
"""

from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from radar.chunk import chunk_pages
from radar.config import settings
from radar.db.models import Chunk, Document, Page
from radar.embed.base import Embedder


@dataclass(frozen=True)
class IndexResult:
    document_id: int
    chunk_count: int
    created: bool  # False when already indexed and left untouched


def _existing_chunk_count(session: Session, document_id: int) -> int:
    stmt = select(Chunk.id).where(Chunk.document_id == document_id)
    return len(session.scalars(stmt).all())


def index_document(
    session: Session,
    document: Document,
    embedder: Embedder,
    *,
    replace: bool = False,
) -> IndexResult:
    """Chunk, embed and store a document's passages.

    Idempotent: if the document already has chunks and ``replace`` is False, it
    is left as-is. Pass ``replace=True`` to re-embed from scratch — which is how
    you switch embedding models cleanly.
    """
    existing = _existing_chunk_count(session, document.id)
    if existing and not replace:
        return IndexResult(document_id=document.id, chunk_count=existing, created=False)

    # Starting fresh: drop any prior chunks for this document.
    session.execute(delete(Chunk).where(Chunk.document_id == document.id))

    pages = session.scalars(
        select(Page).where(Page.document_id == document.id).order_by(Page.page_number)
    ).all()
    passages = chunk_pages(
        [(p.page_number, p.text) for p in pages],
        max_chars=settings.chunk_max_chars,
        overlap=settings.chunk_overlap_chars,
    )

    vectors = embedder.embed_texts([p.text for p in passages])
    for index, (passage, vector) in enumerate(zip(passages, vectors, strict=True)):
        session.add(
            Chunk(
                document_id=document.id,
                page_number=passage.page_number,
                chunk_index=index,
                text=passage.text,
                embedding=vector,
                model_name=embedder.model_name,
                dimension=embedder.dimension,
            )
        )
    session.commit()
    return IndexResult(document_id=document.id, chunk_count=len(passages), created=True)


def ensure_document_indexed(
    session: Session, document: Document, embedder: Embedder
) -> IndexResult:
    """Index the document if it has no chunks yet; otherwise a no-op.

    Lets ``/search`` work right after ingest without a separate manual step.
    """
    return index_document(session, document, embedder, replace=False)
