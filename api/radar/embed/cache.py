"""An LRU cache in front of any embedder.

Embedding costs time (and, for hosted models, money). The same text often
recurs — a repeated heading, a query you ask twice, overlapping chunk regions.
Caching by ``(model_name, text)`` means we pay for each distinct string once.

LRU = "least recently used": when the cache is full, the entry untouched for the
longest is evicted. An ``OrderedDict`` gives this cheaply — move a key to the end
on every hit, and the oldest key is always at the front.

This is the decorator pattern: ``CachingEmbedder`` *is* an ``Embedder`` and wraps
another ``Embedder``, adding caching without the inner model knowing a thing.
"""

from collections import OrderedDict

from radar.embed.base import Embedder


class CachingEmbedder(Embedder):
    def __init__(self, inner: Embedder, maxsize: int = 4096) -> None:
        self._inner = inner
        self._maxsize = maxsize
        self.model_name = inner.model_name
        self.dimension = inner.dimension
        self._cache: OrderedDict[str, list[float]] = OrderedDict()
        # Simple counters so tests (and later, traces) can see cache behaviour.
        self.hits = 0
        self.misses = 0

    def _get(self, text: str) -> list[float] | None:
        vector = self._cache.get(text)
        if vector is None:
            return None
        self._cache.move_to_end(text)  # mark as most-recently used
        return vector

    def _put(self, text: str, vector: list[float]) -> None:
        self._cache[text] = vector
        self._cache.move_to_end(text)
        while len(self._cache) > self._maxsize:
            self._cache.popitem(last=False)  # evict least-recently used

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        results: list[list[float] | None] = [self._get(t) for t in texts]

        # The misses, de-duplicated: a text repeated in one batch is embedded
        # once, not once per occurrence. "misses" counts embeddings actually
        # performed; "hits" is everything we avoided (cache + in-batch repeats).
        missing = [i for i, vec in enumerate(results) if vec is None]
        unique_texts = list(dict.fromkeys(texts[i] for i in missing))
        self.misses += len(unique_texts)
        self.hits += len(texts) - len(unique_texts)

        if unique_texts:
            fresh = self._inner.embed_texts(unique_texts)
            by_text = dict(zip(unique_texts, fresh, strict=True))
            for text, vector in by_text.items():
                self._put(text, vector)
            for i in missing:
                results[i] = by_text[texts[i]]

        # Every slot is filled now; the filter also satisfies the type-checker.
        return [vec for vec in results if vec is not None]
