"""Provider-token pricing used to quote and settle attributable AI cost.

Production prices are configuration, not guesses.  A live provider call is
refused when its input/output EUR-per-million-token rates have not been set.
"""
from __future__ import annotations

import math
import os
from typing import Dict


INPUT_RATE_ENV = "LLM_INPUT_EUR_PER_M_TOKEN"
OUTPUT_RATE_ENV = "LLM_OUTPUT_EUR_PER_M_TOKEN"


def _rate(name: str) -> float | None:
    raw = os.getenv(name)
    if raw in (None, ""):
        return None
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be a positive number") from exc
    if value < 0:
        raise ValueError(f"{name} must not be negative")
    return value


def configured() -> bool:
    return _rate(INPUT_RATE_ENV) is not None and _rate(OUTPUT_RATE_ENV) is not None


def estimate_tokens(text: str) -> int:
    """Conservative, provider-neutral quote estimate before a request exists."""
    # Two characters per token deliberately over-reserves across common token
    # encodings; settlement then returns the unused portion to the founder.
    return max(1, math.ceil(len(text or "") / 2))


def cost_eur(input_tokens: int, output_tokens: int) -> float:
    input_rate = _rate(INPUT_RATE_ENV)
    output_rate = _rate(OUTPUT_RATE_ENV)
    if input_rate is None or output_rate is None:
        raise RuntimeError("Token pricing is not configured")
    return ((max(0, input_tokens) * input_rate) + (max(0, output_tokens) * output_rate)) / 1_000_000


def quote(text: str, max_output_tokens: int) -> Dict[str, int | float]:
    input_tokens = estimate_tokens(text)
    return {
        "input_tokens": input_tokens,
        "output_tokens": max(0, max_output_tokens),
        "actual_cost_eur": cost_eur(input_tokens, max_output_tokens),
    }
