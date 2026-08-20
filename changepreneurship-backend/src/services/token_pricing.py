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
PER_MILLION_TOKENS = 1_000_000
RATE_REQUIREMENT = "finite positive number with non-zero per-token cost"


def is_valid_rate(value: str | None) -> bool:
    """Return whether a configured rate can produce a billable token cost."""
    try:
        parsed = float(value) if value is not None else math.nan
    except (TypeError, ValueError):
        return False
    return (
        math.isfinite(parsed)
        and parsed > 0
        and parsed / PER_MILLION_TOKENS > 0
    )


def _rate(name: str) -> float | None:
    raw = os.getenv(name)
    if raw in (None, ""):
        return None
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be a {RATE_REQUIREMENT}") from exc
    if not is_valid_rate(raw):
        raise ValueError(f"{name} must be a {RATE_REQUIREMENT}")
    return value


def configured() -> bool:
    try:
        return (
            _rate(INPUT_RATE_ENV) is not None
            and _rate(OUTPUT_RATE_ENV) is not None
        )
    except ValueError:
        return False


def estimate_tokens(text: str, *, framing_tokens: int = 0) -> int:
    """Hard upper bound for byte-fallback tokenizers plus fixed chat framing."""
    if framing_tokens < 0:
        raise ValueError("framing_tokens must not be negative")
    # A byte-level fallback cannot emit more content tokens than UTF-8 bytes.
    # Callers add a separate bound for their fixed role/header/priming shape.
    return max(1, len((text or "").encode("utf-8")) + framing_tokens)


def cost_eur(input_tokens: int, output_tokens: int) -> float:
    input_rate = _rate(INPUT_RATE_ENV)
    output_rate = _rate(OUTPUT_RATE_ENV)
    if input_rate is None or output_rate is None:
        raise RuntimeError("Token pricing is not configured")
    return (
        (max(0, input_tokens) * input_rate)
        + (max(0, output_tokens) * output_rate)
    ) / PER_MILLION_TOKENS


def quote(
    text: str,
    max_output_tokens: int,
    *,
    framing_tokens: int = 0,
) -> Dict[str, int | float]:
    input_tokens = estimate_tokens(text, framing_tokens=framing_tokens)
    return {
        "input_tokens": input_tokens,
        "output_tokens": max(0, max_output_tokens),
        "actual_cost_eur": cost_eur(input_tokens, max_output_tokens),
    }
