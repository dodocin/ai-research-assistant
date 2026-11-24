"""Vector search end to end, on real Postgres + pgvector (via the fake embedder).

These exercise the full M2 path: ingest → index (chunk + embed) → search, and
the HTTP endpoints. They skip automatically when Postgres isn't reachable.
"""

from collections.abc import Callable

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from radar.db.models import Chunk
from radar.embed.fake import FakeEmbedder
from radar.index.service import index_document
from radar.ingest.service import ingest_pdf
from radar.search.service import search_document


def _ingest(session: Session, make_pdf: Callable[[list[str]], bytes], pages: list[str]) -> int:
    result = ingest_pdf(session, make_pdf(pages), source="doc.pdf")
    return result.document.id


def test_indexing_creates_chunks_tagged_with_model_and_dimension(
    pg_session: Session, make_pdf: Callable[[list[str]], bytes]
) -> None:
    from radar.db.models import Document

    doc_id = _ingest(pg_session, make_pdf, ["page one text", "page two text"])
    result = index_document(pg_session, pg_session.get(Document, doc_id), FakeEmbedder())
    assert result.created is True
    assert result.chunk_count >= 2

    chunks = pg_session.query(Chunk).filter_by(document_id=doc_id).all()
    assert {c.page_number for c in chunks} == {1, 2}
    assert all(c.model_name == "fake-deterministic" for c in chunks)
    assert all(c.dimension == len(c.embedding) for c in chunks)


def test_indexing_is_idempotent_unless_replace(
    pg_session: Session, make_pdf: Callable[[list[str]], bytes]
) -> None:
    from radar.db.models import Document

    doc_id = _ingest(pg_session, make_pdf, ["alpha", "beta"])
    document = pg_session.get(Document, doc_id)

    first = index_document(pg_session, document, FakeEmbedder())
    second = index_document(pg_session, document, FakeEmbedder())
    assert first.created is True
    assert second.created is False
    assert second.chunk_count == first.chunk_count

    replaced = index_document(pg_session, document, FakeEmbedder(), replace=True)
    assert replaced.created is True


def test_search_returns_the_passage_matching_the_query_on_top(
    pg_session: Session, make_pdf: Callable[[list[str]], bytes]
) -> None:
    from radar.db.models import Document

    # Distinct pages; the query reuses page 3's exact text, so with a
    # deterministic embedder that page's chunk must be the closest match.
    pages = [
        "the history of maritime navigation and sextants",
        "recipes for sourdough bread and fermentation",
        "quantum entanglement and bell inequalities",
        "the migration patterns of arctic terns",
    ]
    doc_id = _ingest(pg_session, make_pdf, pages)
    index_document(pg_session, pg_session.get(Document, doc_id), FakeEmbedder())

    hits = search_document(
        pg_session, doc_id, "quantum entanglement and bell inequalities", FakeEmbedder(), k=3
    )
    assert hits[0].page_number == 3
    assert hits[0].score > 0.99  # exact-text match ≈ perfect similarity
    assert len(hits) == 3


def test_search_endpoint_indexes_on_demand_and_returns_hits(
    pg_client: TestClient, make_pdf: Callable[[list[str]], bytes]
) -> None:
    # Upload via the API (not pre-indexed).
    pdf = make_pdf(["solar panels and photovoltaics", "the economics of wind turbines"])
    up = pg_client.post("/documents", files={"file": ("energy.pdf", pdf, "application/pdf")})
    assert up.status_code == 201
    doc_id = up.json()["id"]

    # Searching triggers indexing automatically. The fake embedder matches on
    # exact text, so query page 2's text to assert the plumbing deterministically
    # (semantic/partial matching is the real model's job, checked in the eval).
    resp = pg_client.get(
        f"/documents/{doc_id}/search",
        params={"q": "the economics of wind turbines", "k": 2},
    )
    assert resp.status_code == 200
    hits = resp.json()
    assert hits[0]["page_number"] == 2
    assert hits[0]["score"] > 0.99


def test_search_unknown_document_is_404(pg_client: TestClient) -> None:
    assert pg_client.get("/documents/999/search", params={"q": "x"}).status_code == 404


def test_search_empty_query_is_400(
    pg_client: TestClient, make_pdf: Callable[[list[str]], bytes]
) -> None:
    pdf = make_pdf(["anything"])
    doc_id = pg_client.post("/documents", files={"file": ("a.pdf", pdf, "application/pdf")}).json()[
        "id"
    ]
    assert pg_client.get(f"/documents/{doc_id}/search", params={"q": "  "}).status_code == 400
