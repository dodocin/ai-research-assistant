"""Database layer: SQLAlchemy models, engine and session.

One Postgres database (with pgvector) holds documents, pages, chunks, vectors
and traces. Schema changes are versioned as Alembic migrations.
"""
