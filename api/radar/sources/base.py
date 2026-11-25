"""Shared types for sources and polling."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Candidate:
    """One item discovered from a source, before it enters the review inbox."""

    kind: str  # 'pdf' | 'url' — how it will be ingested if admitted
    external_url: str  # the dedup key: the article page or the PDF link
    title: str | None
    published_date: date | None
    summary: str | None  # feed abstract/excerpt, shown for triage
