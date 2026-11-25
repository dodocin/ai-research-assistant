"""Tagging: the fake tagger, storing results, best-effort failure, and the API."""

from collections.abc import Callable

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from radar.db.models import Document, Page
from radar.tag.base import Tagger, Tagging
from radar.tag.fake import FakeTagger
from radar.tag.service import tag_document, try_tag_document


def _doc(session: Session, title: str, text: str) -> Document:
    doc = Document(
        title=title,
        source_type="pdf",
        source=f"{title}.pdf",
        page_count=1,
        content_hash=title,
        storage_path="x",
        pages=[Page(page_number=1, text=text)],
    )
    session.add(doc)
    session.commit()
    return doc


def test_fake_tagger_produces_summary_and_tags() -> None:
    result = FakeTagger().tag("Robots", "Robots learn to walk. Reinforcement learning helps.")
    assert result.summary
    assert len(result.tags) >= 1
    assert all(t == t.lower() for t in result.tags)


def test_tag_document_stores_summary_and_tags(session: Session) -> None:
    doc = _doc(session, "Attention", "Transformers use self-attention for sequence modeling.")
    tag_document(session, doc, FakeTagger())
    assert doc.summary
    assert doc.tags and "attention" in " ".join(doc.tags)


class _BrokenTagger(Tagger):
    def __init__(self) -> None:
        self.model_name = "broken"

    def tag(self, title: str, text: str) -> Tagging:
        raise RuntimeError("boom")


def test_try_tag_document_never_raises(session: Session) -> None:
    doc = _doc(session, "Doc", "some text")
    assert try_tag_document(session, doc, _BrokenTagger()) is False
    assert doc.summary is None  # ingestion-safe: document survives untagged


def test_upload_tags_the_document(
    client: TestClient, make_pdf: Callable[[list[str]], bytes]
) -> None:
    pdf = make_pdf(["Photosynthesis converts sunlight into chemical energy in plants."])
    doc = client.post("/documents", files={"file": ("bio.pdf", pdf, "application/pdf")}).json()
    # The fake tagger ran at upload, so the response carries tags + summary.
    assert doc["summary"]
    assert isinstance(doc["tags"], list) and len(doc["tags"]) >= 1


def test_tag_endpoint_retags(client: TestClient, make_pdf: Callable[[list[str]], bytes]) -> None:
    pdf = make_pdf(["content about turbines and energy"])
    doc_id = client.post("/documents", files={"file": ("a.pdf", pdf, "application/pdf")}).json()[
        "id"
    ]
    retagged = client.post(f"/documents/{doc_id}/tag").json()
    assert "tags" in retagged
    assert client.post("/documents/999/tag").status_code == 404
