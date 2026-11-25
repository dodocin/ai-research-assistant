"""The /documents endpoints: upload, list, detail, and input validation."""

from collections.abc import Callable

from fastapi.testclient import TestClient


def test_upload_list_and_detail(
    client: TestClient,
    make_pdf: Callable[[list[str]], bytes],
) -> None:
    pdf = make_pdf(["First page text", "Second page text"])

    # Upload
    resp = client.post(
        "/documents",
        files={"file": ("sample.pdf", pdf, "application/pdf")},
    )
    assert resp.status_code == 201
    doc = resp.json()
    assert doc["page_count"] == 2
    assert doc["title"] == "sample"
    doc_id = doc["id"]

    # List
    listed = client.get("/documents")
    assert listed.status_code == 200
    assert any(d["id"] == doc_id for d in listed.json())

    # Detail includes per-page text
    detail = client.get(f"/documents/{doc_id}")
    assert detail.status_code == 200
    pages = detail.json()["pages"]
    assert [p["page_number"] for p in pages] == [1, 2]
    assert "First page" in pages[0]["text"]


def test_reupload_is_deduplicated(
    client: TestClient,
    make_pdf: Callable[[list[str]], bytes],
) -> None:
    pdf = make_pdf(["dup"])
    files = {"file": ("x.pdf", pdf, "application/pdf")}

    first = client.post("/documents", files=files)
    second = client.post("/documents", files={"file": ("x.pdf", pdf, "application/pdf")})

    assert first.status_code == 201  # created
    assert second.status_code == 200  # already existed
    assert first.json()["id"] == second.json()["id"]


def test_non_pdf_is_rejected(client: TestClient) -> None:
    resp = client.post(
        "/documents",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert resp.status_code == 400


def test_unknown_document_is_404(client: TestClient) -> None:
    assert client.get("/documents/999999").status_code == 404


def test_get_document_file_serves_the_pdf(
    client: TestClient,
    make_pdf: Callable[[list[str]], bytes],
) -> None:
    pdf = make_pdf(["only page"])
    doc_id = client.post(
        "/documents", files={"file": ("paper.pdf", pdf, "application/pdf")}
    ).json()["id"]

    resp = client.get(f"/documents/{doc_id}/file")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content.startswith(b"%PDF")  # the raw PDF bytes


def test_get_document_file_unknown_is_404(client: TestClient) -> None:
    assert client.get("/documents/999/file").status_code == 404
