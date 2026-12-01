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
from typing import Annotated, Any, cast

from fastapi import Depends, FastAPI, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from radar.chat.service import answer_question, stream_answer
from radar.config import settings
from radar.db.models import (
    Document,
    InboxItem,
    Persona,
    ReaderSummary,
    Reflection,
    Source,
    ThinkExchange,
    ThinkingMove,
)
from radar.db.session import get_session
from radar.embed import Embedder, get_embedder
from radar.export import document_markdown
from radar.inbox import admit_item, pending_items, skip_item
from radar.index.service import ensure_document_indexed, index_document
from radar.ingest.service import ingest_pdf, ingest_url
from radar.library import remove_document
from radar.llm import ChatModel, get_chat_model
from radar.persona import get_persona, list_personas
from radar.schemas import (
    ChatAnswerOut,
    ChatCitationOut,
    ChatRequest,
    DocumentDetail,
    DocumentOut,
    DraftOut,
    InboxItemOut,
    IndexOut,
    MovesSummaryOut,
    PersonaCreate,
    PersonaOut,
    PersonaUpdate,
    PollResult,
    QuizGradeRequest,
    QuizQuestionOut,
    ReaderSummaryOut,
    ReflectionOut,
    ReflectionRequest,
    SearchHitOut,
    SourceCreate,
    SourceOut,
    ThinkExchangeOut,
    ThinkRequest,
    ThinkRespondRequest,
    ThinkSetup,
    UrlIngestRequest,
)
from radar.search.service import search_document
from radar.sources.poll import poll_all
from radar.summary import get_or_create_reader_summary
from radar.tag import Tagger, get_tagger
from radar.tag.service import try_tag_document
from radar.think import (
    ThinkEngine,
    create_pushback,
    create_quiz,
    create_whatif,
    get_think_engine,
    get_think_setup,
    grade_quiz,
    respond,
    set_think_setup,
)
from radar.think.base import MOVE_LABELS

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
TaggerDep = Annotated[Tagger, Depends(get_tagger)]
ThinkEngineDep = Annotated[ThinkEngine, Depends(get_think_engine)]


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
    tagger: TaggerDep,
) -> Document:
    """Upload a PDF. It's extracted page by page, stored, and tagged.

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

    if result.created:
        try_tag_document(session, result.document, tagger)  # best-effort
    response.status_code = 201 if result.created else 200
    return result.document


@app.post("/documents/by-url", response_model=DocumentOut)
def add_document_by_url(
    body: UrlIngestRequest,
    response: Response,
    session: SessionDep,
    tagger: TaggerDep,
) -> Document:
    """Add one document from a link (arXiv, a direct PDF, or an article)."""
    url = body.url.strip()
    if not url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="Provide an http(s) URL.")
    try:
        result = ingest_url(session, url)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Could not add that link: {exc}") from exc

    if result.created:
        try_tag_document(session, result.document, tagger)  # best-effort
    response.status_code = 201 if result.created else 200
    return result.document


@app.get("/documents", response_model=list[DocumentOut])
def list_documents(session: SessionDep) -> list[DocumentOut]:
    """List ingested documents, newest first, flagging deep reads."""
    docs = session.scalars(select(Document).order_by(Document.created_at.desc())).all()
    reflected = set(session.scalars(select(Reflection.document_id)))
    thought = set(session.scalars(select(ThinkExchange.document_id)))
    deep = reflected & thought
    out: list[DocumentOut] = []
    for d in docs:
        row = DocumentOut.model_validate(d)
        row.deep_read = d.id in deep
        out.append(row)
    return out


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


@app.delete("/documents/{document_id}", status_code=204)
def delete_document_endpoint(document_id: int, session: SessionDep) -> None:
    """Remove a document from the library (any inbox item returns to pending)."""
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    remove_document(session, document)


@app.get("/documents/{document_id}/export")
def export_document(document_id: int, session: SessionDep) -> Response:
    """Export a document as Markdown (summary, reflection, moves, cited quotes)."""
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    md = document_markdown(session, document)
    safe = "".join(c if c.isalnum() or c in " -_" else "" for c in (document.title or "document"))
    return Response(
        content=md,
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="{safe.strip()[:80]}.md"'},
    )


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


@app.post("/documents/{document_id}/tag", response_model=DocumentOut)
def tag_document_endpoint(document_id: int, session: SessionDep, tagger: TaggerDep) -> Document:
    """(Re)generate the summary and topic tags for a document."""
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    try_tag_document(session, document, tagger)
    return document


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


@app.get("/documents/{document_id}/summary", response_model=ReaderSummaryOut)
def summary_endpoint(
    document_id: int,
    persona: str,
    session: SessionDep,
    chat_model: ChatModelDep,
    refresh: bool = False,
) -> ReaderSummaryOut:
    """A grounded summary of the document for a reader persona (cached)."""
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    if get_persona(session, persona) is None:
        raise HTTPException(status_code=400, detail=f"Unknown persona: {persona}")
    row = get_or_create_reader_summary(session, document, persona, chat_model, refresh=refresh)
    return ReaderSummaryOut.model_validate(row)


# --- Personas (editable reader lenses) -----------------------------------


@app.get("/personas", response_model=list[PersonaOut])
def list_personas_endpoint(session: SessionDep) -> Sequence[Persona]:
    """The reader lenses used for summaries (seeded, user-editable)."""
    return list_personas(session)


@app.post("/personas", response_model=PersonaOut, status_code=201)
def create_persona(body: PersonaCreate, session: SessionDep) -> Persona:
    key = body.key.strip().lower()
    if not key or not body.label.strip() or not body.focus.strip():
        raise HTTPException(status_code=400, detail="key, label and focus are required.")
    if session.scalar(select(Persona).where(Persona.key == key)):
        raise HTTPException(status_code=409, detail=f"Persona '{key}' already exists.")
    position = (session.scalar(func.max(Persona.position)) or 0) + 1
    persona = Persona(
        key=key, label=body.label.strip(), focus=body.focus.strip(), position=position
    )
    session.add(persona)
    session.commit()
    session.refresh(persona)
    return persona


@app.patch("/personas/{persona_id}", response_model=PersonaOut)
def update_persona(persona_id: int, body: PersonaUpdate, session: SessionDep) -> Persona:
    persona = session.get(Persona, persona_id)
    if persona is None:
        raise HTTPException(status_code=404, detail="Persona not found.")
    if body.label is not None:
        persona.label = body.label.strip()
    if body.focus is not None and body.focus.strip() != persona.focus:
        persona.focus = body.focus.strip()
        # The lens changed — drop cached summaries so they regenerate.
        session.execute(delete(ReaderSummary).where(ReaderSummary.persona == persona.key))
    session.commit()
    session.refresh(persona)
    return persona


@app.delete("/personas/{persona_id}", status_code=204)
def delete_persona(persona_id: int, session: SessionDep) -> None:
    persona = session.get(Persona, persona_id)
    if persona is None:
        raise HTTPException(status_code=404, detail="Persona not found.")
    session.execute(delete(ReaderSummary).where(ReaderSummary.persona == persona.key))
    session.delete(persona)
    session.commit()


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


# --- Sources (curated subscriptions) -------------------------------------


@app.get("/sources", response_model=list[SourceOut])
def list_sources(session: SessionDep) -> Sequence[Source]:
    """List curated sources, newest first."""
    return session.scalars(select(Source).order_by(Source.id.desc())).all()


@app.post("/sources", response_model=SourceOut, status_code=201)
def create_source(body: SourceCreate, session: SessionDep) -> Source:
    """Subscribe to a source. Nothing ingests until you poll and admit."""
    if body.kind not in {"rss", "arxiv", "url"}:
        raise HTTPException(status_code=400, detail="kind must be rss, arxiv, or url")
    source = Source(
        name=body.name or body.config,
        kind=body.kind,
        config=body.config,
        enabled=True,
        include_keywords=body.include_keywords or None,
        exclude_keywords=body.exclude_keywords or None,
    )
    session.add(source)
    session.commit()
    session.refresh(source)
    return source


@app.post("/sources/{source_id}/toggle", response_model=SourceOut)
def toggle_source(source_id: int, session: SessionDep) -> Source:
    """Enable/disable a source (disabled sources are skipped when polling)."""
    source = session.get(Source, source_id)
    if source is None:
        raise HTTPException(status_code=404, detail="Source not found.")
    source.enabled = not source.enabled
    session.commit()
    session.refresh(source)
    return source


@app.delete("/sources/{source_id}", status_code=204)
def delete_source(source_id: int, session: SessionDep) -> None:
    """Remove a source. Its already-queued inbox items are left as-is."""
    source = session.get(Source, source_id)
    if source is None:
        raise HTTPException(status_code=404, detail="Source not found.")
    session.delete(source)
    session.commit()


@app.post("/poll", response_model=PollResult)
def poll_endpoint(session: SessionDep) -> PollResult:
    """Check all enabled sources for new items (into the review inbox)."""
    results = poll_all(session)
    return PollResult(
        sources_polled=len(results),
        new_items=sum(r.new_items for r in results),
        errors=[f"{r.name}: {r.error}" for r in results if r.error],
    )


# --- Inbox (review queue) ------------------------------------------------


@app.get("/inbox", response_model=list[InboxItemOut])
def list_inbox(session: SessionDep) -> Sequence[InboxItem]:
    """Pending candidates awaiting review, newest first."""
    return pending_items(session)


@app.post("/inbox/{item_id}/admit", response_model=DocumentOut)
def admit_endpoint(item_id: int, session: SessionDep, tagger: TaggerDep) -> Document:
    """Ingest a pending item into the library, then tag it."""
    item = session.get(InboxItem, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Inbox item not found.")
    try:
        document = admit_item(session, item)
    except Exception as exc:  # network/parse failure
        raise HTTPException(status_code=502, detail=f"Could not admit item: {exc}") from exc
    try_tag_document(session, document, tagger)  # best-effort
    return document


@app.post("/inbox/{item_id}/skip", response_model=InboxItemOut)
def skip_endpoint(item_id: int, session: SessionDep) -> InboxItem:
    """Dismiss a pending item."""
    item = session.get(InboxItem, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Inbox item not found.")
    skip_item(session, item)
    return item


# --- Reflections & insights (M6) -----------------------------------------


def _reflection_out(session: Session, r: Reflection) -> ReflectionOut:
    doc = session.get(Document, r.document_id)
    return ReflectionOut(
        id=r.id,
        document_id=r.document_id,
        document_title=doc.title if doc else None,
        text=r.text,
        starred=r.starred,
        updated_at=r.updated_at,
    )


@app.get("/documents/{document_id}/reflection", response_model=ReflectionOut)
def get_reflection(document_id: int, session: SessionDep) -> ReflectionOut:
    """The reader's note for a document, if any."""
    row = session.scalar(select(Reflection).where(Reflection.document_id == document_id))
    if row is None:
        raise HTTPException(status_code=404, detail="No reflection yet.")
    return _reflection_out(session, row)


@app.put("/documents/{document_id}/reflection", response_model=ReflectionOut)
def put_reflection(
    document_id: int, body: ReflectionRequest, response: Response, session: SessionDep
) -> ReflectionOut:
    """Save (upsert) the reader's note for a document. Empty text deletes it."""
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    row = session.scalar(select(Reflection).where(Reflection.document_id == document_id))
    text = body.text.strip()

    if not text:
        if row is not None:
            session.delete(row)
            session.commit()
        raise HTTPException(status_code=404, detail="No reflection.")

    if row is None:
        row = Reflection(document_id=document_id, text=text)
        session.add(row)
        response.status_code = 201
    else:
        row.text = text
    session.commit()
    session.refresh(row)
    return _reflection_out(session, row)


@app.get("/insights", response_model=list[ReflectionOut])
def list_insights(session: SessionDep) -> list[ReflectionOut]:
    """All reflections, newest first — the Insights page."""
    rows = session.scalars(
        select(Reflection).order_by(Reflection.updated_at.desc(), Reflection.id.desc())
    ).all()
    return [_reflection_out(session, r) for r in rows]


@app.post("/reflections/{reflection_id}/star", response_model=ReflectionOut)
def toggle_reflection_star(reflection_id: int, session: SessionDep) -> ReflectionOut:
    row = session.get(Reflection, reflection_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Reflection not found.")
    row.starred = not row.starred
    session.commit()
    session.refresh(row)
    return _reflection_out(session, row)


@app.post("/reflections/{reflection_id}/draft", response_model=DraftOut)
def draft_from_reflection(
    reflection_id: int, session: SessionDep, chat_model: ChatModelDep
) -> DraftOut:
    """Lightly polish a reflection into a short draft post (keeps the reader's words)."""
    row = session.get(Reflection, reflection_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Reflection not found.")
    return DraftOut(draft=chat_model.draft_from_reflection(row.text))


# --- Think modes (M6): quiz (C1) -----------------------------------------


@app.post("/documents/{document_id}/think", response_model=ThinkExchangeOut)
def think_endpoint(
    document_id: int,
    body: ThinkRequest,
    session: SessionDep,
    engine: ThinkEngineDep,
) -> ThinkExchangeOut:
    """Start a Think exchange: quiz, what_if, or push_back."""
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    if body.mode == "quiz":
        exchange = create_quiz(session, document, engine)
        raw_questions = cast("list[dict[str, Any]]", exchange.content["questions"])
        questions = [
            QuizQuestionOut(prompt=q["prompt"], options=q["options"], difficulty=q["difficulty"])
            for q in raw_questions
        ]
        return ThinkExchangeOut(
            id=exchange.id, document_id=document.id, mode="quiz", questions=questions
        )
    if body.mode == "what_if":
        exchange = create_whatif(session, document, engine)
        return ThinkExchangeOut(
            id=exchange.id,
            document_id=document.id,
            mode="what_if",
            prompt=str(exchange.content.get("question", "")),
        )
    if body.mode == "push_back":
        exchange = create_pushback(session, document, engine)
        transcript = cast("list[dict[str, str]]", exchange.content["transcript"])
        return ThinkExchangeOut(
            id=exchange.id,
            document_id=document.id,
            mode="push_back",
            prompt=transcript[0]["text"],
        )
    raise HTTPException(status_code=400, detail="mode must be quiz, what_if, or push_back.")


@app.post("/think/{exchange_id}/grade")
def grade_endpoint(
    exchange_id: int, body: QuizGradeRequest, session: SessionDep
) -> dict[str, object]:
    """Grade a quiz: per-question correctness with cited explanations, plus score."""
    exchange = session.get(ThinkExchange, exchange_id)
    if exchange is None:
        raise HTTPException(status_code=404, detail="Exchange not found.")
    return grade_quiz(session, exchange, body.answers, body.confidences)


@app.post("/think/{exchange_id}/respond")
def respond_endpoint(
    exchange_id: int,
    body: ThinkRespondRequest,
    session: SessionDep,
    engine: ThinkEngineDep,
) -> dict[str, object]:
    """Continue a what_if or push_back exchange with the reader's input."""
    exchange = session.get(ThinkExchange, exchange_id)
    if exchange is None:
        raise HTTPException(status_code=404, detail="Exchange not found.")
    if exchange.mode not in ("what_if", "push_back"):
        raise HTTPException(status_code=400, detail="This exchange isn't interactive.")
    return respond(session, exchange, engine, body.text, body.stance)


@app.get("/thinking-moves", response_model=MovesSummaryOut)
def thinking_moves_summary(session: SessionDep) -> MovesSummaryOut:
    """How often each thinking move shows up — a chart, never a score."""
    counts = {label: 0 for label in MOVE_LABELS.values()}
    for row in session.scalars(select(ThinkingMove)):
        counts[MOVE_LABELS.get(row.move, row.move)] = (
            counts.get(MOVE_LABELS.get(row.move, row.move), 0) + 1
        )
    return MovesSummaryOut(counts=counts, total=sum(counts.values()))


@app.get("/think-setup", response_model=ThinkSetup)
def get_think_setup_endpoint(session: SessionDep) -> ThinkSetup:
    """The editable extra instructions that steer each Think mode."""
    return ThinkSetup(**get_think_setup(session))


@app.put("/think-setup", response_model=ThinkSetup)
def put_think_setup_endpoint(body: ThinkSetup, session: SessionDep) -> ThinkSetup:
    """Save the extra instructions per Think mode (shapes the quiz/what-if flavor)."""
    return ThinkSetup(**set_think_setup(session, body.model_dump()))
