"""Think modes (M6): quiz now; what_if and push_back in C3."""

from functools import lru_cache

from radar.config import settings
from radar.think.base import Quiz, QuizQuestion, ThinkEngine
from radar.think.service import (
    create_pushback,
    create_quiz,
    create_whatif,
    get_think_setup,
    grade_quiz,
    respond,
    set_think_setup,
)

__all__ = [
    "Quiz",
    "QuizQuestion",
    "ThinkEngine",
    "create_pushback",
    "create_quiz",
    "create_whatif",
    "get_think_engine",
    "get_think_setup",
    "grade_quiz",
    "respond",
    "set_think_setup",
]


@lru_cache(maxsize=1)
def get_think_engine() -> ThinkEngine:
    """The configured Think engine (Claude). Requires ANTHROPIC_API_KEY."""
    if not settings.anthropic_api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set; Think modes need it.")
    from radar.think.anthropic_engine import AnthropicThinkEngine

    return AnthropicThinkEngine(
        api_key=settings.anthropic_api_key,
        model_name=settings.think_model,
        max_tokens=settings.think_max_tokens,
    )
