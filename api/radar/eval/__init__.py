"""Evaluation harnesses. M2 ships the search eval (recall@k over a golden set)."""

from radar.eval.search_eval import (
    EvalReport,
    Question,
    QuestionResult,
    format_report,
    load_questions,
    run_search_eval,
)

__all__ = [
    "EvalReport",
    "Question",
    "QuestionResult",
    "format_report",
    "load_questions",
    "run_search_eval",
]
