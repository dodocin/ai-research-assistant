"""The real Think engine: Claude generates grounded quizzes (and later modes)."""

import json
from typing import Any

from radar.llm.base import Passage
from radar.think.base import (
    DIFFICULTIES,
    MOVES,
    Move,
    Quiz,
    QuizQuestion,
    ThinkEngine,
    ThinkStep,
    WhatIf,
)

_MOVE_RULES = (
    "After responding, tag which thinking moves the reader made, choosing ONLY "
    f"from this fixed list: {', '.join(MOVES)}. Each tag MUST quote the reader's "
    "own words that earned it. Tag nothing that isn't genuinely there. No "
    "flattery, no generic praise. If the reader made no move, return an empty "
    "moves list and one short suggestion of a move to try."
)

QUIZ_SYSTEM = (
    "You write a quiz that tests whether a reader understood a document, using "
    "ONLY the provided passages. Write exactly 5 multiple-choice questions, each "
    "with 4 options and exactly one correct answer. Favor meaning, reasoning, and "
    "implications over recalling specific numbers, dates or figures — at most one "
    "pure recall question; prefer 'understanding' (why/how) and 'application' "
    "(apply the idea to a new case) questions that probe intuition about the "
    "argument. For each question give a short explanation grounded in the "
    "passages and the page number it comes from. "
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


def _guidance(extra: str) -> str:
    extra = extra.strip()
    return f" Additional guidance from the reader (follow it): {extra}" if extra else ""


def _moves_from(data: dict[str, Any]) -> list[Move]:
    """Parse tagged moves from a model reply, keeping only valid, quoted ones."""
    return [
        Move(move=m["move"], quote=str(m.get("quote", "")))
        for m in data.get("moves", [])
        if isinstance(m, dict) and m.get("move") in MOVES and str(m.get("quote", "")).strip()
    ]


class AnthropicThinkEngine(ThinkEngine):
    def __init__(
        self, api_key: str, model_name: str = "claude-opus-5-5", *, max_tokens: int = 2000
    ):
        import anthropic

        self._client = anthropic.Anthropic(api_key=api_key)
        self.model_name = model_name
        self._max_tokens = max_tokens

    def _json_call(self, system: str, user: str) -> dict[str, Any]:
        kwargs: dict[str, Any] = {
            "model": self.model_name,
            "max_tokens": self._max_tokens,
            "system": system,
            "output_config": {"effort": "medium"},
            "messages": [{"role": "user", "content": user}],
        }
        response = self._client.messages.create(**kwargs)
        return _parse_json("".join(b.text for b in response.content if b.type == "text"))

    def _step(self, data: dict[str, Any], *, done: bool) -> ThinkStep:
        moves = _moves_from(data)
        pages = [int(p) for p in data.get("pages", []) if str(p).isdigit()]
        return ThinkStep(
            reply=str(data.get("reply", "")),
            pages=pages,
            moves=moves,
            suggestion=(str(data["suggestion"]) if data.get("suggestion") else None),
            done=bool(data.get("done", done)),
            strongest=(str(data["strongest"]) if data.get("strongest") else None),
            weakest=(str(data["weakest"]) if data.get("weakest") else None),
        )

    def tag_moves(self, reader_text: str, passages: list[Passage]) -> list[Move]:
        data = self._json_call(
            "You tag the thinking moves in a reader's response about a document. "
            "Use ONLY the passages to judge whether a claim is actually backed by "
            "evidence. " + _MOVE_RULES + ' Reply with ONLY JSON: {"moves": '
            '[{"move": str, "quote": str}]}.',
            f"Reader's response:\n{reader_text}\n\n" + _passages_text(passages),
        )
        return _moves_from(data)

    def what_if(self, passages: list[Passage], extra: str = "") -> WhatIf:
        data = self._json_call(
            "You run a 'what if' exercise on a document, using ONLY the passages. "
            "Identify one key assumption the piece rests on, change or relax it, and "
            "ask what would follow — as a question for the reader to answer. Do NOT "
            'answer it. Reply with ONLY JSON: {"assumption": str, "question": str}.'
            + _guidance(extra),
            _passages_text(passages),
        )
        return WhatIf(
            assumption=str(data.get("assumption", "")), question=str(data.get("question", ""))
        )

    def respond_what_if(self, passages: list[Passage], question: str, prediction: str) -> ThinkStep:
        data = self._json_call(
            "The reader answered a 'what if' question about the document. Using ONLY "
            "the passages, give the grounded answer with evidence (cite page numbers), "
            "and say what their reasoning got right and what it missed. "
            + _MOVE_RULES
            + ' Reply with ONLY JSON: {"reply": str, "pages": [int], "moves": '
            '[{"move": str, "quote": str}], "suggestion": str|null}.',
            f"Question: {question}\n\nReader's prediction: {prediction}\n\n"
            + _passages_text(passages),
        )
        return self._step(data, done=True)

    def push_back_open(self, passages: list[Passage], extra: str = "") -> str:
        data = self._json_call(
            "You start a short, respectful debate about a document's argument, using "
            "ONLY the passages. Ask ONE probing question about its logic, evidence, or "
            'a hidden assumption. Do not answer it. Reply with ONLY JSON: {"reply": str}.'
            + _guidance(extra),
            _passages_text(passages),
        )
        return str(data.get("reply", ""))

    def respond_push_back(
        self,
        passages: list[Passage],
        transcript: list[dict[str, str]],
        user_text: str,
        stance: str | None,
        round_: int,
    ) -> ThinkStep:
        convo = "\n".join(f"{t['role']}: {t['text']}" for t in transcript)
        final = round_ >= 3
        data = self._json_call(
            "You are in a short debate (max 3 rounds) about the document's argument, "
            "using ONLY the passages. Either ask one further probing question, or, when "
            "the reader challenges the author, briefly defend the author with evidence "
            "(cite pages). "
            + (
                "This is the FINAL round: name the reader's strongest "
                "point and the weakest spot in their reasoning, quoting their words, and set "
                "done=true. "
                if final
                else ""
            )
            + _MOVE_RULES
            + " Reply with ONLY JSON: "
            '{"reply": str, "pages": [int], "moves": [{"move": str, "quote": str}], '
            '"suggestion": str|null, "done": bool, "strongest": str|null, "weakest": str|null}.',
            f"Debate so far:\n{convo}\n\nReader (round {round_}, stance={stance}): {user_text}"
            f"\n\n{_passages_text(passages)}",
        )
        return self._step(data, done=final)

    def quiz(self, passages: list[Passage], extra: str = "") -> Quiz:
        kwargs: dict[str, Any] = {
            "model": self.model_name,
            "max_tokens": self._max_tokens,
            "system": QUIZ_SYSTEM + _guidance(extra),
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
