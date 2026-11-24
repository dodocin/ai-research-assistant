"""FastAPI application entrypoint.

Exposes the liveness probe plus the M1 document endpoints:

- ``POST /documents``            — upload a PDF; it's extracted and stored.
- ``GET  /documents``            — list ingested documents.
- ``GET  /documents/{id}``       — one document with the text of every page.

Search (M2) and chat (M3) mount here as those milestones land.
"""

from collections.abc import Sequence
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from radar.config import settings
from radar.db.models import Document
from radar.db.session import get_session
from radar.ingest.service import ingest_pdf
from radar.schemas import DocumentDetail, DocumentOut

app = FastAPI(title=settings.app_name, version="0.1.0")

# A reusable typed dependency: "inject a database session." The Annotated form
# keeps the Depends() out of the default argument (cleaner, and lint-friendly).
SessionDep = Annotated[Session, Depends(get_session)]


class Health(BaseModel):
    status: str
    service: str


@app.get("/health", response_model=Health)
def health() -> Health:
    """Liveness probe. Returns OK when the API process is up."""
    return Health(status="ok", service=settings.app_name)


@app.post("/documents", response_model=DocumentOut)
def create_document(
    file: UploadFile,
    response: Response,
    session: SessionDep,
) -> Document:
    """Upload a PDF. It's extracted page by page and stored.

    Idempotent: re-uploading the same file returns the existing document
    (HTTP 200) instead of creating a duplicate (HTTP 201 on first ingest).
    """
    filename = file.filename or "upload.pdf"
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF uploads are supported.")

    data = file.file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    try:
        result = ingest_pdf(session, data, source=filename)
    except Exception as exc:  # malformed/unreadable PDF, etc.
        raise HTTPException(status_code=422, detail=f"Could not process PDF: {exc}") from exc

    response.status_code = 201 if result.created else 200
    return result.document


@app.get("/documents", response_model=list[DocumentOut])
def list_documents(session: SessionDep) -> Sequence[Document]:
    """List ingested documents, newest first."""
    return session.scalars(select(Document).order_by(Document.created_at.desc())).all()


@app.get("/documents/{document_id}", response_model=DocumentDetail)
def get_document(
    document_id: int,
    session: SessionDep,
) -> Document:
    """Return one document with the full text of each page."""
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return document
