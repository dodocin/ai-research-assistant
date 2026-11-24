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


class ChatCitationOut(BaseModel):
    page_number: int
    chunk_id: int
    quoted_text: str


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
