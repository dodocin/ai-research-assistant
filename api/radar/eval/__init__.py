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
from radar.eval.think_eval import (
    MoveCase,
    MoveEvalReport,
    ThinkCase,
    ThinkEvalReport,
    format_move_report,
    format_think_report,
    load_move_cases,
    load_think_cases,
    run_move_eval,
    run_think_eval,
)

__all__ = [
    "ChatEvalReport",
    "ChatQuestion",
    "EvalReport",
    "MoveCase",
    "MoveEvalReport",
    "Question",
    "QuestionResult",
    "ThinkCase",
    "ThinkEvalReport",
    "format_chat_report",
    "format_move_report",
    "format_report",
    "format_think_report",
    "load_chat_questions",
    "load_move_cases",
    "load_questions",
    "load_think_cases",
    "run_chat_eval",
    "run_move_eval",
    "run_search_eval",
    "run_think_eval",
]
