"""A deterministic Think engine for tests and offline dev."""

from radar.llm.base import Passage
from radar.think.base import DIFFICULTIES, Quiz, QuizQuestion, ThinkEngine


class FakeThinkEngine(ThinkEngine):
    def __init__(self) -> None:
        self.model_name = "fake-think"

    def quiz(self, passages: list[Passage]) -> Quiz:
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
