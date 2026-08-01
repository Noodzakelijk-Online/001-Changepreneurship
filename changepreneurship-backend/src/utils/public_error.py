"""Exact-match allowlisting for founder-facing domain errors.

Routes may preserve a validation or conflict message only when the complete
message is present in an explicit, finite allowlist. Prefix, suffix, regex, and
substring matching are intentionally unsupported so provider, database, and
caller-derived details cannot accidentally become public.
"""
from __future__ import annotations

from collections.abc import Collection


def public_error_message(
    error: BaseException,
    allowed_messages: Collection[str],
    fallback: str,
) -> str:
    """Return an exact allowlisted exception message or a stable fallback."""
    try:
        candidate = str(error)
    except Exception:
        return fallback
    return candidate if candidate in allowed_messages else fallback
