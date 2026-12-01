"""A deterministic Think engine for tests and offline dev."""

from radar.llm.base import Passage
from radar.think.base import (
    DIFFICULTIES,
    Move,
    Quiz,
    QuizQuestion,
    ThinkEngine,
    ThinkStep,
    WhatIf,
)

# Keyword → move, so tests can deterministically trigger a tag with quoted words.
_MOVE_CUES: list[tuple[tuple[str, ...], str]] = [
    (("because", "evidence", "shows", "page"), "used_evidence"),
    (("assum",), "spotted_assumption"),
    (("alternativ", "counter", "what if"), "considered_alternative"),
    (("therefore", "leads to", "would then"), "traced_consequence"),
    (("similar", "reminds", "connects"), "made_connection"),
    (("changed my mind", "i was wrong", "you're right"), "changed_mind"),
]


def _tag_moves(text: str) -> list[Move]:
    low = text.lower()
    snippet = " ".join(text.split())[:60]
    return [Move(m, snippet) for cues, m in _MOVE_CUES if any(c in low for c in cues)]


class FakeThinkEngine(ThinkEngine):
    def __init__(self) -> None:
        self.model_name = "fake-think"

    def tag_moves(self, reader_text: str, passages: list[Passage]) -> list[Move]:
        return _tag_moves(reader_text)

    def what_if(self, passages: list[Passage], extra: str = "") -> WhatIf:
        return WhatIf(
            assumption="the main claim holds in general",
            question="What if it only held in a narrow case — what would follow?",
        )

    def respond_what_if(self, passages: list[Passage], question: str, prediction: str) -> ThinkStep:
        page = passages[0].page_number if passages else 1
        moves = _tag_moves(prediction)
        return ThinkStep(
            reply=f"Here is what the document supports regarding: {question[:40]}",
            pages=[page],
            moves=moves,
            suggestion=None if moves else "Try pointing to evidence in the text.",
            done=True,
        )

    def push_back_open(self, passages: list[Passage], extra: str = "") -> str:
        return "Is the central claim actually supported by the evidence given?"

    def respond_push_back(
        self,
        passages: list[Passage],
        transcript: list[dict[str, str]],
        user_text: str,
        stance: str | None,
        round_: int,
    ) -> ThinkStep:
        page = passages[0].page_number if passages else 1
        moves = _tag_moves(user_text)
        done = round_ >= 3
        return ThinkStep(
            reply="Fair point — but consider the counter-evidence."
            if not done
            else "Good exchange.",
            pages=[page],
            moves=moves,
            suggestion=None if moves else "Try naming an assumption behind the claim.",
            done=done,
            strongest=(user_text[:60] if done else None),
            weakest=("you didn't weigh the counter-case" if done else None),
        )

    def quiz(self, passages: list[Passage], extra: str = "") -> Quiz:
        page = passages[0].page_number if passages else 1
        questions = [
            QuizQuestion(
                prompt=f"Quiz question {i + 1}?",
                options=["A", "B", "C", "D"],
                answer_index=i % 4,
                explanation=f"Because of the text on page {page}.",
                page=page,
                difficulty=DIFFICULTIES[i % len(DIFFICULTIES)],
            )
            for i in range(5)
        ]
        return Quiz(questions=questions)
