"""API response shapes.

Pydantic models define exactly what the API returns (and FastAPI documents them
in the auto-generated OpenAPI/Swagger UI). `from_attributes=True` lets them be
built straight from SQLAlchemy ORM objects.
"""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str | None
    source_type: str
    source: str
    authors: str | None
    published_date: date | None
    page_count: int
    content_hash: str
    created_at: datetime
    summary: str | None
    tags: list[str] | None
    deep_read: bool = False  # ≥1 Think exchange AND a reflection (M6)


class PageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    page_number: int
    text: str


class DocumentDetail(DocumentOut):
    """A document together with the full text of each of its pages."""

    pages: list[PageOut]


class SearchHitOut(BaseModel):
    """One passage returned by search, with its page and relevance score."""

    model_config = ConfigDict(from_attributes=True)

    chunk_id: int
    page_number: int
    chunk_index: int
    text: str
    score: float  # cosine similarity; higher means closer in meaning


class IndexOut(BaseModel):
    """Result of (re)building a document's search index."""

    document_id: int
    chunk_count: int
    created: bool  # False when it was already indexed and left untouched


class ChatRequest(BaseModel):
    """The body of a grounded-chat request."""

    question: str


class UrlIngestRequest(BaseModel):
    """Add a single document from a link (arXiv, PDF, or article URL)."""

    url: str


class ChatCitationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    page_number: int
    chunk_id: int
    quoted_text: str


class ReflectionRequest(BaseModel):
    text: str


class ReflectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int
    document_title: str | None = None
    text: str
    starred: bool
    updated_at: datetime


class DraftOut(BaseModel):
    draft: str


class ThinkRequest(BaseModel):
    mode: str  # quiz (what_if | push_back arrive in C3)


class QuizQuestionOut(BaseModel):
    """A quiz question as shown to the reader — no answer revealed."""

    prompt: str
    options: list[str]
    difficulty: str


class ThinkExchangeOut(BaseModel):
    id: int
    document_id: int
    mode: str
    questions: list[QuizQuestionOut] | None = None  # quiz
    prompt: str | None = None  # what_if question / push_back opening


class QuizGradeRequest(BaseModel):
    answers: list[int]
    confidences: list[str] | None = None


class ThinkRespondRequest(BaseModel):
    text: str
    stance: str | None = None  # push_back: "hold" | "changed"


class MovesSummaryOut(BaseModel):
    counts: dict[str, int]  # move -> how many times, across everything
    total: int


class ThinkSetup(BaseModel):
    """Editable extra instruction per Think mode (its flavor)."""

    quiz: str = ""
    what_if: str = ""
    push_back: str = ""


class PersonaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    key: str
    label: str
    focus: str
    position: int


class PersonaCreate(BaseModel):
    key: str
    label: str
    focus: str


class PersonaUpdate(BaseModel):
    label: str | None = None
    focus: str | None = None


class ReaderSummaryOut(BaseModel):
    """A persona-specific grounded summary with its citations."""

    model_config = ConfigDict(from_attributes=True)

    persona: str
    summary: str
    citations: list[ChatCitationOut] | None
    created_at: datetime


class InboxItemOut(BaseModel):
    """A pending (or reviewed) candidate in the inbox."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    source_id: int | None
    kind: str
    external_url: str
    title: str | None
    published_date: date | None
    summary: str | None
    status: str
    document_id: int | None
    discovered_at: datetime


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    kind: str
    config: str
    enabled: bool
    include_keywords: str | None
    exclude_keywords: str | None
    last_polled_at: datetime | None
    created_at: datetime


class SourceCreate(BaseModel):
    kind: str  # 'rss' | 'arxiv' | 'url'
    config: str
    name: str | None = None
    include_keywords: str | None = None
    exclude_keywords: str | None = None


class PollResult(BaseModel):
    sources_polled: int
    new_items: int
    errors: list[str]  # "source name: reason" for any source that failed


class ChatAnswerOut(BaseModel):
    """A grounded answer plus its citations and what the call cost."""

    answer: str
    declined: bool  # True when the answer isn't in the document
    citations: list[ChatCitationOut]
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    latency_ms: int
    trace_id: int
