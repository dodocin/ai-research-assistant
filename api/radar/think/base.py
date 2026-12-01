"""Think modes (M6): active-reading exchanges grounded in a document.

C1 covers quiz; what_if and push_back land in C3. The contract across all modes:
Claude asks, the reader thinks — the engine never reveals an answer the reader
hasn't asked to see.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from radar.llm.base import Passage

# Difficulty mix the quiz should span.
DIFFICULTIES = ("recall", "understanding", "application")


@dataclass(frozen=True)
class QuizQuestion:
    prompt: str
    options: list[str]
    answer_index: int  # kept server-side until the reader answers
    explanation: str  # cited explanation, revealed after answering
    page: int | None  # the page that supports it
    difficulty: str


@dataclass(frozen=True)
class Quiz:
    questions: list[QuizQuestion]


class ThinkEngine(ABC):
    model_name: str

    @abstractmethod
    def quiz(self, passages: list[Passage]) -> Quiz:
        """Generate grounded quiz questions with answer keys and cited explanations."""
