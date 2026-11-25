"""The real tagger: a cheap Claude model (Haiku) that summarises and tags.

This is the cost-routing payoff — Haiku handles the high-volume, low-stakes
labelling while the Opus-class model stays reserved for grounded answers. It
asks for a small JSON object and parses it defensively (tagging is best-effort).
"""

import json
from typing import Any

from radar.tag.base import Tagger, Tagging

SYSTEM_PROMPT = (
    "You label documents for a research reading app. Given a title and an "
    "excerpt, reply with ONLY a JSON object of the form "
    '{"summary": "<=2 sentence plain summary", "tags": ["tag", ...]} with 3 to 6 '
    "short lowercase topic tags (e.g. 'llm', 'evaluation', 'robotics'). "
    "Output the JSON and nothing else."
)


def _parse_json(raw: str) -> dict[str, Any]:
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end == -1 or end < start:
        return {}
    try:
        parsed: Any = json.loads(raw[start : end + 1])
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


class AnthropicTagger(Tagger):
    def __init__(
        self,
        api_key: str,
        model_name: str = "claude-haiku-5-5",
        *,
        max_tokens: int = 400,
    ) -> None:
        import anthropic

        self._client = anthropic.Anthropic(api_key=api_key)
        self.model_name = model_name
        self._max_tokens = max_tokens

    def tag(self, title: str, text: str) -> Tagging:
        response = self._client.messages.create(
            model=self.model_name,
            max_tokens=self._max_tokens,
            system=SYSTEM_PROMPT,
            output_config={"effort": "low"},
            messages=[{"role": "user", "content": f"Title: {title}\n\nExcerpt:\n{text}"}],
        )
        raw = "".join(block.text for block in response.content if block.type == "text")
        data = _parse_json(raw)
        tags = [str(t).strip().lower() for t in data.get("tags", []) if str(t).strip()]
        return Tagging(summary=str(data.get("summary", "")).strip(), tags=tags[:8])
