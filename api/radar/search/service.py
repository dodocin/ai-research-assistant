"""Find the passages closest in meaning to a query.

The retrieval half of RAG:

    query text → embed (same model as the chunks) → nearest vectors in pgvector

"Nearest" is by **cosine distance** — the angle between two vectors. A small
angle means similar direction, i.e. similar meaning, regardless of length.
pgvector computes this in the database with the ``<=>`` operator (exposed by
SQLAlchemy as ``cosine_distance``), so ranking happens where the data lives.

We report a **score = 1 − distance**, so higher is better and an identical match
scores ~1.0.
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from radar.db.models import Chunk
from radar.embed.base import Embedder


@dataclass(frozen=True)
class SearchHit:
    chunk_id: int
    page_number: int
    chunk_index: int
    text: str
    score: float  # cosine similarity in [-1, 1]; higher = closer in meaning


def search_document(
    session: Session,
    document_id: int,
    query: str,
    embedder: Embedder,
    *,
    k: int = 5,
) -> list[SearchHit]:
    """Return the ``k`` passages of a document closest to ``query``."""
    query_vector = embedder.embed_query(query)
    distance = Chunk.embedding.cosine_distance(query_vector)

    rows = session.execute(
        select(Chunk, distance.label("distance"))
        .where(Chunk.document_id == document_id)
        .order_by(distance)
        .limit(k)
    ).all()

    return [
        SearchHit(
            chunk_id=chunk.id,
            page_number=chunk.page_number,
            chunk_index=chunk.chunk_index,
            text=chunk.text,
            score=1.0 - float(dist),
        )
        for chunk, dist in rows
    ]
