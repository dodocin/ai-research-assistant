"""A deterministic grounded-chat model for tests and offline dev.

No API key, no network. It fakes the one behaviour the plumbing cares about:

- If any passage shares a meaningful word with the question, it "answers" by
  quoting the first such passage — producing a real Citation back to its page.
- If nothing matches (or the question contains the marker ``[UNANSWERABLE]``),
  it declines with the exact decline sentence.

Real answer quality is Claude's job; this just lets us test retrieval → answer
→ citation → trace wiring without spending tokens.
"""

from collections.abc import Iterator

from radar.llm.base import (
    DECLINE_TEXT,
    AnswerComplete,
    ChatModel,
    Citation,
    GroundedAnswer,
    Passage,
    StreamEvent,
    TextDelta,
    Usage,
)

_USAGE = Usage(input_tokens=100, output_tokens=20)


class FakeChatModel(ChatModel):
    def __init__(self) -> None:
        self.model_name = "fake-chat"

    def _grounded(self, text: str, citations: list[Citation], declined: bool) -> GroundedAnswer:
        return GroundedAnswer(
            text=text,
            citations=citations,
            usage=_USAGE,
            cost_usd=0.0,
            latency_ms=1,
            model_name=self.model_name,
            declined=declined,
        )

    def answer(self, question: str, passages: list[Passage]) -> GroundedAnswer:
        if "[UNANSWERABLE]" not in question and passages:
            words = {w for w in question.lower().split() if len(w) > 3}
            for passage in passages:
                if any(w in passage.text.lower() for w in words):
                    span = passage.text.strip()[:80]
                    citation = Citation(
                        page_number=passage.page_number,
                        chunk_id=passage.chunk_id,
                        quoted_text=span,
                    )
                    return self._grounded(f"According to the document: {span}", [citation], False)

        return self._grounded(DECLINE_TEXT, [], True)

    def summarize(self, focus: str, passages: list[Passage]) -> GroundedAnswer:
        lens = focus[:24]
        if not passages:
            return self._grounded(f"[{lens}] No content to summarize.", [], False)
        first = passages[0]
        span = first.text.strip()[:80]
        citation = Citation(
            page_number=first.page_number, chunk_id=first.chunk_id, quoted_text=span
        )
        # The lens text is echoed so tests can tell distinct personas apart.
        return self._grounded(f"[{lens}] {span}", [citation], False)

    def draft_from_reflection(self, reflection: str) -> str:
        # Keeps the user's words exactly (the benchmark for the real model too).
        return reflection.strip()

    def answer_stream(self, question: str, passages: list[Passage]) -> Iterator[StreamEvent]:
        answer = self.answer(question, passages)
        # Emit the text in a couple of chunks to exercise streaming consumers.
        words = answer.text.split(" ")
        midpoint = len(words) // 2 or len(words)
        yield TextDelta(text=" ".join(words[:midpoint]) + (" " if midpoint < len(words) else ""))
        if midpoint < len(words):
            yield TextDelta(text=" ".join(words[midpoint:]))
        yield AnswerComplete(answer=answer)
