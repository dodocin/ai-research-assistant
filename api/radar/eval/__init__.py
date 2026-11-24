"""Evaluation harnesses.

- M2: search eval (recall@k over a golden set).
- M3: chat eval (citation accuracy, decline rate, cost per question).
"""

from radar.eval.chat_eval import (
    ChatEvalReport,
    ChatQuestion,
    format_chat_report,
    load_chat_questions,
    run_chat_eval,
)
from radar.eval.search_eval import (
    EvalReport,
    Question,
    QuestionResult,
    format_report,
    load_questions,
    run_search_eval,
)

__all__ = [
    "ChatEvalReport",
    "ChatQuestion",
    "EvalReport",
    "Question",
    "QuestionResult",
    "format_chat_report",
    "format_report",
    "load_chat_questions",
    "load_questions",
    "run_chat_eval",
    "run_search_eval",
]
