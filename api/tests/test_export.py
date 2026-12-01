"""Obsidian export: the Markdown assembles summary, reflection, moves, quotes."""

from collections.abc import Callable

from fastapi.testclient import TestClient


def test_export_markdown_has_sections(
    client: TestClient, make_pdf: Callable[[list[str]], bytes]
) -> None:
    pdf = make_pdf(["content about retrieval and grounding on page one"])
    doc_id = client.post(
        "/documents", files={"file": ("Paper.pdf", pdf, "application/pdf")}
    ).json()["id"]

    # Build up content: a reflection, a reader summary (→ cited quotes), think moves.
    client.put(f"/documents/{doc_id}/reflection", json={"text": "This reframes grounding for me."})
    client.get(f"/documents/{doc_id}/summary", params={"persona": "engineer"})
    started = client.post(f"/documents/{doc_id}/think", json={"mode": "what_if"}).json()
    client.post(
        f"/think/{started['id']}/respond",
        json={"text": "I predict X because page 1 shows the main point."},
    )

    resp = client.get(f"/documents/{doc_id}/export")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/markdown")
    assert "attachment" in resp.headers.get("content-disposition", "")

    md = resp.text
    assert md.startswith("# ")
    assert "## My reflection" in md and "reframes grounding" in md
    assert "## Thinking moves" in md
    assert "## Cited quotes" in md


def test_export_unknown_document_is_404(client: TestClient) -> None:
    assert client.get("/documents/999/export").status_code == 404
