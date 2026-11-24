"""Chunking: slice page text into passages that never lose their page number.

Why chunk at all? A whole page is too coarse to search precisely — the answer to
a question is usually a paragraph, not a page — and too big for the embedding
model's input window. So we cut each page into overlapping windows of a few
sentences.

Why overlap? A fact can straddle a cut. A small overlap (carry the tail of one
chunk into the head of the next) means a sentence split down the middle still
lives intact inside at least one chunk.

The one rule that matters downstream: every chunk remembers the page it came
from. That page number is what the chat will cite in M3.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class PageChunk:
    """One passage, tagged with the 1-based page it was cut from."""

    page_number: int
    text: str


def _split_text(text: str, max_chars: int, overlap: int) -> list[str]:
    """Greedy windows of ~max_chars, preferring to break on whitespace."""
    text = text.strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]

    chunks: list[str] = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + max_chars, n)
        if end < n:
            # Back up to the last whitespace so we don't slice a word in half.
            window = text[start:end]
            cut = window.rfind(" ")
            if cut > max_chars // 2:  # only if it doesn't shrink the chunk too much
                end = start + cut
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= n:
            break
        start = max(end - overlap, start + 1)  # step forward, keeping an overlap
    return chunks


def chunk_pages(
    pages: list[tuple[int, str]],
    *,
    max_chars: int = 1000,
    overlap: int = 200,
) -> list[PageChunk]:
    """Turn ``(page_number, text)`` pairs into page-tagged passages.

    Empty or whitespace-only pages contribute nothing. Chunks are returned in
    reading order (page by page), ready to be embedded and indexed.
    """
    result: list[PageChunk] = []
    for page_number, text in pages:
        for piece in _split_text(text, max_chars=max_chars, overlap=overlap):
            result.append(PageChunk(page_number=page_number, text=piece))
    return result
