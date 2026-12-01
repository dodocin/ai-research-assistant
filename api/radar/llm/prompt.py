"""Build the grounded-chat request: the system prompt and the content blocks.

The grounding comes from two things working together:

1. A system prompt that tells the model to answer *only* from the passages,
   cite them, and decline when the answer isn't there.
2. Each passage sent as a ``document`` content block with ``citations`` enabled.
   Claude then returns its answer split into spans, and every cited span carries
   the exact source text and which passage it came from — so a citation can't
   point at text that isn't really in the source.

Kept separate from the Anthropic client so the prompt can be read, tested and
tuned without touching transport code.
"""

from typing import Any

from radar.llm.base import DECLINE_TEXT, Passage

SYSTEM_PROMPT = (
    "You answer questions about a document using only the passages provided. "
    "Ground every claim in those passages and cite them. Do not use outside "
    "knowledge or guess. If the passages do not contain the answer, reply with "
    f"exactly this sentence and nothing else: {DECLINE_TEXT} "
    "Keep answers concise and factual."
)


def build_documents(passages: list[Passage]) -> list[dict[str, Any]]:
    """One citations-enabled document block per passage, in order.

    The position in this list is the ``document_index`` Claude reports back in
    each citation, which is how we map a cited span to its page and chunk.
    """
    return [
        {
            "type": "document",
            "source": {"type": "text", "media_type": "text/plain", "data": p.text},
            "title": f"Passage from page {p.page_number}",
            "citations": {"enabled": True},
        }
        for p in passages
    ]


def build_user_content(question: str, passages: list[Passage]) -> list[dict[str, Any]]:
    """Document blocks first (so they're cacheable), then the question."""
    return [*build_documents(passages), {"type": "text", "text": f"Question: {question}"}]


# Reader-specific summaries (M6): same grounding/citation rules, different lens.
# The ``focus`` text comes from the user-editable Persona (see radar/persona.py).
DRAFT_SYSTEM_PROMPT = (
    "You lightly polish a reader's personal reflection into a short draft post they "
    "could publish. Keep THEIR words, voice, and claims — fix only grammar and flow. "
    "Do not add new ideas, invent facts, or inflate. Return only the draft text."
)


def summary_system_prompt(focus: str) -> str:
    return (
        "You summarize a document for a specific reader using ONLY the provided "
        "passages. Ground every claim in them and cite. Do not use outside knowledge. "
        f"{focus} Keep it to 3-6 concrete, specific sentences."
    )
