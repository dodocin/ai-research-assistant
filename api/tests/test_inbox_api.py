"""Sources, poll, and inbox HTTP endpoints (no network)."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from radar.db.models import InboxItem


def test_source_crud_and_toggle(client: TestClient) -> None:
    # Create
    resp = client.post("/sources", json={"kind": "arxiv", "config": "cat:cs.CL", "name": "CL"})
    assert resp.status_code == 201
    source = resp.json()
    assert source["enabled"] is True
    sid = source["id"]

    # List
    assert any(s["id"] == sid for s in client.get("/sources").json())

    # Toggle off
    assert client.post(f"/sources/{sid}/toggle").json()["enabled"] is False

    # Delete
    assert client.delete(f"/sources/{sid}").status_code == 204
    assert client.get("/sources").json() == []


def test_create_source_rejects_bad_kind(client: TestClient) -> None:
    resp = client.post("/sources", json={"kind": "crawl", "config": "x"})
    assert resp.status_code == 400


def test_poll_with_no_sources_is_a_noop(client: TestClient) -> None:
    result = client.post("/poll").json()
    assert result == {"sources_polled": 0, "new_items": 0, "errors": []}


def test_inbox_list_and_skip(client: TestClient, session: Session) -> None:
    session.add(
        InboxItem(kind="url", external_url="https://example.com/x", title="X", status="pending")
    )
    session.commit()

    listed = client.get("/inbox").json()
    assert len(listed) == 1
    item_id = listed[0]["id"]

    skipped = client.post(f"/inbox/{item_id}/skip").json()
    assert skipped["status"] == "skipped"
    assert client.get("/inbox").json() == []  # no longer pending


def test_admit_unknown_item_is_404(client: TestClient) -> None:
    assert client.post("/inbox/999/admit").status_code == 404
