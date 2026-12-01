"""Reflections, the Insights list, starring, and draft generation."""

from collections.abc import Callable

from fastapi.testclient import TestClient


def _doc(client: TestClient, make_pdf: Callable[[list[str]], bytes], title: str) -> int:
    pdf = make_pdf([f"content of {title}"])
    return client.post(
        "/documents", files={"file": (f"{title}.pdf", pdf, "application/pdf")}
    ).json()["id"]


def test_reflection_upsert_and_reload(
    client: TestClient, make_pdf: Callable[[list[str]], bytes]
) -> None:
    doc_id = _doc(client, make_pdf, "a")
    assert client.get(f"/documents/{doc_id}/reflection").status_code == 404  # none yet

    saved = client.put(
        f"/documents/{doc_id}/reflection", json={"text": "This changes how I scope prompts."}
    )
    assert saved.status_code == 201
    assert saved.json()["text"] == "This changes how I scope prompts."

    # Reloads, and updating keeps it a single row.
    reloaded = client.get(f"/documents/{doc_id}/reflection").json()
    assert reloaded["text"] == "This changes how I scope prompts."
    client.put(f"/documents/{doc_id}/reflection", json={"text": "Updated take."})
    assert client.get(f"/documents/{doc_id}/reflection").json()["text"] == "Updated take."


def test_empty_text_deletes_the_reflection(
    client: TestClient, make_pdf: Callable[[list[str]], bytes]
) -> None:
    doc_id = _doc(client, make_pdf, "b")
    client.put(f"/documents/{doc_id}/reflection", json={"text": "note"})
    client.put(f"/documents/{doc_id}/reflection", json={"text": "   "})
    assert client.get(f"/documents/{doc_id}/reflection").status_code == 404


def test_insights_lists_newest_first_with_title(
    client: TestClient, make_pdf: Callable[[list[str]], bytes]
) -> None:
    d1 = _doc(client, make_pdf, "first")
    d2 = _doc(client, make_pdf, "second")
    client.put(f"/documents/{d1}/reflection", json={"text": "older"})
    client.put(f"/documents/{d2}/reflection", json={"text": "newer"})

    insights = client.get("/insights").json()
    assert [i["text"] for i in insights][:2] == ["newer", "older"]
    assert insights[0]["document_title"] == "second"


def test_star_toggle_and_draft_keeps_words(
    client: TestClient, make_pdf: Callable[[list[str]], bytes]
) -> None:
    doc_id = _doc(client, make_pdf, "c")
    rid = client.put(
        f"/documents/{doc_id}/reflection", json={"text": "My own words about the paper."}
    ).json()["id"]

    assert client.post(f"/reflections/{rid}/star").json()["starred"] is True
    assert client.post(f"/reflections/{rid}/star").json()["starred"] is False

    # The fake model returns the text unchanged — the "keeps my words" contract.
    draft = client.post(f"/reflections/{rid}/draft").json()["draft"]
    assert draft == "My own words about the paper."


def test_reflection_unknown_document_is_404(client: TestClient) -> None:
    assert client.put("/documents/999/reflection", json={"text": "x"}).status_code == 404
