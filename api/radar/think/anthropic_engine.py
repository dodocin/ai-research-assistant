"""The real Think engine: Claude generates grounded quizzes (and later modes)."""

import json
from typing import Any

from radar.llm.base import Passage
from radar.think.base import DIFFICULTIES, Quiz, QuizQuestion, ThinkEngine

QUIZ_SYSTEM = (
    "You write a quiz that tests whether a reader understood a document, using "
    "ONLY the provided passages. Write exactly 5 multiple-choice questions, each "
    "with 4 options and exactly one correct answer. Span difficulties: some "
    "recall, some understanding, some application. For each question give a short "
    "explanation grounded in the passages and the page number it comes from. "
    'Reply with ONLY JSON: {"questions": [{"prompt": str, "options": [str, str, '
    'str, str], "answer_index": int, "explanation": str, "page": int, '
    '"difficulty": "recall"|"understanding"|"application"}]}'
)


def _passages_text(passages: list[Passage]) -> str:
    return "\n\n".join(f"[page {p.page_number}]\n{p.text}" for p in passages)


def _parse_json(raw: str) -> dict[str, Any]:
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end == -1:
        return {}
    try:
        data: Any = json.loads(raw[start : end + 1])
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}


class AnthropicThinkEngine(ThinkEngine):
    def __init__(
        self, api_key: str, model_name: str = "claude-opus-5-5", *, max_tokens: int = 2000
    ):
        import anthropic

        self._client = anthropic.Anthropic(api_key=api_key)
        self.model_name = model_name
        self._max_tokens = max_tokens

    def quiz(self, passages: list[Passage]) -> Quiz:
        kwargs: dict[str, Any] = {
            "model": self.model_name,
            "max_tokens": self._max_tokens,
            "system": QUIZ_SYSTEM,
            "output_config": {"effort": "medium"},
            "messages": [{"role": "user", "content": _passages_text(passages)}],
        }
        response = self._client.messages.create(**kwargs)
        raw = "".join(b.text for b in response.content if b.type == "text")
        data = _parse_json(raw)

        questions: list[QuizQuestion] = []
        for q in data.get("questions", [])[:5]:
            options = [str(o) for o in q.get("options", [])][:4]
            if len(options) != 4:
                continue
            idx = int(q.get("answer_index", 0))
            difficulty = q.get("difficulty")
            questions.append(
                QuizQuestion(
                    prompt=str(q.get("prompt", "")),
                    options=options,
                    answer_index=idx if 0 <= idx < 4 else 0,
                    explanation=str(q.get("explanation", "")),
                    page=int(q["page"]) if str(q.get("page", "")).isdigit() else None,
                    difficulty=difficulty if difficulty in DIFFICULTIES else "understanding",
                )
            )
        return Quiz(questions=questions)
