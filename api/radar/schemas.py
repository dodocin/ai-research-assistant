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
