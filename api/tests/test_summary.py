"""Reader-specific summaries: generation, caching, personas, and the endpoint."""

from collections.abc import Callable

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from radar.db.models import Document, Page, ReaderSummary
from radar.llm.fake import FakeChatModel
from radar.summary import get_or_create_reader_summary


def _doc(session: Session, text: str) -> Document:
    doc = Document(
        title="Doc",
        source_type="pdf",
        source="doc.pdf",
        page_count=1,
        content_hash="h",
        storage_path="x",
        pages=[Page(page_number=1, text=text)],
    )
    session.add(doc)
    session.commit()
    return doc


def test_summary_is_generated_cached_and_grounded(session: Session) -> None:
    doc = _doc(session, "Transformers use self-attention to model sequences in parallel.")

    first = get_or_create_reader_summary(session, doc, "engineer", FakeChatModel())
    assert first.summary
    assert first.citations and first.citations[0]["page_number"] == 1

    # Second call returns the cached row (same id), no duplicate.
    second = get_or_create_reader_summary(session, doc, "engineer", FakeChatModel())
    assert second.id == first.id
    assert session.query(ReaderSummary).filter_by(document_id=doc.id).count() == 1


def test_personas_are_distinct_rows(session: Session) -> None:
    doc = _doc(session, "Some content about machine learning systems.")
    for persona in ("engineer", "pm", "executive"):
        get_or_create_reader_summary(session, doc, persona, FakeChatModel())
    rows = session.query(ReaderSummary).filter_by(document_id=doc.id).all()
    assert {r.persona for r in rows} == {"engineer", "pm", "executive"}
    # The fake model puts the persona in the text, so they differ.
    assert len({r.summary for r in rows}) == 3


def test_summary_endpoint(client: TestClient, make_pdf: Callable[[list[str]], bytes]) -> None:
    pdf = make_pdf(["Photosynthesis converts sunlight into chemical energy in plants."])
    doc_id = client.post("/documents", files={"file": ("bio.pdf", pdf, "application/pdf")}).json()[
        "id"
    ]

    resp = client.get(f"/documents/{doc_id}/summary", params={"persona": "executive"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["persona"] == "executive"
    assert body["summary"]
    assert body["citations"][0]["page_number"] == 1


def test_summary_endpoint_rejects_bad_persona(
    client: TestClient, make_pdf: Callable[[list[str]], bytes]
) -> None:
    pdf = make_pdf(["content"])
    doc_id = client.post("/documents", files={"file": ("a.pdf", pdf, "application/pdf")}).json()[
        "id"
    ]
    assert (
        client.get(f"/documents/{doc_id}/summary", params={"persona": "robot"}).status_code == 400
    )


def test_summary_endpoint_unknown_document_is_404(client: TestClient) -> None:
    assert client.get("/documents/999/summary", params={"persona": "pm"}).status_code == 404
