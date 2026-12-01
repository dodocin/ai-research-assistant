"""Think orchestration: retrieve passages, run a mode, store the exchange."""

from dataclasses import asdict
from typing import Any, cast

from sqlalchemy import select
from sqlalchemy.orm import Session

from radar.config import settings
from radar.db.models import Document, Page, Setting, ThinkExchange, ThinkingMove
from radar.llm.base import Passage
from radar.think.base import ThinkEngine

THINK_MODES = ("quiz", "what_if", "push_back")


def get_think_setup(session: Session) -> dict[str, str]:
    """The editable extra instruction per Think mode (empty if unset)."""
    rows = {s.key: s.value for s in session.scalars(select(Setting))}
    return {m: rows.get(f"think.{m}", "") for m in THINK_MODES}


def set_think_setup(session: Session, values: dict[str, str]) -> dict[str, str]:
    for mode in THINK_MODES:
        if mode not in values:
            continue
        key = f"think.{mode}"
        row = session.get(Setting, key)
        text = values[mode].strip()
        if row is None:
            session.add(Setting(key=key, value=text))
        else:
            row.value = text
    session.commit()
    return get_think_setup(session)


def _guidance_for(session: Session, mode: str) -> str:
    row = session.get(Setting, f"think.{mode}")
    return row.value if row else ""


def _passages(session: Session, document_id: int) -> list[Passage]:
    pages = session.scalars(
        select(Page).where(Page.document_id == document_id).order_by(Page.page_number)
    ).all()
    out: list[Passage] = []
    used = 0
    budget = settings.think_passages_chars
    for page in pages:
        if used >= budget:
            break
        text = page.text[: budget - used]
        if text.strip():
            out.append(Passage(chunk_id=0, page_number=page.page_number, text=text))
            used += len(text)
    return out


def create_quiz(session: Session, document: Document, engine: ThinkEngine) -> ThinkExchange:
    quiz = engine.quiz(_passages(session, document.id), _guidance_for(session, "quiz"))
    content: dict[str, Any] = {"questions": [asdict(q) for q in quiz.questions]}
    exchange = ThinkExchange(document_id=document.id, mode="quiz", content=content)
    session.add(exchange)
    session.commit()
    session.refresh(exchange)
    return exchange


def create_whatif(session: Session, document: Document, engine: ThinkEngine) -> ThinkExchange:
    wi = engine.what_if(_passages(session, document.id), _guidance_for(session, "what_if"))
    exchange = ThinkExchange(
        document_id=document.id,
        mode="what_if",
        content={"assumption": wi.assumption, "question": wi.question},
    )
    session.add(exchange)
    session.commit()
    session.refresh(exchange)
    return exchange


def create_pushback(session: Session, document: Document, engine: ThinkEngine) -> ThinkExchange:
    opening = engine.push_back_open(
        _passages(session, document.id), _guidance_for(session, "push_back")
    )
    exchange = ThinkExchange(
        document_id=document.id,
        mode="push_back",
        content={"transcript": [{"role": "claude", "text": opening}], "round": 1},
    )
    session.add(exchange)
    session.commit()
    session.refresh(exchange)
    return exchange


def respond(
    session: Session,
    exchange: ThinkExchange,
    engine: ThinkEngine,
    text: str,
    stance: str | None = None,
) -> dict[str, Any]:
    passages = _passages(session, exchange.document_id)
    round_out = 1

    if exchange.mode == "what_if":
        question = str(exchange.content.get("question", ""))
        step = engine.respond_what_if(passages, question, text)
        exchange.state = {"prediction": text}
    elif exchange.mode == "push_back":
        transcript = cast("list[dict[str, str]]", exchange.content.get("transcript", []))
        round_ = int(cast(int, exchange.content.get("round", 1)))
        step = engine.respond_push_back(passages, transcript, text, stance, round_)
        transcript = [
            *transcript,
            {"role": "reader", "text": text},
            {"role": "claude", "text": step.reply},
        ]
        round_out = round_ + 1
        exchange.content = {"transcript": transcript, "round": round_out}
    else:
        raise ValueError(f"Cannot respond to mode {exchange.mode!r}")

    for m in step.moves:
        session.add(ThinkingMove(exchange_id=exchange.id, move=m.move, quote=m.quote))
    session.commit()

    return {
        "reply": step.reply,
        "pages": step.pages,
        "moves": [{"move": m.move, "quote": m.quote} for m in step.moves],
        "suggestion": step.suggestion,
        "done": step.done,
        "strongest": step.strongest,
        "weakest": step.weakest,
        "round": round_out,
    }


def grade_quiz(
    session: Session,
    exchange: ThinkExchange,
    answers: list[int],
    confidences: list[str] | None = None,
) -> dict[str, Any]:
    questions = cast("list[dict[str, Any]]", exchange.content.get("questions", []))
    results = []
    correct = 0
    for i, q in enumerate(questions):
        chosen = answers[i] if i < len(answers) else -1
        is_correct = chosen == q["answer_index"]
        correct += int(is_correct)
        results.append(
            {
                "prompt": q["prompt"],
                "chosen_index": chosen,
                "correct_index": q["answer_index"],
                "is_correct": is_correct,
                "explanation": q["explanation"],
                "page": q.get("page"),
                "difficulty": q.get("difficulty"),
            }
        )
    exchange.score = correct
    exchange.state = {"answers": answers, "confidences": confidences}
    session.commit()
    return {"score": correct, "total": len(questions), "results": results}
