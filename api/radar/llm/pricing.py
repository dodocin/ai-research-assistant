"""Token pricing, so every answer can report what it cost.

Prices are USD per million tokens, from the Anthropic model table (Nov 2026).
Cost per question is part of the M3 checkpoint, so this lives next to the client
rather than being hand-computed at the call site.
"""

from radar.llm.base import Usage

# model_name -> (input $/Mtok, output $/Mtok)
_PRICES: dict[str, tuple[float, float]] = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-opus-5": (5.00, 25.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}


def cost_usd(model_name: str, usage: Usage) -> float:
    """Dollar cost of a call. Unknown models cost 0.0 (and should be added here)."""
    input_price, output_price = _PRICES.get(model_name, (0.0, 0.0))
    return (
        usage.input_tokens / 1_000_000 * input_price
        + usage.output_tokens / 1_000_000 * output_price
    )
