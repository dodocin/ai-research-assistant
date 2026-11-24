"""The ``Embedder`` interface.

Everything that turns text into vectors implements this. Coding to the interface
(not a concrete model) is what lets us swap the local model for a hosted one
later by changing a single line of config — the rest of the app never notices.

Two important invariants, because vectors from different models are not
comparable and must never be mixed in the same index:

- ``model_name`` identifies which model produced a vector.
- ``dimension`` is how many numbers each vector has (bge-small: 384).

Both are stored next to every chunk, so switching models is a clean re-embed
rather than guesswork.
"""

from abc import ABC, abstractmethod


class Embedder(ABC):
    """Turns text into fixed-length vectors that encode meaning."""

    #: Identifier of the underlying model, e.g. ``"BAAI/bge-small-en-v1.5"``.
    model_name: str
    #: Number of components in each vector (must match the DB vector column).
    dimension: int

    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts. Order of results matches order of inputs."""

    def embed_query(self, text: str) -> list[float]:
        """Embed a single search query. A thin convenience over ``embed_texts``."""
        return self.embed_texts([text])[0]
