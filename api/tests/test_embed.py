"""The embedder interface, the fake embedder, and the LRU cache's behaviour."""

from radar.db.models import EMBEDDING_DIMENSION
from radar.embed.base import Embedder
from radar.embed.cache import CachingEmbedder
from radar.embed.fake import FakeEmbedder


class CountingEmbedder(Embedder):
    """Wraps the fake embedder but counts how many texts actually get embedded."""

    def __init__(self) -> None:
        self._inner = FakeEmbedder()
        self.model_name = "counting"
        self.dimension = self._inner.dimension
        self.embedded: list[str] = []

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        self.embedded.extend(texts)
        return self._inner.embed_texts(texts)


def test_fake_embedder_is_deterministic_and_unit_length() -> None:
    emb = FakeEmbedder()
    v1 = emb.embed_query("hello world")
    v2 = emb.embed_query("hello world")
    assert v1 == v2  # same text → identical vector
    assert len(v1) == EMBEDDING_DIMENSION
    assert abs(sum(x * x for x in v1) ** 0.5 - 1.0) < 1e-6  # unit length


def test_fake_embedder_distinguishes_different_text() -> None:
    emb = FakeEmbedder()
    assert emb.embed_query("cats") != emb.embed_query("dogs")


def test_cache_embeds_each_distinct_text_only_once() -> None:
    inner = CountingEmbedder()
    cached = CachingEmbedder(inner)

    cached.embed_texts(["a", "b", "a"])
    cached.embed_texts(["a", "c"])

    # "a" embedded once despite three appearances; "b" and "c" once each.
    assert sorted(inner.embedded) == ["a", "b", "c"]
    assert cached.misses == 3
    assert cached.hits == 2


def test_cache_evicts_least_recently_used_when_full() -> None:
    inner = CountingEmbedder()
    cached = CachingEmbedder(inner, maxsize=2)

    cached.embed_texts(["a", "b"])  # cache: a, b
    cached.embed_texts(["a"])  # touch a → order: b (old), a (new)
    cached.embed_texts(["c"])  # inserting c evicts b (least recently used)
    inner.embedded.clear()

    cached.embed_texts(["a", "c"])  # both still cached → no new embedding
    assert inner.embedded == []
    cached.embed_texts(["b"])  # b was evicted → must re-embed
    assert inner.embedded == ["b"]
