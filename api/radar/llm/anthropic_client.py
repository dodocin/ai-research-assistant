"""The real grounded-chat model: Claude via the Anthropic SDK.

Uses Anthropic's native citations: each passage goes in as a ``document`` block
with citations enabled, and the response comes back as text spans where cited
spans carry the exact quoted text and the index of the passage they came from.
We map that index back to the passage's page and chunk id.
"""

import time
from collections.abc import Iterator
from typing import Any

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
from radar.llm.pricing import cost_usd
from radar.llm.prompt import (
    DRAFT_SYSTEM_PROMPT,
    SYSTEM_PROMPT,
    build_user_content,
    summary_system_prompt,
)


class AnthropicChatModel(ChatModel):
    def __init__(
        self,
        api_key: str,
        model_name: str = "claude-opus-5-5",
        *,
        max_tokens: int = 1024,
        effort: str = "low",
    ) -> None:
        # Imported here so projects/tests that only use the fake model never
        # need the anthropic package imported.
        import anthropic

        self._client = anthropic.Anthropic(api_key=api_key)
        self.model_name = model_name
        self._max_tokens = max_tokens
        self._effort = effort

    def _request_kwargs(
        self, system: str, question: str, passages: list[Passage]
    ) -> dict[str, Any]:
        return {
            "model": self.model_name,
            "max_tokens": self._max_tokens,
            "system": system,
            "output_config": {"effort": self._effort},
            "messages": [{"role": "user", "content": build_user_content(question, passages)}],
        }

    def _parse(
        self, content: Any, usage_obj: Any, passages: list[Passage], latency_ms: int
    ) -> GroundedAnswer:
        text_parts: list[str] = []
        citations: list[Citation] = []
        for block in content:
            if block.type != "text":
                continue
            text_parts.append(block.text)
            for cit in getattr(block, "citations", None) or []:
                passage = passages[int(getattr(cit, "document_index", 0))]
                citations.append(
                    Citation(
                        page_number=passage.page_number,
                        chunk_id=passage.chunk_id,
                        quoted_text=getattr(cit, "cited_text", ""),
                    )
                )

        text = "".join(text_parts).strip()
        usage = Usage(input_tokens=usage_obj.input_tokens, output_tokens=usage_obj.output_tokens)
        return GroundedAnswer(
            text=text,
            citations=citations,
            usage=usage,
            cost_usd=cost_usd(self.model_name, usage),
            latency_ms=latency_ms,
            model_name=self.model_name,
            declined=text.startswith(DECLINE_TEXT),
        )

    def answer(self, question: str, passages: list[Passage]) -> GroundedAnswer:
        started = time.monotonic()
        kwargs = self._request_kwargs(SYSTEM_PROMPT, question, passages)
        response = self._client.messages.create(**kwargs)
        latency_ms = int((time.monotonic() - started) * 1000)
        return self._parse(response.content, response.usage, passages, latency_ms)

    def draft_from_reflection(self, reflection: str) -> str:
        kwargs: dict[str, Any] = {
            "model": self.model_name,
            "max_tokens": self._max_tokens,
            "system": DRAFT_SYSTEM_PROMPT,
            "output_config": {"effort": self._effort},
            "messages": [{"role": "user", "content": reflection}],
        }
        response = self._client.messages.create(**kwargs)
        return "".join(b.text for b in response.content if b.type == "text").strip()

    def answer_stream(self, question: str, passages: list[Passage]) -> Iterator[StreamEvent]:
        started = time.monotonic()
        kwargs = self._request_kwargs(SYSTEM_PROMPT, question, passages)
        with self._client.messages.stream(**kwargs) as stream:
            for text in stream.text_stream:
                yield TextDelta(text=text)
            final = stream.get_final_message()
        latency_ms = int((time.monotonic() - started) * 1000)
        yield AnswerComplete(answer=self._parse(final.content, final.usage, passages, latency_ms))

    def summarize(self, focus: str, passages: list[Passage]) -> GroundedAnswer:
        started = time.monotonic()
        kwargs = self._request_kwargs(
            summary_system_prompt(focus),
            "Summarize this document for the specified reader.",
            passages,
        )
        response = self._client.messages.create(**kwargs)
        latency_ms = int((time.monotonic() - started) * 1000)
        return self._parse(response.content, response.usage, passages, latency_ms)
