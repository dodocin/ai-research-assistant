"""The grounded-chat interface and its data types.

A ``ChatModel`` takes a question plus the passages retrieved for it, and returns
an answer that is grounded in those passages: every claim is backed by a cited
span that appears verbatim in one of them, and if the answer isn't in the
passages at all, the model declines instead of guessing.

Coding to this interface (not to Anthropic's SDK directly) means the chat
endpoint, the eval, and the tests all run against whatever implementation we
inject — the real Claude client, or a deterministic fake.
"""

from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass

# What the model must say, exactly, when the passages don't contain the answer.
# A fixed sentence makes "did it decline?" a reliable check for the eval.
DECLINE_TEXT = "I can't answer that from this document."


@dataclass(frozen=True)
class Passage:
    """One retrieved chunk handed to the model as grounding context."""

    chunk_id: int
    page_number: int
    text: str


@dataclass(frozen=True)
class Citation:
    """A span the model quoted, traced back to its page and chunk."""

    page_number: int
    chunk_id: int
    quoted_text: str


@dataclass(frozen=True)
class Usage:
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True)
class GroundedAnswer:
    text: str
    citations: list[Citation]
    usage: Usage
    cost_usd: float
    latency_ms: int
    model_name: str
    declined: bool  # True when the model said the answer isn't in the passages


@dataclass(frozen=True)
class TextDelta:
    """A chunk of answer text, streamed as the model produces it."""

    text: str


@dataclass(frozen=True)
class AnswerComplete:
    """The final event of a stream: the full grounded answer (citations, cost…)."""

    answer: GroundedAnswer


StreamEvent = TextDelta | AnswerComplete


class ChatModel(ABC):
    """Answers a question strictly from the passages it is given."""

    model_name: str

    @abstractmethod
    def answer(self, question: str, passages: list[Passage]) -> GroundedAnswer:
        """Return a grounded answer with citations, token usage, cost and latency."""

    @abstractmethod
    def answer_stream(self, question: str, passages: list[Passage]) -> Iterator[StreamEvent]:
        """Stream the answer: ``TextDelta``s as text arrives, then one ``AnswerComplete``."""

    @abstractmethod
    def summarize(self, focus: str, passages: list[Passage]) -> GroundedAnswer:
        """Summarize the passages through a reader lens (``focus``), with citations."""

    @abstractmethod
    def draft_from_reflection(self, reflection: str) -> str:
        """Lightly polish the reader's reflection into a short draft (their words)."""
