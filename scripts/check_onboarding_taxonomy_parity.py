#!/usr/bin/env python3
"""Fail when backend and frontend onboarding regulatory cases drift."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKEND_CASES = (
    ROOT / "changepreneurship-backend" / "tests" / "onboarding_regulatory_cases.json"
)
FRONTEND_CASES = (
    ROOT
    / "changepreneurship-enhanced"
    / "src"
    / "pages"
    / "onboarding-regulatory-cases.json"
)
CASE_KEYS = {"id", "text", "expected"}


class ContractError(ValueError):
    """Raised when a taxonomy fixture is malformed or the copies drift."""


def _display_path(path: Path) -> Path:
    try:
        return path.relative_to(ROOT)
    except ValueError:
        return path


def load_cases(path: Path) -> list[dict[str, Any]]:
    display_path = _display_path(path)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ContractError(f"cannot load {display_path}: {exc}") from exc

    if not isinstance(payload, list) or not payload:
        raise ContractError(f"{display_path} must contain a non-empty JSON array")

    case_ids: set[str] = set()
    for index, case in enumerate(payload):
        location = f"{display_path}[{index}]"
        if not isinstance(case, dict) or set(case) != CASE_KEYS:
            raise ContractError(f"{location} must contain exactly {sorted(CASE_KEYS)}")
        if not isinstance(case["id"], str) or not case["id"].strip():
            raise ContractError(f"{location}.id must be a non-empty string")
        if case["id"] in case_ids:
            raise ContractError(f"{display_path} has duplicate id {case['id']!r}")
        case_ids.add(case["id"])
        if not isinstance(case["text"], str) or not case["text"].strip():
            raise ContractError(f"{location}.text must be a non-empty string")
        if type(case["expected"]) is not bool:
            raise ContractError(f"{location}.expected must be a boolean")

    return payload


def require_parity(
    backend_cases: list[dict[str, Any]],
    frontend_cases: list[dict[str, Any]],
) -> None:
    if backend_cases == frontend_cases:
        return

    backend_by_id = {case["id"]: case for case in backend_cases}
    frontend_by_id = {case["id"]: case for case in frontend_cases}
    missing = sorted(backend_by_id.keys() - frontend_by_id.keys())
    extra = sorted(frontend_by_id.keys() - backend_by_id.keys())
    changed = sorted(
        case_id
        for case_id in backend_by_id.keys() & frontend_by_id.keys()
        if backend_by_id[case_id] != frontend_by_id[case_id]
    )
    details = []
    if missing:
        details.append(f"missing in frontend: {', '.join(missing)}")
    if extra:
        details.append(f"extra in frontend: {', '.join(extra)}")
    if changed:
        details.append(f"changed: {', '.join(changed)}")
    if not details:
        details.append("case order differs")
    raise ContractError("onboarding regulatory case drift (" + "; ".join(details) + ")")


def main() -> int:
    try:
        backend_cases = load_cases(BACKEND_CASES)
        frontend_cases = load_cases(FRONTEND_CASES)
        require_parity(backend_cases, frontend_cases)
    except ContractError as exc:
        print(f"Onboarding taxonomy parity failed: {exc}", file=sys.stderr)
        return 1

    print(f"Onboarding taxonomy parity passed: {len(backend_cases)} cases")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
