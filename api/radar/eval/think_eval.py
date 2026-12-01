"""Think evals (M6): are the active-reading modes grounded and honest?

Two harnesses, both opt-in (run with real Claude via ``radar think-eval``; CI
exercises the *runners* with the fake engine, like the other evals):

- **Move-tag eval** — the centerpiece. 15 golden cases pair a reader's words with
  the thinking moves those words honestly earn (``[]`` when they earn none, e.g.
  flattery). We check the engine tags exactly those moves, quotes the reader for
  each, and never invents one. Reported as precision / recall / F1 over
  (case, move) pairs plus an exact-set-match count. Benchmark: F1 ≥ 0.80 and
  every tagged move carries a quote.

- **Mode eval** — 10 cases per mode. *quiz*: 5 well-formed questions, each
  explanation citing a page that really exists (grounding). *what_if*: a non-empty
  assumption + question, and a reply whose evidence pages are real. *push_back*:
  an opener, and a wrap-up that names the argument's strongest and weakest points.
  Benchmark: ≥ 90% of cases pass their mode's checks.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from radar.db.models import Document, Page
from radar.llm.base import Passage
from radar.think.base import MOVES, ThinkEngine
from radar.think.service import _passages

_EVALS_DIR = Path(__file__).resolve().parents[2] / "evals"
DEFAULT_MOVES_PATH = _EVALS_DIR / "think_moves.yaml"
DEFAULT_CASES_PATH = _EVALS_DIR / "think_cases.yaml"


# ---------------------------------------------------------------------------
# Move-tag eval
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class MoveCase:
    id: str
    text: str  # the reader's own words
    expect: frozenset[str]  # the moves those words honestly earn (may be empty)


@dataclass(frozen=True)
class MoveResult:
    case: MoveCase
    tagged: frozenset[str]
    all_quoted: bool  # every tagged move carried a non-empty quote

    @property
    def true_positive(self) -> int:
        return len(self.case.expect & self.tagged)

    @property
    def false_positive(self) -> int:
        return len(self.tagged - self.case.expect)

    @property
    def false_negative(self) -> int:
        return len(self.case.expect - self.tagged)

    @property
    def exact(self) -> bool:
        return self.tagged == self.case.expect and self.all_quoted


@dataclass(frozen=True)
class MoveEvalReport:
    rows: list[MoveResult]

    @property
    def tp(self) -> int:
        return sum(r.true_positive for r in self.rows)

    @property
    def fp(self) -> int:
        return sum(r.false_positive for r in self.rows)

    @property
    def fn(self) -> int:
        return sum(r.false_negative for r in self.rows)

    @property
    def precision(self) -> float:
        denom = self.tp + self.fp
        return self.tp / denom if denom else 1.0

    @property
    def recall(self) -> float:
        denom = self.tp + self.fn
        return self.tp / denom if denom else 1.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if (p + r) else 0.0

    @property
    def exact_matches(self) -> int:
        return sum(1 for r in self.rows if r.exact)

    @property
    def all_quoted(self) -> bool:
        return all(r.all_quoted for r in self.rows)


def load_move_cases(path: Path | None = None) -> tuple[list[Passage], list[MoveCase]]:
    raw: Any = yaml.safe_load((path or DEFAULT_MOVES_PATH).read_text())
    passages = [
        Passage(chunk_id=0, page_number=int(p["page"]), text=str(p["text"]))
        for p in raw.get("passages", [])
    ]
    cases = [
        MoveCase(
            id=str(c["id"]),
            text=str(c["text"]),
            expect=frozenset(str(m) for m in c.get("expect", [])),
        )
        for c in raw.get("cases", [])
    ]
    return passages, cases


def run_move_eval(
    engine: ThinkEngine, passages: list[Passage], cases: list[MoveCase]
) -> MoveEvalReport:
    rows: list[MoveResult] = []
    for case in cases:
        moves = engine.tag_moves(case.text, passages)
        tagged = frozenset(m.move for m in moves if m.move in MOVES)
        all_quoted = all(m.quote.strip() for m in moves)
        rows.append(MoveResult(case=case, tagged=tagged, all_quoted=all_quoted))
    return MoveEvalReport(rows=rows)


def format_move_report(report: MoveEvalReport) -> str:
    lines = [f"{'id':<6} {'ok':<4} expected → tagged"]
    lines.append("-" * 72)
    for r in report.rows:
        mark = "✓" if r.exact else "✗"
        exp = ", ".join(sorted(r.case.expect)) or "(none)"
        got = ", ".join(sorted(r.tagged)) or "(none)"
        lines.append(f"{r.case.id:<6} {mark:<4} {exp}  →  {got}")
    lines.append("-" * 72)
    lines.append(
        f"precision {report.precision:.0%}  recall {report.recall:.0%}  "
        f"F1 {report.f1:.2f}   exact {report.exact_matches}/{len(report.rows)}   "
        f"all-quoted {'yes' if report.all_quoted else 'NO'}"
    )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Mode eval (quiz / what_if / push_back)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ThinkCase:
    id: str
    mode: str  # quiz | what_if | push_back
    doc: str  # matched against document titles
    responses: list[str] = field(default_factory=list)  # reader turns (what_if/push_back)


@dataclass(frozen=True)
class ThinkResult:
    case: ThinkCase
    passed: bool
    detail: str  # one-line reason, for the report

    @property
    def found_doc(self) -> bool:
        return not self.detail.startswith("doc not found")


@dataclass(frozen=True)
class ThinkEvalReport:
    rows: list[ThinkResult]

    def by_mode(self, mode: str) -> list[ThinkResult]:
        return [r for r in self.rows if r.case.mode == mode]

    @property
    def passed(self) -> int:
        return sum(1 for r in self.rows if r.passed)

    @property
    def pass_rate(self) -> float:
        return self.passed / len(self.rows) if self.rows else 0.0


def load_think_cases(path: Path | None = None) -> list[ThinkCase]:
    raw: Any = yaml.safe_load((path or DEFAULT_CASES_PATH).read_text())
    cases: list[ThinkCase] = []
    for mode in ("quiz", "what_if", "push_back"):
        for c in raw.get(mode, []):
            cases.append(
                ThinkCase(
                    id=str(c["id"]),
                    mode=mode,
                    doc=str(c["doc"]),
                    responses=[str(x) for x in c.get("responses", [])],
                )
            )
    return cases


def _resolve_document(session: Session, doc: str) -> Document | None:
    stmt = select(Document).where(Document.title.ilike(f"%{doc}%")).order_by(Document.id.desc())
    return session.scalars(stmt).first()


def _real_pages(session: Session, document_id: int) -> set[int]:
    rows = session.scalars(select(Page.page_number).where(Page.document_id == document_id)).all()
    return set(rows)


def _check_quiz(engine: ThinkEngine, passages: list[Passage], pages: set[int]) -> tuple[bool, str]:
    quiz = engine.quiz(passages)
    qs = quiz.questions
    if len(qs) != 5:
        return False, f"{len(qs)} questions (want 5)"
    for q in qs:
        if len(q.options) < 2 or not (0 <= q.answer_index < len(q.options)):
            return False, "malformed options/answer_index"
        if not q.explanation.strip():
            return False, "empty explanation"
    grounded = sum(1 for q in qs if q.page in pages)
    if grounded < len(qs):
        return False, f"grounded {grounded}/{len(qs)} (a cited page isn't in the doc)"
    return True, "5 questions, all grounded"


def _check_what_if(
    engine: ThinkEngine, passages: list[Passage], pages: set[int], responses: list[str]
) -> tuple[bool, str]:
    wi = engine.what_if(passages)
    if not wi.assumption.strip() or not wi.question.strip():
        return False, "empty assumption/question"
    reply = responses[0] if responses else "I think page 1's claim still holds."
    step = engine.respond_what_if(passages, wi.question, reply)
    stray = [p for p in step.pages if p not in pages]
    if stray:
        return False, f"reply cites non-existent page(s) {stray}"
    return True, "opener + grounded reply"


def _check_push_back(
    engine: ThinkEngine, passages: list[Passage], responses: list[str]
) -> tuple[bool, str]:
    opener = engine.push_back_open(passages)
    if not opener.strip():
        return False, "empty opener"
    turns = responses or ["I hold my view.", "Still, the data supports it.", "Fine, final word."]
    transcript: list[dict[str, str]] = [{"role": "assistant", "text": opener}]
    step = None
    for i, text in enumerate(turns, start=1):
        step = engine.respond_push_back(passages, transcript, text, None, i)
        transcript.append({"role": "user", "text": text})
        transcript.append({"role": "assistant", "text": step.reply})
        if step.done:
            break
    if step is None or not step.done:
        return False, "never wrapped up"
    if not step.strongest or not step.weakest:
        return False, "wrap-up missing strongest/weakest"
    return True, "opener + wrap-up with strongest/weakest"


def run_think_eval(
    session: Session, engine: ThinkEngine, cases: list[ThinkCase]
) -> ThinkEvalReport:
    rows: list[ThinkResult] = []
    for case in cases:
        document = _resolve_document(session, case.doc)
        if document is None:
            rows.append(ThinkResult(case, passed=False, detail=f"doc not found: {case.doc!r}"))
            continue
        passages = _passages(session, document.id)
        pages = _real_pages(session, document.id)
        if case.mode == "quiz":
            ok, detail = _check_quiz(engine, passages, pages)
        elif case.mode == "what_if":
            ok, detail = _check_what_if(engine, passages, pages, case.responses)
        else:
            ok, detail = _check_push_back(engine, passages, case.responses)
        rows.append(ThinkResult(case, passed=ok, detail=detail))
    return ThinkEvalReport(rows=rows)


def format_think_report(report: ThinkEvalReport) -> str:
    lines = [f"{'id':<8} {'mode':<10} {'ok':<4} detail"]
    lines.append("-" * 72)
    for r in report.rows:
        mark = "✓" if r.passed else "✗"
        lines.append(f"{r.case.id:<8} {r.case.mode:<10} {mark:<4} {r.detail}")
    lines.append("-" * 72)
    for mode in ("quiz", "what_if", "push_back"):
        rows = report.by_mode(mode)
        if rows:
            ok = sum(1 for r in rows if r.passed)
            lines.append(f"{mode:<10} {ok}/{len(rows)}")
    lines.append(f"overall {report.passed}/{len(report.rows)} ({report.pass_rate:.0%})")
    return "\n".join(lines)
