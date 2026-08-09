"""Validate repository-controlled boundaries for external-evidence JSON."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.utils.external_evidence import (
    MAX_EXTERNAL_EVIDENCE_AGE_SECONDS,
    REQUIRED_FIELDS,
    ExternalEvidenceValidationError,
    validate_external_evidence,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=sorted(REQUIRED_FIELDS))
    parser.add_argument("record", type=Path)
    parser.add_argument(
        "--expected-commit-sha",
        help=(
            "trusted exact candidate SHA; required when the record marks external "
            "proof performed"
        ),
    )
    parser.add_argument(
        "--max-age-seconds",
        type=int,
        help=(
            "trusted freshness window for performed evidence (1 through "
            f"{MAX_EXTERNAL_EVIDENCE_AGE_SECONDS} seconds)"
        ),
    )
    args = parser.parse_args()

    try:
        record = json.loads(args.record.read_text(encoding="utf-8"))
        validate_external_evidence(
            args.kind,
            record,
            expected_commit_sha=args.expected_commit_sha,
            max_age_seconds=args.max_age_seconds,
        )
    except (OSError, json.JSONDecodeError, ExternalEvidenceValidationError) as exc:
        print(f"invalid: {exc}")
        return 2

    if record["external_proof_performed"] is True:
        print(
            f"valid {args.kind} schema/sanitization/context; external claims and "
            "provenance were not independently verified"
        )
    else:
        print(
            f"valid unperformed {args.kind} schema/sanitization; no external proof "
            "was claimed or independently verified"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
