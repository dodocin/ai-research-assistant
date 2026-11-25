"""A deterministic tagger for tests and offline dev — no key, no network."""

import re

from radar.tag.base import Tagger, Tagging

_STOPWORDS = {"this", "that", "with", "from", "have", "about", "which", "their", "these"}


class FakeTagger(Tagger):
    def __init__(self) -> None:
        self.model_name = "fake-tagger"

    def tag(self, title: str, text: str) -> Tagging:
        sentence = re.split(r"(?<=[.!?])\s", text.strip())[0] if text.strip() else ""
        summary = (sentence or title)[:160]

        seen: list[str] = []
        for word in re.findall(r"[a-zA-Z]{5,}", f"{title} {text}".lower()):
            if word not in _STOPWORDS and word not in seen:
                seen.append(word)
            if len(seen) >= 4:
                break
        return Tagging(summary=summary, tags=seen)
