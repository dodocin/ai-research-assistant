"""Obsidian export (M6): one Markdown file per document.

Assembles what you'd want to keep: the summary, your reflection, the thinking
moves you earned (with your quoted words), and cited quotes with page numbers.
"""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from radar.db.models import (
    Document,
    ReaderSummary,
    Reflection,
    ThinkExchange,
    ThinkingMove,
)
from radar.think.base import MOVE_LABELS


def document_markdown(session: Session, document: Document) -> str:
    lines: list[str] = [f"# {document.title or document.source}", ""]

    meta: list[str] = [f"- Source: {document.source}"]
    if document.authors:
        meta.append(f"- Authors: {document.authors}")
    if document.published_date:
        meta.append(f"- Published: {document.published_date}")
    if document.tags:
        meta.append("- Tags: " + ", ".join(f"#{t.replace(' ', '-')}" for t in document.tags))
    lines += meta + [""]

    if document.summary:
        lines += ["## Summary", "", document.summary, ""]

    reflection = session.scalar(select(Reflection).where(Reflection.document_id == document.id))
    if reflection and reflection.text.strip():
        lines += ["## My reflection", "", reflection.text.strip(), ""]

    moves = session.scalars(
        select(ThinkingMove)
        .join(ThinkExchange, ThinkingMove.exchange_id == ThinkExchange.id)
        .where(ThinkExchange.document_id == document.id)
    ).all()
    if moves:
        lines += ["## Thinking moves", ""]
        for m in moves:
            lines.append(f"- **{MOVE_LABELS.get(m.move, m.move)}** — “{m.quote.strip()}”")
        lines.append("")

    summaries = session.scalars(
        select(ReaderSummary).where(ReaderSummary.document_id == document.id)
    ).all()
    quotes: list[str] = []
    for s in summaries:
        for c in s.citations or []:
            cit: dict[str, Any] = c
            text = str(cit.get("quoted_text", "")).strip()
            page = cit.get("page_number")
            if text:
                quotes.append(f"- p.{page} — “{text}”")
    if quotes:
        lines += ["## Cited quotes", "", *quotes, ""]

    return "\n".join(lines).rstrip() + "\n"
