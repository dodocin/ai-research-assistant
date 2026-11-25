"""The tagging interface: a short summary + topic tags for a document.

Coding to this interface (not to a specific model) keeps the cheap bulk tagging
swappable, and lets tests use a deterministic fake instead of a live model.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class Tagging:
    summary: str
    tags: list[str]


class Tagger(ABC):
    model_name: str

    @abstractmethod
    def tag(self, title: str, text: str) -> Tagging:
        """Summarise a document and assign a few topic tags."""
