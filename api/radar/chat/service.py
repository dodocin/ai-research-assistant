"""Grounded chat orchestration (M3).

Ties M2 retrieval to the chat model, and logs a trace:

    ensure indexed → search top-k passages → model answers only from them
                   → write a traces row (tokens, cost, latency)

Framework-free and dependency-injected (embedder + chat model), so the HTTP
endpoint, the eval and the tests all drive the same path.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from radar.config import settings
from radar.db.models import Document, Trace
from radar.embed.base import Embedder
from radar.index.service import ensure_document_indexed
from radar.llm.base import AnswerComplete, ChatModel, GroundedAnswer, Passage, TextDelta
from radar.search.service import search_document


@dataclass(frozen=True)
class ChatResult:
    answer: GroundedAnswer
    trace_id: int


def _retrieve_passages(
    session: Session, document: Document, question: str, embedder: Embedder, k: int | None
) -> list[Passage]:
    ensure_document_indexed(session, document, embedder)
    hits = search_document(session, document.id, question, embedder, k=k or settings.chat_search_k)
    return [Passage(chunk_id=h.chunk_id, page_number=h.page_number, text=h.text) for h in hits]


def _log_trace(session: Session, document: Document, question: str, answer: GroundedAnswer) -> int:
    trace = Trace(
        operation="chat",
        model_name=answer.model_name,
        document_id=document.id,
        question=question,
        input_tokens=answer.usage.input_tokens,
        output_tokens=answer.usage.output_tokens,
        cost_usd=answer.cost_usd,
        latency_ms=answer.latency_ms,
        declined=answer.declined,
        citation_count=len(answer.citations),
    )
    session.add(trace)
    session.commit()
    session.refresh(trace)
    return trace.id


def _answer_payload(answer: GroundedAnswer, trace_id: int) -> dict[str, Any]:
    """The 'done' event / response body shape, shared by streaming and not."""
    return {
        "answer": answer.text,
        "declined": answer.declined,
        "citations": [
            {"page_number": c.page_number, "chunk_id": c.chunk_id, "quoted_text": c.quoted_text}
            for c in answer.citations
        ],
        "model": answer.model_name,
        "input_tokens": answer.usage.input_tokens,
        "output_tokens": answer.usage.output_tokens,
        "cost_usd": answer.cost_usd,
        "latency_ms": answer.latency_ms,
        "trace_id": trace_id,
    }


def answer_question(
    session: Session,
    document: Document,
    question: str,
    embedder: Embedder,
    chat_model: ChatModel,
    *,
    k: int | None = None,
) -> ChatResult:
    """Answer a question about one document, grounded in its retrieved passages."""
    passages = _retrieve_passages(session, document, question, embedder, k)
    answer = chat_model.answer(question, passages)
    trace_id = _log_trace(session, document, question, answer)
    return ChatResult(answer=answer, trace_id=trace_id)


def stream_answer(
    session: Session,
    document: Document,
    question: str,
    embedder: Embedder,
    chat_model: ChatModel,
    *,
    k: int | None = None,
) -> Iterator[dict[str, Any]]:
    """Yield ``{"type": "delta", ...}`` events as text arrives, then one ``"done"``.

    The trace is written once the full answer is known (on the final event), so
    cost and citations ride out on the last event alongside the trace id.
    """
    passages = _retrieve_passages(session, document, question, embedder, k)
    for event in chat_model.answer_stream(question, passages):
        if isinstance(event, TextDelta):
            yield {"type": "delta", "text": event.text}
        elif isinstance(event, AnswerComplete):
            trace_id = _log_trace(session, document, question, event.answer)
            yield {"type": "done", **_answer_payload(event.answer, trace_id)}
