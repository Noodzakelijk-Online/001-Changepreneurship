"""Operator role allowlist helper for privileged platform routes and UI."""
from __future__ import annotations

import os
import re

from flask import current_app, has_app_context

_POSITIVE_ID_RE = re.compile(r"[1-9][0-9]{0,18}")


def parse_operator_user_ids(raw: object) -> frozenset[int]:
    """Parse comma-separated positive operator user IDs cleanly."""
    if raw is None:
        return frozenset()
    if isinstance(raw, (set, frozenset, list, tuple)):
        values = []
        for item in raw:
            if type(item) is int and item > 0:
                values.append(item)
            elif isinstance(item, str) and _POSITIVE_ID_RE.fullmatch(item.strip()):
                values.append(int(item.strip()))
            else:
                raise ValueError(
                    "OPERATOR_USER_IDS must contain only positive integer user IDs"
                )
        return frozenset(values)

    if not isinstance(raw, str) or len(raw) > 10_000:
        raise ValueError("OPERATOR_USER_IDS must be a comma-separated ID list")

    stripped = raw.strip()
    if not stripped:
        return frozenset()

    values = []
    for item in stripped.split(","):
        token = item.strip()
        if not token:
            continue
        if not _POSITIVE_ID_RE.fullmatch(token):
            raise ValueError(
                "OPERATOR_USER_IDS must contain only comma-separated positive user IDs"
            )
        values.append(int(token))
    return frozenset(values)


def operator_user_ids() -> frozenset[int]:
    """Return configured operator user IDs without leaking environment details."""
    if has_app_context():
        configured = current_app.config.get("OPERATOR_USER_IDS")
        if isinstance(configured, (frozenset, set, list, tuple)):
            try:
                return parse_operator_user_ids(configured)
            except ValueError:
                return frozenset()
        if isinstance(configured, str):
            try:
                return parse_operator_user_ids(configured)
            except ValueError:
                return frozenset()
    try:
        return parse_operator_user_ids(os.getenv("OPERATOR_USER_IDS", ""))
    except ValueError:
        return frozenset()


def is_operator_user(user_id: int | None) -> bool:
    """Return True only when user_id is explicitly allowlisted as an operator."""
    if type(user_id) is not int or user_id <= 0:
        return False
    return user_id in operator_user_ids()
