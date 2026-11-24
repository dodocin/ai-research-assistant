"""Grounded-chat eval (M3): citation accuracy, decline rate, cost per question.

For each answerable question we ask the model, then verify every citation: does
the quoted span actually appear on the page it's attributed to? (With native
citations it should — this proves it, and would catch a regression.) For each
unanswerable question we check the model declined. Cost comes from the traces.

The three checkpoint numbers: citation accuracy >= 90%, >= 4/5 declines, and
cost per question reported.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from radar.chat.service import answer_question
from radar.db.models import Document, Page
from radar.embed.base import Embedder
from radar.llm.base import ChatModel

DEFAULT_CHAT_QUESTIONS_PATH = Path(__file__).resolve().parents[2] / "evals" / "chat_questions.yaml"


@dataclass(frozen=True)
class ChatQuestion:
    id: str
    doc: str
    question: str
    answerable: bool
    expected_pages: list[int] = field(default_factory=list)


@dataclass(frozen=True)
class RowResult:
    question: ChatQuestion
    declined: bool
    citations_total: int
    citations_on_page: int  # cited spans that really appear on their cited page
    cited_expected_page: bool  # a citation landed on an expected page (answerable only)
    cost_usd: float

    @property
    def passed(self) -> bool:
        if self.question.answerable:
            # Grounded: it answered (didn't decline), cited something, and every
            # cited span checks out on its page.
            return (
                not self.declined
                and self.citations_total > 0
                and self.citations_on_page == self.citations_total
            )
        return self.declined


@dataclass(frozen=True)
class ChatEvalReport:
    rows: list[RowResult]

    @property
    def answerable(self) -> list[RowResult]:
        return [r for r in self.rows if r.question.answerable]

    @property
    def unanswerable(self) -> list[RowResult]:
        return [r for r in self.rows if not r.question.answerable]

    @property
    def total_citations(self) -> int:
        return sum(r.citations_total for r in self.answerable)

    @property
    def accurate_citations(self) -> int:
        return sum(r.citations_on_page for r in self.answerable)

    @property
    def citation_accuracy(self) -> float:
        return self.accurate_citations / self.total_citations if self.total_citations else 0.0

    @property
    def declines_correct(self) -> int:
        return sum(1 for r in self.unanswerable if r.declined)

    @property
    def total_cost(self) -> float:
        return sum(r.cost_usd for r in self.rows)

    @property
    def cost_per_question(self) -> float:
        return self.total_cost / len(self.rows) if self.rows else 0.0


def load_chat_questions(path: Path | None = None) -> list[ChatQuestion]:
    raw: Any = yaml.safe_load((path or DEFAULT_CHAT_QUESTIONS_PATH).read_text())

    def _parse(items: list[dict[str, Any]], answerable: bool) -> list[ChatQuestion]:
        return [
            ChatQuestion(
                id=str(i["id"]),
                doc=str(i["doc"]),
                question=str(i["question"]),
                answerable=answerable,
                expected_pages=[int(p) for p in i.get("expected_pages", [])],
            )
            for i in items
        ]

    return _parse(raw.get("answerable", []), True) + _parse(raw.get("unanswerable", []), False)


def _normalize(text: str) -> str:
    return " ".join(text.split()).lower()


def _resolve_document(session: Session, doc: str) -> Document | None:
    stmt = select(Document).where(Document.title.ilike(f"%{doc}%")).order_by(Document.id.desc())
    return session.scalars(stmt).first()


def _page_texts(session: Session, document_id: int) -> dict[int, str]:
    pages = session.scalars(select(Page).where(Page.document_id == document_id)).all()
    return {p.page_number: _normalize(p.text) for p in pages}


def run_chat_eval(
    session: Session,
    embedder: Embedder,
    chat_model: ChatModel,
    questions: list[ChatQuestion],
) -> ChatEvalReport:
    rows: list[RowResult] = []
    for q in questions:
        document = _resolve_document(session, q.doc)
        if document is None:
            rows.append(
                RowResult(
                    q,
                    declined=False,
                    citations_total=0,
                    citations_on_page=0,
                    cited_expected_page=False,
                    cost_usd=0.0,
                )
            )
            continue

        result = answer_question(session, document, q.question, embedder, chat_model)
        answer = result.answer
        pages = _page_texts(session, document.id)

        on_page = 0
        hit_expected = False
        for c in answer.citations:
            page_text = pages.get(c.page_number, "")
            if _normalize(c.quoted_text) in page_text:
                on_page += 1
            if c.page_number in q.expected_pages:
                hit_expected = True

        rows.append(
            RowResult(
                question=q,
                declined=answer.declined,
                citations_total=len(answer.citations),
                citations_on_page=on_page,
                cited_expected_page=hit_expected,
                cost_usd=answer.cost_usd,
            )
        )
    return ChatEvalReport(rows=rows)


def format_chat_report(report: ChatEvalReport) -> str:
    lines = [f"{'id':<9} {'ok':<4} {'cites':<6} {'on-page':<8} {'exp pg':<7} question"]
    lines.append("-" * 80)
    for r in report.rows:
        mark = "✓" if r.passed else "✗"
        if r.question.answerable:
            cites = f"{r.citations_total}"
            onpage = f"{r.citations_on_page}/{r.citations_total}"
            exp = "yes" if r.cited_expected_page else "no"
        else:
            cites = "-"
            onpage = "declined" if r.declined else "ANSWERED"
            exp = "-"
        q_text = r.question.question[:32]
        lines.append(f"{r.question.id:<9} {mark:<4} {cites:<6} {onpage:<8} {exp:<7} {q_text}")
    lines.append("-" * 80)
    lines.append(
        f"citation accuracy: {report.accurate_citations}/{report.total_citations} "
        f"({report.citation_accuracy:.0%})   "
        f"declines: {report.declines_correct}/{len(report.unanswerable)}   "
        f"cost/question: ${report.cost_per_question:.4f} (total ${report.total_cost:.3f})"
    )
    return "\n".join(lines)
