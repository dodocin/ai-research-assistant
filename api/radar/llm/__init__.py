"""Grounded chat: answer a question only from retrieved passages, with citations."""

from functools import lru_cache

from radar.config import settings
from radar.llm.base import ChatModel, Citation, GroundedAnswer, Passage, Usage

__all__ = [
    "ChatModel",
    "Citation",
    "GroundedAnswer",
    "Passage",
    "Usage",
    "get_chat_model",
]


@lru_cache(maxsize=1)
def get_chat_model() -> ChatModel:
    """Build the configured chat model once per process.

    Requires ``ANTHROPIC_API_KEY`` (in the git-ignored ``.env``). Used as a
    FastAPI dependency, so tests can override it with the fake model.
    """
    if not settings.anthropic_api_key:
        raise RuntimeError(
            "ANTHROPIC_API_KEY is not set. Add it to api/.env (see .env.example) "
            "to use grounded chat."
        )
    from radar.llm.anthropic_client import AnthropicChatModel

    return AnthropicChatModel(
        api_key=settings.anthropic_api_key,
        model_name=settings.chat_model,
        max_tokens=settings.chat_max_tokens,
    )
