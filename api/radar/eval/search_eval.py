"""Search eval: does retrieval put the right page near the top?

The M2 checkpoint is a number, not a vibe: for a hand-written set of questions —
each tagged with the page that truly answers it — the right page must appear in
the top ``k`` results. This module loads that golden set, runs real search, and
reports recall@k.

Running the *same* set through a different embedder later (e.g. Gemini) is how
you compare models on quality — the comparison the plan calls for around M7.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from radar.db.models import Document
from radar.embed.base import Embedder
from radar.index.service import ensure_document_indexed
from radar.search.service import search_document

# ``api/evals/search_questions.yaml`` — two levels up from this file's package.
DEFAULT_QUESTIONS_PATH = Path(__file__).resolve().parents[2] / "evals" / "search_questions.yaml"


@dataclass(frozen=True)
class Question:
    id: str
    doc: str  # matched against a document's title (case-insensitive substring)
    question: str
    answer_pages: list[int]


@dataclass(frozen=True)
class QuestionResult:
    question: Question
    document_id: int | None
    found_pages: list[int]
    best_rank: int | None  # 1-based rank of the first correct page, if any

    @property
    def hit(self) -> bool:
        return self.best_rank is not None


@dataclass(frozen=True)
class EvalReport:
    results: list[QuestionResult]
    k: int

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def passed(self) -> int:
        return sum(1 for r in self.results if r.hit)

    @property
    def recall_at_k(self) -> float:
        return self.passed / self.total if self.total else 0.0


def load_questions(path: Path | None = None) -> list[Question]:
    """Load and validate the golden question set from YAML."""
    path = path or DEFAULT_QUESTIONS_PATH
    raw: Any = yaml.safe_load(path.read_text())
    items = raw.get("questions", []) if isinstance(raw, dict) else []
    questions: list[Question] = []
    for item in items:
        questions.append(
            Question(
                id=str(item["id"]),
                doc=str(item["doc"]),
                question=str(item["question"]),
                answer_pages=[int(p) for p in item["answer_pages"]],
            )
        )
    return questions


def _resolve_document_id(session: Session, doc: str) -> int | None:
    stmt = select(Document.id).where(Document.title.ilike(f"%{doc}%")).order_by(Document.id.desc())
    return session.scalars(stmt).first()


def run_search_eval(
    session: Session,
    embedder: Embedder,
    questions: list[Question],
    *,
    k: int = 5,
) -> EvalReport:
    """Index each referenced document (if needed), run search, score recall@k."""
    results: list[QuestionResult] = []
    indexed: set[int] = set()

    for question in questions:
        document_id = _resolve_document_id(session, question.doc)
        if document_id is None:
            results.append(QuestionResult(question, None, [], None))
            continue

        if document_id not in indexed:
            document = session.get(Document, document_id)
            if document is not None:
                ensure_document_indexed(session, document, embedder)
            indexed.add(document_id)

        hits = search_document(session, document_id, question.question, embedder, k=k)
        found_pages = [h.page_number for h in hits]
        best_rank = next(
            (
                rank
                for rank, page in enumerate(found_pages, start=1)
                if page in question.answer_pages
            ),
            None,
        )
        results.append(QuestionResult(question, document_id, found_pages, best_rank))

    return EvalReport(results=results, k=k)


def format_report(report: EvalReport) -> str:
    """Render the eval as a readable table plus a pass/fail summary line."""
    lines = [f"{'id':<10} {'hit':<5} {'rank':<5} {'pages found':<22} question"]
    lines.append("-" * 80)
    for r in report.results:
        mark = "✓" if r.hit else "✗"
        rank = str(r.best_rank) if r.best_rank else "-"
        pages = ",".join(str(p) for p in r.found_pages) or "(no document)"
        lines.append(
            f"{r.question.id:<10} {mark:<5} {rank:<5} {pages:<22} {r.question.question[:34]}"
        )
    lines.append("-" * 80)
    lines.append(
        f"recall@{report.k}: {report.passed}/{report.total} "
        f"({report.recall_at_k:.0%}) — right page in top {report.k}"
    )
    return "\n".join(lines)
