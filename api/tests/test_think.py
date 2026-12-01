"""Think quiz (C1): generation hides answers, grading scores + explains."""

from collections.abc import Callable

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from radar.db.models import Document, Page
from radar.think import create_quiz, grade_quiz
from radar.think.fake import FakeThinkEngine


def _doc(session: Session, text: str) -> Document:
    doc = Document(
        title="Doc",
        source_type="pdf",
        source="d.pdf",
        page_count=1,
        content_hash="h",
        storage_path="x",
        pages=[Page(page_number=1, text=text)],
    )
    session.add(doc)
    session.commit()
    return doc


def test_create_quiz_stores_five_questions(session: Session) -> None:
    doc = _doc(session, "Content about retrieval augmented generation and citations.")
    exchange = create_quiz(session, doc, FakeThinkEngine())
    assert exchange.mode == "quiz"
    assert len(exchange.content["questions"]) == 5
    assert all("answer_index" in q for q in exchange.content["questions"])


def test_grade_scores_and_explains(session: Session) -> None:
    doc = _doc(session, "Some content.")
    exchange = create_quiz(session, doc, FakeThinkEngine())
    keys = [q["answer_index"] for q in exchange.content["questions"]]

    # All correct → full score, each result carries its explanation.
    result = grade_quiz(session, exchange, keys)
    assert result["score"] == 5
    assert result["total"] == 5
    assert all(r["is_correct"] for r in result["results"])
    assert all(r["explanation"] for r in result["results"])
    assert exchange.score == 5

    # A wrong answer lowers the score and marks that question incorrect.
    wrong = [(k + 1) % 4 for k in keys]
    result2 = grade_quiz(session, exchange, wrong)
    assert result2["score"] == 0


def test_think_endpoint_hides_answers(
    client: TestClient, make_pdf: Callable[[list[str]], bytes]
) -> None:
    pdf = make_pdf(["content about systems"])
    doc_id = client.post("/documents", files={"file": ("a.pdf", pdf, "application/pdf")}).json()[
        "id"
    ]

    resp = client.post(f"/documents/{doc_id}/think", json={"mode": "quiz"})
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["questions"]) == 5
    # Answers/explanations are NOT revealed before grading.
    assert "answer_index" not in body["questions"][0]
    assert "explanation" not in body["questions"][0]

    grade = client.post(f"/think/{body['id']}/grade", json={"answers": [0, 0, 0, 0, 0]}).json()
    assert "score" in grade and grade["total"] == 5
    assert all("explanation" in r for r in grade["results"])


def test_think_endpoint_rejects_unknown_mode(
    client: TestClient, make_pdf: Callable[[list[str]], bytes]
) -> None:
    pdf = make_pdf(["x"])
    doc_id = client.post("/documents", files={"file": ("a.pdf", pdf, "application/pdf")}).json()[
        "id"
    ]
    assert client.post(f"/documents/{doc_id}/think", json={"mode": "what_if"}).status_code == 400
