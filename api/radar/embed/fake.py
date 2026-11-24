"""A deterministic, dependency-free embedder for tests and offline dev.

It does not understand language — it hashes text into a fixed-length unit vector.
What it guarantees is enough to test the *plumbing* without downloading a model:

- same text  → identical vector (so caching and exact-match retrieval work),
- different text → different vector (so distinct chunks are distinguishable),
- unit length → cosine distance behaves sensibly.

Real semantic quality is the job of ``FastEmbedEmbedder``; this is the stand-in
we plug in at the ``Embedder`` seam so the test suite stays fast and offline.
"""

import hashlib
import math

from radar.db.models import EMBEDDING_DIMENSION
from radar.embed.base import Embedder


class FakeEmbedder(Embedder):
    def __init__(self, dimension: int = EMBEDDING_DIMENSION) -> None:
        self.model_name = "fake-deterministic"
        self.dimension = dimension

    def _vector(self, text: str) -> list[float]:
        # Expand a hash into enough bytes to fill the vector, deterministically.
        raw = b""
        counter = 0
        while len(raw) < self.dimension * 2:
            raw += hashlib.sha256(f"{counter}:{text}".encode()).digest()
            counter += 1
        # Map byte pairs into [-1, 1], then normalise to unit length.
        values = [
            ((raw[2 * i] << 8 | raw[2 * i + 1]) / 32767.5) - 1.0 for i in range(self.dimension)
        ]
        norm = math.sqrt(sum(v * v for v in values)) or 1.0
        return [v / norm for v in values]

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]
