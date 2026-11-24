"""ORM models.

M1 introduces the two foundational tables:

- ``documents`` — one row per ingested thing (PDF, and later URL/arXiv/RSS),
  with the metadata and a content hash for de-duplication.
- ``pages``     — one row per page, holding that page's extracted text. Keeping
  text tied to its page number is what makes page-level citations possible.

Later milestones add ``chunks``/embeddings (M2) and ``traces`` (M3).
"""

from datetime import date, datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from radar.db.base import Base


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str | None] = mapped_column(String(512))
    # Where it came from: 'pdf' for now; 'url' | 'arxiv' | 'rss' arrive in M5.
    source_type: Mapped[str] = mapped_column(String(16))
    # Original filename or URL.
    source: Mapped[str] = mapped_column(String(1024))
    authors: Mapped[str | None] = mapped_column(String(1024))
    published_date: Mapped[date | None] = mapped_column()
    page_count: Mapped[int] = mapped_column(Integer)
    # sha256 hex of the raw bytes — unique, so the same file isn't ingested twice.
    content_hash: Mapped[str] = mapped_column(String(64), unique=True)
    # Where the raw original file is kept (the source of truth we never mutate).
    storage_path: Mapped[str] = mapped_column(String(1024))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    pages: Mapped[list["Page"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="Page.page_number",
    )


class Page(Base):
    __tablename__ = "pages"
    __table_args__ = (
        UniqueConstraint("document_id", "page_number", name="uq_pages_document_page"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    page_number: Mapped[int] = mapped_column(Integer)  # 1-based
    text: Mapped[str] = mapped_column(Text)

    document: Mapped["Document"] = relationship(back_populates="pages")
