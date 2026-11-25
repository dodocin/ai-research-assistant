"""FastAPI application entrypoint.

Exposes the liveness probe plus the M1 document endpoints:

- ``POST /documents``            — upload a PDF; it's extracted and stored.
- ``GET  /documents``            — list ingested documents.
- ``GET  /documents/{id}``       — one document with the text of every page.

Search (M2) and chat (M3) mount here as those milestones land.
"""

import json
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from radar.chat.service import answer_question, stream_answer
from radar.config import settings
from radar.db.models import Document
from radar.db.session import get_session
from radar.embed import Embedder, get_embedder
from radar.index.service import ensure_document_indexed, index_document
from radar.ingest.service import ingest_pdf
from radar.llm import ChatModel, get_chat_model
from radar.schemas import (
    ChatAnswerOut,
    ChatCitationOut,
    ChatRequest,
    DocumentDetail,
    DocumentOut,
    IndexOut,
    SearchHitOut,
)
from radar.search.service import search_document

app = FastAPI(title=settings.app_name, version="0.1.0")

# Let the web reader (a different origin) call this API from the browser.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allow_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

# A reusable typed dependency: "inject a database session." The Annotated form
# keeps the Depends() out of the default argument (cleaner, and lint-friendly).
SessionDep = Annotated[Session, Depends(get_session)]
# The embedder and chat model are injected the same way, so tests can swap in
# deterministic fakes (no model download, no API key, no tokens spent).
EmbedderDep = Annotated[Embedder, Depends(get_embedder)]
ChatModelDep = Annotated[ChatModel, Depends(get_chat_model)]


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


@app.get("/documents/{document_id}/file")
def get_document_file(document_id: int, session: SessionDep) -> FileResponse:
    """Serve the raw PDF so the reader (react-pdf) can render it."""
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    path = Path(document.storage_path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Stored file is missing.")
    filename = f"{document.title or 'document'}.pdf"
    return FileResponse(path, media_type="application/pdf", filename=filename)


@app.post("/documents/{document_id}/index", response_model=IndexOut)
def index_document_endpoint(
    document_id: int,
    session: SessionDep,
    embedder: EmbedderDep,
    replace: bool = False,
) -> IndexOut:
    """Build (or rebuild, with ``replace=true``) the document's search index."""
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    result = index_document(session, document, embedder, replace=replace)
    return IndexOut(
        document_id=result.document_id,
        chunk_count=result.chunk_count,
        created=result.created,
    )


@app.get("/documents/{document_id}/search", response_model=list[SearchHitOut])
def search_endpoint(
    document_id: int,
    q: str,
    session: SessionDep,
    embedder: EmbedderDep,
    k: int | None = None,
) -> list[SearchHitOut]:
    """Return the passages of a document closest in meaning to ``q``.

    The document is indexed on demand the first time it's searched.
    """
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    if not q.strip():
        raise HTTPException(status_code=400, detail="Query 'q' must not be empty.")

    ensure_document_indexed(session, document, embedder)
    hits = search_document(session, document_id, q, embedder, k=k or settings.search_default_k)
    return [SearchHitOut.model_validate(hit) for hit in hits]


@app.post("/documents/{document_id}/chat", response_model=ChatAnswerOut)
def chat_endpoint(
    document_id: int,
    body: ChatRequest,
    session: SessionDep,
    embedder: EmbedderDep,
    chat_model: ChatModelDep,
) -> ChatAnswerOut:
    """Answer a question about a document, grounded only in its passages.

    Retrieves the most relevant passages, has the model answer strictly from
    them with citations (or decline), and logs a trace with cost and latency.
    """
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    if not body.question.strip():
        raise HTTPException(status_code=400, detail="Question must not be empty.")

    result = answer_question(session, document, body.question, embedder, chat_model)
    answer = result.answer
    return ChatAnswerOut(
        answer=answer.text,
        declined=answer.declined,
        citations=[
            ChatCitationOut(
                page_number=c.page_number, chunk_id=c.chunk_id, quoted_text=c.quoted_text
            )
            for c in answer.citations
        ],
        model=answer.model_name,
        input_tokens=answer.usage.input_tokens,
        output_tokens=answer.usage.output_tokens,
        cost_usd=answer.cost_usd,
        latency_ms=answer.latency_ms,
        trace_id=result.trace_id,
    )


@app.post("/documents/{document_id}/chat/stream")
def chat_stream_endpoint(
    document_id: int,
    body: ChatRequest,
    session: SessionDep,
    embedder: EmbedderDep,
    chat_model: ChatModelDep,
) -> StreamingResponse:
    """Stream a grounded answer as Server-Sent Events.

    Emits ``data: {"type":"delta","text":...}`` events as the answer is written,
    then a final ``data: {"type":"done", ...}`` carrying citations, cost and the
    trace id.
    """
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    if not body.question.strip():
        raise HTTPException(status_code=400, detail="Question must not be empty.")

    def event_source() -> Iterator[str]:
        for event in stream_answer(session, document, body.question, embedder, chat_model):
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(event_source(), media_type="text/event-stream")
