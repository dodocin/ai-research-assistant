"""Tagging & summaries (M5): a cheap model labels each document for filtering."""

from functools import lru_cache

from radar.config import settings
from radar.tag.base import Tagger, Tagging
from radar.tag.service import tag_document

__all__ = ["Tagger", "Tagging", "get_tagger", "tag_document"]


@lru_cache(maxsize=1)
def get_tagger() -> Tagger:
    """Build the configured tagger once per process (requires ANTHROPIC_API_KEY)."""
    if not settings.anthropic_api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set; cannot tag documents.")
    from radar.tag.anthropic_tagger import AnthropicTagger

    return AnthropicTagger(
        api_key=settings.anthropic_api_key,
        model_name=settings.tag_model,
        max_tokens=settings.tag_max_tokens,
    )
