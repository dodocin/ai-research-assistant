"""Grounded chat end to end, on Postgres with the fake model (no key, no tokens).

Exercises the full M3 path: retrieve → answer from passages → citations → trace.
Skips automatically when Postgres isn't reachable.
"""

from collections.abc import Callable

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from radar.chat.service import answer_question
from radar.db.models import Document, Trace
from radar.embed.fake import FakeEmbedder
from radar.ingest.service import ingest_pdf
from radar.llm.fake import FakeChatModel


def _ingest(session: Session, make_pdf: Callable[[list[str]], bytes], pages: list[str]) -> Document:
    result = ingest_pdf(session, make_pdf(pages), source="doc.pdf")
    return result.document


def test_answer_is_grounded_and_writes_a_trace(
    pg_session: Session, make_pdf: Callable[[list[str]], bytes]
) -> None:
    doc = _ingest(
        pg_session,
        make_pdf,
        ["solar panels convert sunlight", "wind turbines generate electricity from wind"],
    )
    result = answer_question(
        pg_session, doc, "how do wind turbines work", FakeEmbedder(), FakeChatModel()
    )

    assert result.answer.declined is False
    assert result.answer.citations  # at least one citation
    # A trace row was logged with usage and cost.
    trace = pg_session.get(Trace, result.trace_id)
    assert trace is not None
    assert trace.operation == "chat"
    assert trace.document_id == doc.id
    assert trace.input_tokens > 0
    assert trace.citation_count == len(result.answer.citations)


def test_unanswerable_question_is_declined(
    pg_session: Session, make_pdf: Callable[[list[str]], bytes]
) -> None:
    doc = _ingest(pg_session, make_pdf, ["a page about marine biology"])
    result = answer_question(
        pg_session,
        doc,
        "[UNANSWERABLE] what were the quarterly earnings",
        FakeEmbedder(),
        FakeChatModel(),
    )
    assert result.answer.declined is True
    assert result.answer.citations == []
    trace = pg_session.get(Trace, result.trace_id)
    assert trace is not None and trace.declined is True


def test_chat_endpoint_returns_answer_with_citations_and_cost(
    pg_client: TestClient, make_pdf: Callable[[list[str]], bytes]
) -> None:
    pdf = make_pdf(["the mitochondria is the powerhouse of the cell"])
    doc_id = pg_client.post(
        "/documents", files={"file": ("bio.pdf", pdf, "application/pdf")}
    ).json()["id"]

    resp = pg_client.post(
        f"/documents/{doc_id}/chat", json={"question": "what is the mitochondria"}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["declined"] is False
    assert body["citations"][0]["page_number"] == 1
    assert "cost_usd" in body and "trace_id" in body
    assert body["model"] == "fake-chat"


def test_chat_stream_emits_deltas_then_a_done_event(
    pg_client: TestClient, make_pdf: Callable[[list[str]], bytes]
) -> None:
    import json

    pdf = make_pdf(["the mitochondria is the powerhouse of the cell"])
    doc_id = pg_client.post(
        "/documents", files={"file": ("bio.pdf", pdf, "application/pdf")}
    ).json()["id"]

    with pg_client.stream(
        "POST", f"/documents/{doc_id}/chat/stream", json={"question": "what is the mitochondria"}
    ) as resp:
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/event-stream")
        events = [
            json.loads(line[len("data: ") :])
            for line in resp.iter_lines()
            if line.startswith("data: ")
        ]

    assert events[0]["type"] == "delta"
    done = events[-1]
    assert done["type"] == "done"
    assert done["declined"] is False
    assert done["citations"][0]["page_number"] == 1
    assert "trace_id" in done and "cost_usd" in done


def test_chat_endpoint_unknown_document_is_404(pg_client: TestClient) -> None:
    resp = pg_client.post("/documents/999/chat", json={"question": "hi"})
    assert resp.status_code == 404


def test_chat_endpoint_empty_question_is_400(
    pg_client: TestClient, make_pdf: Callable[[list[str]], bytes]
) -> None:
    pdf = make_pdf(["content"])
    doc_id = pg_client.post("/documents", files={"file": ("a.pdf", pdf, "application/pdf")}).json()[
        "id"
    ]
    resp = pg_client.post(f"/documents/{doc_id}/chat", json={"question": "   "})
    assert resp.status_code == 400
