"""Shape checks for venture readiness, independent of storage and HTTP.

Do not turn malformed retained data into an empty (apparently unblocked)
dimension. No status vocabulary or business threshold is defined here.
"""

import json


class ReadinessDataError(RuntimeError):
    """Retained readiness data needs review before it can inform a decision."""


def validate_dimension_payload(payload):
    """Reject shapes the decision consumers cannot safely interpret."""
    if not isinstance(payload, dict):
        raise ValueError("Readiness dimensions must be JSON objects")
    for field in ("status", "confidence"):
        if field in payload and not isinstance(payload[field], str):
            raise ValueError("Readiness status and confidence must be strings")
    if "blocker_flag" in payload and not isinstance(payload["blocker_flag"], bool):
        raise ValueError("Readiness blocker flags must be booleans")
    return payload


def validate_dimension_updates(dimensions, allowed_dimensions):
    """Validate the entire recognized patch before any model is mutated.

    Unknown dimension names retain the existing ignored-field behavior.
    Explicit empty objects remain valid; null/false/zero/empty strings are not
    equivalent to an intentional empty object.
    """
    if not isinstance(dimensions, dict):
        raise ValueError("Readiness dimensions must be a JSON object")
    return {
        name: validate_dimension_payload(payload)
        for name, payload in dimensions.items()
        if name in allowed_dimensions
    }


def decode_dimension(value):
    """Read an object or refuse; never repair, erase or disclose its contents."""
    try:
        payload = json.loads(value)
        return validate_dimension_payload(payload)
    except (TypeError, ValueError) as exc:
        raise ReadinessDataError("Venture guidance needs review") from exc
