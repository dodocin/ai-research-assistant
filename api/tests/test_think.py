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
    assert client.post(f"/documents/{doc_id}/think", json={"mode": "robot"}).status_code == 400


def _doc_id(client: TestClient, make_pdf: Callable[[list[str]], bytes], text: str) -> int:
    pdf = make_pdf([text])
    return client.post("/documents", files={"file": ("a.pdf", pdf, "application/pdf")}).json()["id"]


def test_what_if_flow_tags_moves(
    client: TestClient, make_pdf: Callable[[list[str]], bytes]
) -> None:
    doc_id = _doc_id(client, make_pdf, "content about distributed consensus")
    started = client.post(f"/documents/{doc_id}/think", json={"mode": "what_if"}).json()
    assert started["mode"] == "what_if" and started["prompt"]  # a question, no answer

    step = client.post(
        f"/think/{started['id']}/respond",
        json={"text": "I predict X, because page 1 shows the main claim."},
    ).json()
    assert step["done"] is True
    assert any(m["move"] == "used_evidence" and m["quote"] for m in step["moves"])


def test_push_back_runs_three_rounds_then_wraps_up(
    client: TestClient, make_pdf: Callable[[list[str]], bytes]
) -> None:
    doc_id = _doc_id(client, make_pdf, "an argument about scaling laws")
    eid = client.post(f"/documents/{doc_id}/think", json={"mode": "push_back"}).json()["id"]

    r1 = client.post(
        f"/think/{eid}/respond", json={"text": "I hold my view.", "stance": "hold"}
    ).json()
    assert r1["done"] is False
    client.post(f"/think/{eid}/respond", json={"text": "still, because of the data."})
    r3 = client.post(f"/think/{eid}/respond", json={"text": "ok, final round."}).json()
    assert r3["done"] is True
    assert r3["strongest"] is not None and r3["weakest"] is not None


def test_thinking_moves_summary(client: TestClient, make_pdf: Callable[[list[str]], bytes]) -> None:
    doc_id = _doc_id(client, make_pdf, "content")
    started = client.post(f"/documents/{doc_id}/think", json={"mode": "what_if"}).json()
    client.post(
        f"/think/{started['id']}/respond",
        json={"text": "because the evidence on page 1 shows it."},
    )
    summary = client.get("/thinking-moves").json()
    assert summary["total"] >= 1
    assert summary["counts"]["used evidence"] >= 1  # human label, aggregated


def test_deep_read_requires_think_and_reflection(
    client: TestClient, make_pdf: Callable[[list[str]], bytes]
) -> None:
    only_think = _doc_id(client, make_pdf, "think only")
    both = _doc_id(client, make_pdf, "think and reflect")

    client.post(f"/documents/{only_think}/think", json={"mode": "quiz"})
    client.post(f"/documents/{both}/think", json={"mode": "quiz"})
    client.put(f"/documents/{both}/reflection", json={"text": "my take"})

    by_id = {d["id"]: d for d in client.get("/documents").json()}
    assert by_id[both]["deep_read"] is True
    assert by_id[only_think]["deep_read"] is False  # think but no reflection


def test_think_setup_persists(client: TestClient) -> None:
    # Defaults are empty.
    assert client.get("/think-setup").json() == {"quiz": "", "what_if": "", "push_back": ""}

    saved = client.put(
        "/think-setup",
        json={"quiz": "Favor intuition over recall.", "what_if": "", "push_back": ""},
    ).json()
    assert saved["quiz"] == "Favor intuition over recall."
    # Reloads.
    assert client.get("/think-setup").json()["quiz"] == "Favor intuition over recall."
