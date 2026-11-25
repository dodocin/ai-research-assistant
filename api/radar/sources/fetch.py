"""The network layer for polling and admitting — kept separate and injectable
so the pollers and inbox stay testable without hitting the network.

Uses a generic client name in the User-Agent, never anything identifying.
"""

import httpx

_HEADERS = {"User-Agent": "ai-research-radar/0.1 (personal research reader)"}


def fetch_text(url: str, *, timeout: float = 30.0) -> str:
    resp = httpx.get(url, follow_redirects=True, timeout=timeout, headers=_HEADERS)
    resp.raise_for_status()
    return resp.text


def fetch_bytes(url: str, *, timeout: float = 60.0) -> bytes:
    resp = httpx.get(url, follow_redirects=True, timeout=timeout, headers=_HEADERS)
    resp.raise_for_status()
    return resp.content
