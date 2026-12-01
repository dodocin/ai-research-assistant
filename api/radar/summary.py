"""Reader-specific summaries (M6).

Generates a grounded, persona-specific summary of a document (reusing the
chat model's citation machinery) and caches it per (document, persona). Logs a
trace so summary cost shows up next to chat cost.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from radar.config import settings
from radar.db.models import Document, Page, ReaderSummary, Trace
from radar.llm.base import ChatModel, Passage
from radar.persona import get_persona


def _passages(session: Session, document_id: int, budget: int) -> list[Passage]:
    """Document pages as passages, up to a character budget (page = citation unit)."""
    pages = session.scalars(
        select(Page).where(Page.document_id == document_id).order_by(Page.page_number)
    ).all()
    out: list[Passage] = []
    used = 0
    for page in pages:
        if used >= budget:
            break
        text = page.text[: budget - used]
        if text.strip():
            out.append(Passage(chunk_id=0, page_number=page.page_number, text=text))
            used += len(text)
    return out


def get_or_create_reader_summary(
    session: Session,
    document: Document,
    persona: str,
    chat_model: ChatModel,
    *,
    refresh: bool = False,
) -> ReaderSummary:
    existing = session.scalar(
        select(ReaderSummary).where(
            ReaderSummary.document_id == document.id, ReaderSummary.persona == persona
        )
    )
    if existing is not None and not refresh:
        return existing

    persona_row = get_persona(session, persona)
    if persona_row is None:
        raise ValueError(f"Unknown persona: {persona!r}")

    passages = _passages(session, document.id, settings.summary_excerpt_chars)
    answer = chat_model.summarize(persona_row.focus, passages)
    citations = [
        {"page_number": c.page_number, "chunk_id": c.chunk_id, "quoted_text": c.quoted_text}
        for c in answer.citations
    ]

    row = existing or ReaderSummary(document_id=document.id, persona=persona)
    row.summary = answer.text
    row.citations = citations
    if existing is None:
        session.add(row)

    session.add(
        Trace(
            operation="summary",
            model_name=answer.model_name,
            document_id=document.id,
            question=f"summary:{persona}",
            input_tokens=answer.usage.input_tokens,
            output_tokens=answer.usage.output_tokens,
            cost_usd=answer.cost_usd,
            latency_ms=answer.latency_ms,
            declined=False,
            citation_count=len(citations),
        )
    )
    session.commit()
    session.refresh(row)
    return row
