"""Think modes (M6): active-reading exchanges grounded in a document.

C1 covers quiz; what_if and push_back land in C3. The contract across all modes:
Claude asks, the reader thinks — the engine never reveals an answer the reader
hasn't asked to see.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from radar.llm.base import Passage

# Difficulty mix the quiz should span.
DIFFICULTIES = ("recall", "understanding", "application")

# The fixed vocabulary of thinking moves (M6). A move is only ever recorded when
# the reader's own words earned it — each tag quotes those words.
MOVES = (
    "used_evidence",
    "spotted_assumption",
    "considered_alternative",
    "traced_consequence",
    "made_connection",
    "changed_mind",
)
MOVE_LABELS = {
    "used_evidence": "used evidence",
    "spotted_assumption": "spotted an assumption",
    "considered_alternative": "considered an alternative",
    "traced_consequence": "traced a consequence",
    "made_connection": "made a connection",
    "changed_mind": "changed their mind for a good reason",
}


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


@dataclass(frozen=True)
class WhatIf:
    assumption: str  # the key assumption the piece rests on
    question: str  # "...changed to X — what follows?" (no answer revealed)


@dataclass(frozen=True)
class Move:
    move: str  # one of MOVES
    quote: str  # the reader's own words that earned it


@dataclass(frozen=True)
class ThinkStep:
    """One engine reply in what_if/push_back, plus the moves it saw."""

    reply: str
    pages: list[int]  # pages the reply's evidence cites
    moves: list[Move] = field(default_factory=list)
    suggestion: str | None = None  # a move to try, when none were made
    done: bool = False
    strongest: str | None = None  # push_back wrap-up
    weakest: str | None = None


class ThinkEngine(ABC):
    model_name: str

    @abstractmethod
    def quiz(self, passages: list[Passage], extra: str = "") -> Quiz:
        """Generate grounded quiz questions with answer keys and cited explanations.

        ``extra`` is the user's editable guidance for this mode (its flavor).
        """

    @abstractmethod
    def what_if(self, passages: list[Passage], extra: str = "") -> WhatIf:
        """Pick a key assumption, change it, and ask what follows (no answer)."""

    @abstractmethod
    def respond_what_if(self, passages: list[Passage], question: str, prediction: str) -> ThinkStep:
        """Respond to the reader's prediction with cited evidence + their moves."""

    @abstractmethod
    def push_back_open(self, passages: list[Passage], extra: str = "") -> str:
        """Open a short debate: a probing question about the argument."""

    @abstractmethod
    def respond_push_back(
        self,
        passages: list[Passage],
        transcript: list[dict[str, str]],
        user_text: str,
        stance: str | None,
        round_: int,
    ) -> ThinkStep:
        """Continue the debate (≤3 rounds); the last round names strongest/weakest."""

    @abstractmethod
    def tag_moves(self, reader_text: str, passages: list[Passage]) -> list[Move]:
        """Tag the reasoning moves a reader's response shows, each with its quote.

        The same judgement the respond_* methods make, isolated so it can be
        evaluated on its own (M6 move-tag eval).
        """
