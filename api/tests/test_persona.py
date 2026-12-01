"""Editable personas: seeding, listing, CRUD, and cache invalidation."""

from collections.abc import Callable

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from radar.db.models import ReaderSummary
from radar.persona import ensure_default_personas, get_persona, list_personas


def test_defaults_are_seeded_once(session: Session) -> None:
    ensure_default_personas(session)
    ensure_default_personas(session)  # idempotent
    personas = list_personas(session)
    assert {p.key for p in personas} == {"engineer", "pm", "executive"}
    assert get_persona(session, "engineer") is not None
    assert get_persona(session, "nope") is None


def test_personas_endpoint_lists_defaults(client: TestClient) -> None:
    personas = client.get("/personas").json()
    assert {p["key"] for p in personas} == {"engineer", "pm", "executive"}
    assert all(p["focus"] for p in personas)  # focus is observable


def test_edit_persona_focus(client: TestClient) -> None:
    pid = next(p["id"] for p in client.get("/personas").json() if p["key"] == "engineer")
    resp = client.patch(f"/personas/{pid}", json={"focus": "Focus on security implications only."})
    assert resp.status_code == 200
    assert resp.json()["focus"] == "Focus on security implications only."


def test_create_and_delete_custom_persona(client: TestClient) -> None:
    created = client.post(
        "/personas",
        json={"key": "researcher", "label": "Researcher", "focus": "Focus on novelty and method."},
    )
    assert created.status_code == 201
    pid = created.json()["id"]
    assert any(p["key"] == "researcher" for p in client.get("/personas").json())

    assert client.delete(f"/personas/{pid}").status_code == 204
    assert all(p["key"] != "researcher" for p in client.get("/personas").json())


def test_create_duplicate_key_conflicts(client: TestClient) -> None:
    client.get("/personas")  # seed
    resp = client.post("/personas", json={"key": "engineer", "label": "Dup", "focus": "x"})
    assert resp.status_code == 409


def test_editing_focus_invalidates_cached_summaries(
    client: TestClient, session: Session, make_pdf: Callable[[list[str]], bytes]
) -> None:
    pdf = make_pdf(["Some content about distributed systems and consensus."])
    doc_id = client.post("/documents", files={"file": ("a.pdf", pdf, "application/pdf")}).json()[
        "id"
    ]

    client.get(f"/documents/{doc_id}/summary", params={"persona": "engineer"})  # caches
    assert session.query(ReaderSummary).filter_by(persona="engineer").count() == 1

    pid = next(p["id"] for p in client.get("/personas").json() if p["key"] == "engineer")
    client.patch(f"/personas/{pid}", json={"focus": "A completely different lens."})

    # The stale summary was dropped; it'll regenerate on next request.
    assert session.query(ReaderSummary).filter_by(persona="engineer").count() == 0
