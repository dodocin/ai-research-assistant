"""Embeddings: turning text into vectors that capture meaning.

The package is organised around one small interface so the model is swappable:

- ``base.Embedder``        — the interface every embedder implements.
- ``cache.CachingEmbedder``— wraps any embedder with an LRU cache so identical
  text is never embedded (or paid for) twice.
- ``local.FastEmbedEmbedder`` — the default: a local ONNX model, no API key.
- ``fake.FakeEmbedder``    — deterministic, dependency-free; for tests and dev.

``get_embedder()`` builds the configured embedder once per process (the real
model is loaded lazily, on first use).
"""

from functools import lru_cache

from radar.config import settings
from radar.embed.base import Embedder
from radar.embed.cache import CachingEmbedder

__all__ = ["Embedder", "CachingEmbedder", "get_embedder"]


def _build_inner() -> Embedder:
    provider = settings.embedding_provider.lower()
    if provider == "local":
        # Imported lazily so tests using the fake embedder never import fastembed.
        from radar.embed.local import FastEmbedEmbedder

        return FastEmbedEmbedder(model_name=settings.embedding_model)
    if provider == "fake":
        from radar.embed.fake import FakeEmbedder

        return FakeEmbedder()
    raise ValueError(f"Unknown embedding_provider: {settings.embedding_provider!r}")


@lru_cache(maxsize=1)
def get_embedder() -> Embedder:
    """Return the process-wide embedder (built once, then reused).

    Wrapped in an LRU cache so repeated text isn't re-embedded. Used as a
    FastAPI dependency, which also lets tests override it with a fake.
    """
    return CachingEmbedder(_build_inner(), maxsize=settings.embedding_cache_size)
