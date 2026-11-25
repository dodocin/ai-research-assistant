"""Removing a document: it's gone, and its inbox item returns to pending."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from radar.db.models import Document, InboxItem, Page
from radar.inbox import admit_item
from radar.library import remove_document

ARTICLE_HTML = """<html><head><title>A Post</title></head><body>
<article><h1>A Post</h1>
<p>This is a reasonably long article paragraph so that the extractor has enough
content to pull out as the main body text of the page.</p>
<p>A second paragraph adds more substance, describing the topic in additional
detail so extraction reliably succeeds during the test.</p>
</article></body></html>"""


def test_remove_document_deletes_it_and_reopens_the_inbox_item(
    pg_session: Session, monkeypatch: pytest.MonkeyPatch, tmp_path: object
) -> None:
    from radar.config import settings

    monkeypatch.setattr(settings, "storage_dir", tmp_path)
    item = InboxItem(
        kind="url", external_url="https://example.com/post", title="A Post", status="pending"
    )
    pg_session.add(item)
    pg_session.commit()

    doc = admit_item(pg_session, item, fetch_html=lambda _u: ARTICLE_HTML)
    doc_id = doc.id
    assert item.status == "admitted"

    remove_document(pg_session, doc)

    assert pg_session.get(Document, doc_id) is None
    assert pg_session.query(Page).filter_by(document_id=doc_id).count() == 0
    # The inbox item is back in the queue, re-admittable.
    assert item.status == "pending"
    assert item.document_id is None


def test_delete_document_endpoint_removes_it(
    pg_client: TestClient, make_pdf: Callable[[list[str]], bytes]
) -> None:
    pdf = make_pdf(["a page"])
    doc_id = pg_client.post("/documents", files={"file": ("a.pdf", pdf, "application/pdf")}).json()[
        "id"
    ]

    assert pg_client.delete(f"/documents/{doc_id}").status_code == 204
    assert all(d["id"] != doc_id for d in pg_client.get("/documents").json())
    assert pg_client.delete("/documents/999").status_code == 404
