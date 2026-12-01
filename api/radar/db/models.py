"""ORM models.

M1 introduces the two foundational tables:

- ``documents`` — one row per ingested thing (PDF, and later URL/arXiv/RSS),
  with the metadata and a content hash for de-duplication.
- ``pages``     — one row per page, holding that page's extracted text. Keeping
  text tied to its page number is what makes page-level citations possible.

Later milestones add ``chunks``/embeddings (M2) and ``traces`` (M3).
"""

from datetime import date, datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from radar.db.base import Base

# The embedding size the ``chunks.embedding`` column is fixed to. bge-small-en
# emits 384 numbers per vector. Changing model to one with a different size is a
# migration, not just a config flip — which is why each chunk also records the
# model and dimension that produced it (see ``Chunk``).
EMBEDDING_DIMENSION = 384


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
    # A cheap model fills these in after ingest (M5). JSON list of topic tags
    # works on both Postgres and SQLite.
    summary: Mapped[str | None] = mapped_column(Text)
    tags: Mapped[list[str] | None] = mapped_column(JSON)

    pages: Mapped[list["Page"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="Page.page_number",
    )
    chunks: Mapped[list["Chunk"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="Chunk.chunk_index",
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


class Chunk(Base):
    """A passage cut from a page, with its embedding for vector search (M2).

    ``model_name`` and ``dimension`` travel with every row on purpose: vectors
    from different models are not comparable, so a later model switch means
    re-embedding — and recording what produced each vector turns that switch
    into one clean command instead of detective work.
    """

    __tablename__ = "chunks"
    __table_args__ = (
        UniqueConstraint("document_id", "chunk_index", name="uq_chunks_document_index"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    page_number: Mapped[int] = mapped_column(Integer)  # which page it came from
    chunk_index: Mapped[int] = mapped_column(Integer)  # 0-based order within the document
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIMENSION))
    model_name: Mapped[str] = mapped_column(String(128))
    dimension: Mapped[int] = mapped_column(Integer)

    document: Mapped["Document"] = relationship(back_populates="chunks")


class Source(Base):
    """A curated source you subscribe to (M5). Nothing is ingested unless you
    added its source — polling only ever pulls from these.

    kind: 'rss' (feed url), 'arxiv' (a query like 'cat:cs.CL'), or 'url' (a
    single page to drop in). Keyword filters narrow what a source contributes.
    """

    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(256))
    kind: Mapped[str] = mapped_column(String(16))
    config: Mapped[str] = mapped_column(String(1024))  # feed url / arxiv query / page url
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    include_keywords: Mapped[str | None] = mapped_column(String(512))  # comma-separated
    exclude_keywords: Mapped[str | None] = mapped_column(String(512))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_polled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    items: Mapped[list["InboxItem"]] = relationship(back_populates="source")


class InboxItem(Base):
    """A candidate discovered by polling, awaiting your review (M5).

    Polling inserts items as 'pending'. You 'admit' one (it gets ingested +
    becomes a document) or 'skip' it. external_url is unique — the dedup key.
    """

    __tablename__ = "inbox_items"
    __table_args__ = (UniqueConstraint("external_url", name="uq_inbox_external_url"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("sources.id", ondelete="SET NULL"), index=True
    )
    kind: Mapped[str] = mapped_column(String(8))  # 'pdf' | 'url' — how to ingest on admit
    external_url: Mapped[str] = mapped_column(String(1024))
    title: Mapped[str | None] = mapped_column(String(512))
    published_date: Mapped[date | None] = mapped_column()
    summary: Mapped[str | None] = mapped_column(Text)  # feed abstract, for triage
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending|admitted|skipped
    document_id: Mapped[int | None] = mapped_column(Integer)  # set when admitted
    discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    source: Mapped["Source | None"] = relationship(back_populates="items")


class Reflection(Base):
    """The reader's own "What changes for me?" note per document (M6).

    One per document. Starrable, and the raw material for the Insights page and
    Obsidian export. This is the user's words — the app never overwrites them.
    """

    __tablename__ = "reflections"
    __table_args__ = (UniqueConstraint("document_id", name="uq_reflections_document"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    text: Mapped[str] = mapped_column(Text)
    starred: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    document: Mapped["Document"] = relationship()


class Setting(Base):
    """A small key→value store for user-editable app settings (M6), e.g. the
    extra instructions that steer each Think mode's flavor."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text)


class Persona(Base):
    """A reader lens for summaries (M6), editable by the user. ``focus`` is the
    instruction that steers the summary; seeded with engineer/pm/executive but
    fully observable and editable in Settings."""

    __tablename__ = "personas"

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(32), unique=True)
    label: Mapped[str] = mapped_column(String(64))
    focus: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ReaderSummary(Base):
    """A persona-specific, grounded summary of a document (M6), cached so we
    don't pay to regenerate it. Citations are stored as JSON next to the text."""

    __tablename__ = "reader_summaries"
    __table_args__ = (
        UniqueConstraint("document_id", "persona", name="uq_reader_summary_doc_persona"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    persona: Mapped[str] = mapped_column(String(32))  # engineer | pm | executive
    summary: Mapped[str] = mapped_column(Text)
    citations: Mapped[list[dict[str, object]] | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ThinkExchange(Base):
    """One active-reading exchange on a document (M6): quiz, what_if, push_back.

    ``content`` holds the generated material (questions + keys, a scenario, or a
    debate transcript) and ``state`` the reader's inputs/answers — both JSON so
    each mode can shape its own payload. ``score`` is set for graded quizzes.
    """

    __tablename__ = "think_exchanges"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    mode: Mapped[str] = mapped_column(String(16))  # quiz | what_if | push_back
    content: Mapped[dict[str, object]] = mapped_column(JSON)
    state: Mapped[dict[str, object] | None] = mapped_column(JSON)
    score: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    moves: Mapped[list["ThinkingMove"]] = relationship(
        back_populates="exchange", cascade="all, delete-orphan"
    )


class ThinkingMove(Base):
    """A thinking move the reader made, justified by their own quoted words (M6).

    Fixed vocabulary of moves; each row must quote the words that earned it. A
    chart over these (never a score) is the only "game" surface by default.
    """

    __tablename__ = "thinking_moves"

    id: Mapped[int] = mapped_column(primary_key=True)
    exchange_id: Mapped[int] = mapped_column(
        ForeignKey("think_exchanges.id", ondelete="CASCADE"), index=True
    )
    move: Mapped[str] = mapped_column(String(32))
    quote: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    exchange: Mapped["ThinkExchange"] = relationship(back_populates="moves")


class Trace(Base):
    """One logged model call: tokens, cost and latency (M3).

    Every grounded-chat answer writes a row here, which is how the system
    reports cost per question and, later, powers the cost/quality page (M7).
    """

    __tablename__ = "traces"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    operation: Mapped[str] = mapped_column(String(32))  # 'chat' for now
    model_name: Mapped[str] = mapped_column(String(128))
    document_id: Mapped[int | None] = mapped_column(Integer)  # not an FK: traces outlive docs
    question: Mapped[str] = mapped_column(Text)
    input_tokens: Mapped[int] = mapped_column(Integer)
    output_tokens: Mapped[int] = mapped_column(Integer)
    cost_usd: Mapped[float] = mapped_column(Float)
    latency_ms: Mapped[int] = mapped_column(Integer)
    declined: Mapped[bool] = mapped_column(Boolean)
    citation_count: Mapped[int] = mapped_column(Integer)
