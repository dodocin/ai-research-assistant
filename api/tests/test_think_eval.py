"""The Think eval runners (M6), exercised with the fake engine.

These prove the *runners* account correctly — precision/recall for move-tagging,
and per-mode grounding/structure checks. The real-model run is `radar think-eval`.
"""

from collections.abc import Callable

from sqlalchemy.orm import Session

from radar.eval.think_eval import (
    MoveCase,
    ThinkCase,
    run_move_eval,
    run_think_eval,
)
from radar.ingest.service import ingest_pdf
from radar.llm.base import Passage
from radar.think.fake import FakeThinkEngine


def test_move_eval_scores_precision_recall_and_exact() -> None:
    passages = [Passage(chunk_id=0, page_number=1, text="some grounding text")]
    cases = [
        MoveCase("c1", "Because page 1 shows the result.", frozenset({"used_evidence"})),
        MoveCase("c2", "This assumes the reader agrees.", frozenset({"spotted_assumption"})),
        MoveCase("c3", "Lovely work.", frozenset()),  # earns nothing
        # Wrong on purpose: the words make a connection, not evidence.
        MoveCase("c4", "This reminds me of trees.", frozenset({"used_evidence"})),
    ]
    report = run_move_eval(FakeThinkEngine(), passages, cases)

    # c1, c2 and c3 are exact; c4 is a connection tagged where evidence was wanted.
    assert report.exact_matches == 3
    assert report.tp == 2  # used_evidence, spotted_assumption
    assert report.fp == 1  # made_connection on c4
    assert report.fn == 1  # the missed used_evidence on c4
    assert abs(report.precision - 2 / 3) < 1e-9
    assert abs(report.recall - 2 / 3) < 1e-9
    assert report.all_quoted is True  # every tagged move carried a quote


def test_think_eval_checks_each_mode(
    pg_session: Session, make_pdf: Callable[[list[str]], bytes]
) -> None:
    ingest_pdf(
        pg_session,
        make_pdf(["page one about retrieval", "page two about fine-tuning"]),
        source="retrieval-notes.pdf",
    )

    cases = [
        ThinkCase("q1", "quiz", "retrieval-notes"),
        ThinkCase(
            "w1", "what_if", "retrieval-notes", ["I think page 1 holds, because of the evidence."]
        ),
        ThinkCase(
            "p1",
            "push_back",
            "retrieval-notes",
            ["I hold my view.", "Still, the data supports it.", "Fine, final word."],
        ),
    ]
    report = run_think_eval(pg_session, FakeThinkEngine(), cases)

    assert report.pass_rate == 1.0
    assert {r.case.mode for r in report.rows} == {"quiz", "what_if", "push_back"}
    assert all(r.passed for r in report.rows)


def test_think_eval_flags_missing_document(pg_session: Session) -> None:
    report = run_think_eval(pg_session, FakeThinkEngine(), [ThinkCase("x", "quiz", "no-such-doc")])
    assert report.pass_rate == 0.0
    assert report.rows[0].found_doc is False
