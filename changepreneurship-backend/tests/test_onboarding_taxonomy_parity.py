import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CHECKER_PATH = ROOT / "scripts" / "check_onboarding_taxonomy_parity.py"
SPEC = importlib.util.spec_from_file_location(
    "onboarding_taxonomy_checker", CHECKER_PATH
)
assert SPEC and SPEC.loader
checker = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = checker
SPEC.loader.exec_module(checker)


def test_repository_onboarding_regulatory_cases_are_in_parity():
    backend_cases = checker.load_cases(checker.BACKEND_CASES)
    frontend_cases = checker.load_cases(checker.FRONTEND_CASES)

    checker.require_parity(backend_cases, frontend_cases)
    assert len(backend_cases) == 36


def test_onboarding_regulatory_case_loader_rejects_duplicate_ids(tmp_path):
    fixture = tmp_path / "cases.json"
    fixture.write_text(
        json.dumps(
            [
                {"id": "duplicate", "text": "First", "expected": True},
                {"id": "duplicate", "text": "Second", "expected": False},
            ]
        ),
        encoding="utf-8",
    )

    with pytest.raises(checker.ContractError, match="duplicate id 'duplicate'"):
        checker.load_cases(fixture)


@pytest.mark.parametrize(
    ("payload", "message"),
    (
        ({}, "non-empty JSON array"),
        ([{"id": "case-a", "text": "Text"}], "must contain exactly"),
        (
            [{"id": "case-a", "text": "Text", "expected": 1}],
            "expected must be a boolean",
        ),
    ),
)
def test_onboarding_regulatory_case_loader_rejects_malformed_shape(
    tmp_path,
    payload,
    message,
):
    fixture = tmp_path / "cases.json"
    fixture.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(checker.ContractError, match=message):
        checker.load_cases(fixture)


def test_onboarding_regulatory_case_parity_reports_changed_case():
    backend = [{"id": "case-a", "text": "Original", "expected": True}]
    frontend = [{"id": "case-a", "text": "Changed", "expected": True}]

    with pytest.raises(checker.ContractError, match="changed: case-a"):
        checker.require_parity(backend, frontend)
