"""Indexing: turn a document's pages into embedded, searchable chunks."""

from radar.index.service import IndexResult, ensure_document_indexed, index_document

__all__ = ["IndexResult", "ensure_document_indexed", "index_document"]
