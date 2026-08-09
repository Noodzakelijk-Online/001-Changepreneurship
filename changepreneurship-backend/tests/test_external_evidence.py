import base64
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from src.utils.external_evidence import (
    ExternalEvidenceValidationError,
    FUTURE_TIMESTAMP_SKEW_SECONDS,
    MAX_EXTERNAL_EVIDENCE_AGE_SECONDS,
    NON_TECHNICAL_TASK_FIELDS,
    validate_external_evidence as _validate_external_evidence,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = {
    "provider": REPO_ROOT / "docs/evidence/provider-verification-template.json",
    "deployment": REPO_ROOT / "docs/evidence/deployment-verification-template.json",
    "stripe": REPO_ROOT / "docs/evidence/stripe-verification-template.json",
    "non_technical_user": REPO_ROOT / "docs/evidence/non-technical-user-result-template.json",
}
RUNBOOKS = {
    "provider": REPO_ROOT / "docs/PROVIDER_VERIFICATION_RUNBOOK.md",
    "deployment": REPO_ROOT / "docs/DEPLOYMENT_VERIFICATION_RUNBOOK.md",
    "stripe": REPO_ROOT / "docs/STRIPE_VERIFICATION_RUNBOOK.md",
    "non_technical_user": REPO_ROOT / "docs/NON_TECHNICAL_USER_VALIDATION.md",
}
RUNBOOK_EVIDENCE_PATHS = {
    "provider": r"C:\approved-evidence\provider.json",
    "deployment": r"C:\approved-evidence\deployment.json",
    "stripe": r"C:\approved-evidence\stripe.json",
    "non_technical_user": r"C:\approved-evidence\non-technical-user.json",
}
TRUSTED_COMMIT_SHAS = {
    "provider": "a" * 40,
    "deployment": "b" * 40,
    "stripe": "c" * 40,
    "non_technical_user": "d" * 40,
}
TEST_MAX_AGE_SECONDS = 60


def _fresh_timestamp(offset: timedelta = timedelta()) -> str:
    observed_at = datetime.now(timezone.utc) + offset
    return observed_at.isoformat(timespec="seconds").replace("+00:00", "Z")


def validate_external_evidence(kind, record):
    """Exercise performed fixtures with explicit trusted test context."""
    if record.get("external_proof_performed") is True:
        return _validate_external_evidence(
            kind,
            record,
            expected_commit_sha=TRUSTED_COMMIT_SHAS[kind],
            max_age_seconds=TEST_MAX_AGE_SECONDS,
        )
    return _validate_external_evidence(kind, record)


def _base64url_json(value):
    encoded = base64.urlsafe_b64encode(
        json.dumps(value, separators=(",", ":")).encode("utf-8")
    )
    return encoded.rstrip(b"=").decode("ascii")


def _synthetic_secret_values():
    private_key_label = "PRIVATE" + " KEY"
    github_integration_tokens = tuple(
        pytest.param("gh" + token_type + "_" + "a" * 36, id=test_id)
        for token_type, test_id in (
            ("o", "github-oauth-token"),
            ("u", "github-user-token"),
            ("s", "github-server-token"),
            ("r", "github-refresh-token"),
        )
    )
    return (
        pytest.param("gh" + "p_" + "a" * 37, id="github-classic-pat"),
        *github_integration_tokens,
        pytest.param(
            "github" + "_pat_" + "a" * 83,
            id="github-fine-grained-pat",
        ),
        pytest.param(
            "xox" + "b-" + "1" * 12 + "-" + "a" * 24,
            id="slack-xox-token",
        ),
        pytest.param(
            "x" + "app-1-" + "A" * 12 + "-" + "1" * 12 + "-" + "a" * 32,
            id="slack-app-token",
        ),
        pytest.param(
            ".".join(
                (
                    _base64url_json({"alg": "HS256", "typ": "JWT"}),
                    _base64url_json({"sub": "synthetic-evidence"}),
                    "s" * 43,
                )
            ),
            id="compact-jwt",
        ),
        pytest.param(
            f"-----BEGIN {private_key_label}-----\n"
            + "A" * 64
            + f"\n-----END {private_key_label}-----",
            id="pem-private-key",
        ),
    )


@pytest.mark.parametrize("kind,path", TEMPLATES.items())
def test_unperformed_templates_are_safe_without_trusted_context(kind, path):
    record = json.loads(path.read_text(encoding="utf-8"))
    _validate_external_evidence(kind, record)
    assert record["external_proof_performed"] is False


def test_non_technical_template_preallocates_the_exact_protocol_task_contract():
    record = json.loads(TEMPLATES["non_technical_user"].read_text(encoding="utf-8"))

    assert record["commit_sha"] is None
    assert [task["task_number"] for task in record["tasks"]] == list(range(1, 17))
    assert all(set(task) == NON_TECHNICAL_TASK_FIELDS for task in record["tasks"])


@pytest.mark.parametrize("kind,path", RUNBOOKS.items())
def test_performed_evidence_runbooks_supply_trusted_sha_and_freshness(kind, path):
    runbook = path.read_text(encoding="utf-8")
    command_marker = f"python validate_external_evidence.py {kind} "

    assert runbook.count(command_marker) == 1
    command_offset = runbook.index(command_marker)
    block_start = runbook.rfind("```powershell", 0, command_offset)
    block_end = runbook.index("```", command_offset)
    assert block_start >= 0
    command_block = runbook[block_start:block_end]
    expected_invocation = (
        f"python validate_external_evidence.py {kind} "
        f"{RUNBOOK_EVIDENCE_PATHS[kind]} `\n"
        "  --expected-commit-sha $TrustedCommitSha `\n"
        "  --max-age-seconds 86400"
    )

    assert (
        "$TrustedCommitSha = "
        "(Read-Host 'Trusted exact candidate commit SHA').Trim()"
    ) in command_block
    assert command_block.count("$TrustedCommitSha =") == 1
    assert (
        "if ($TrustedCommitSha -cnotmatch '^[0-9a-f]{40}$') "
        "{ throw 'Invalid commit SHA' }"
    ) in command_block
    assert expected_invocation in command_block

    normalized_runbook = " ".join(runbook.split())
    assert (
        "Obtain the SHA from the trusted release record and independently confirm it is"
        in normalized_runbook
    )
    assert "never copy it from the evidence being validated" in normalized_runbook


def test_unperformed_non_technical_evidence_rejects_a_commit_claim():
    record = json.loads(TEMPLATES["non_technical_user"].read_text(encoding="utf-8"))
    record["commit_sha"] = TRUSTED_COMMIT_SHAS["non_technical_user"]

    with pytest.raises(ExternalEvidenceValidationError, match="requires commit_sha"):
        _validate_external_evidence("non_technical_user", record)


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("api_key", "redacted"),
        ("notes", "sk_live_this_must_never_be_evidence"),
        ("raw_response", {"ok": True}),
        ("notes", "Bearer abc.def.ghi"),
    ),
)
def test_external_evidence_rejects_sensitive_fields_and_secret_shaped_values(field, value):
    record = json.loads(TEMPLATES["provider"].read_text(encoding="utf-8"))
    record[field] = value

    with pytest.raises(ExternalEvidenceValidationError):
        validate_external_evidence("provider", record)


@pytest.mark.parametrize(
    "secret_value",
    (
        "sk-proj-" + "x" * 32,
        "sk-svcacct-" + "x" * 32,
        "sk-ant-api03-" + "x" * 32,
        "AIza" + "x" * 35,
        "postgresql://evidence-user:" + "unsafe-password@db.example/evidence",
        "api_key=" + "x" * 32,
    ),
)
def test_external_evidence_rejects_modern_provider_and_url_credentials(
    secret_value,
):
    record = _performed_provider_record()
    record["model"] = secret_value

    with pytest.raises(ExternalEvidenceValidationError, match="Secret-shaped"):
        validate_external_evidence("provider", record)


def test_external_evidence_scans_string_items_nested_directly_in_lists():
    record = _performed_deployment_record()
    record["known_warnings"] = ["Bearer " + "x" * 32]

    with pytest.raises(ExternalEvidenceValidationError, match="Secret-shaped"):
        validate_external_evidence("deployment", record)


@pytest.mark.parametrize("secret_value", _synthetic_secret_values())
@pytest.mark.parametrize("placement", ("free_text", "list_string"))
def test_external_evidence_rejects_high_confidence_secret_families(
    secret_value,
    placement,
):
    record = _performed_deployment_record()
    if placement == "free_text":
        record["rollback_readiness"] = "Sanitized observation: " + secret_value
    else:
        record["known_warnings"] = ["Sanitized observation: " + secret_value]

    with pytest.raises(ExternalEvidenceValidationError, match="Secret-shaped"):
        validate_external_evidence("deployment", record)


@pytest.mark.parametrize(
    "safe_value",
    (
        pytest.param("gh" + "p_" + "a" * 35, id="github-body-below-minimum"),
        pytest.param(
            "github" + "_pat_" + "a" * 35,
            id="github-fine-grained-body-below-minimum",
        ),
        pytest.param(
            "prefix" + "gh" + "p_" + "a" * 40,
            id="github-prefix-inside-larger-word",
        ),
        pytest.param(
            "prefix" + "github" + "_pat_" + "a" * 40,
            id="github-fine-grained-prefix-inside-larger-word",
        ),
        pytest.param("xox" + "b-" + "a" * 9, id="short-slack-like-label"),
        pytest.param("x" + "app-1-short-label", id="short-slack-app-label"),
        pytest.param(
            ".".join(("eyJ" + "a" * 10, "documentation", "short")),
            id="jwt-like-documentation",
        ),
        pytest.param(
            "-----BEGIN " + "PUBLIC KEY-----",
            id="pem-public-key-marker",
        ),
    ),
)
def test_external_evidence_allows_adjacent_non_secret_text(safe_value):
    record = _performed_deployment_record()
    record["known_warnings"] = [safe_value]

    validate_external_evidence("deployment", record)


def test_external_evidence_cannot_claim_performed_while_placeholders_remain():
    record = json.loads(TEMPLATES["stripe"].read_text(encoding="utf-8"))
    record["external_proof_performed"] = True

    with pytest.raises(ExternalEvidenceValidationError, match="placeholders"):
        validate_external_evidence("stripe", record)


def _performed_provider_record():
    return {
        "commit_sha": "a" * 40,
        "deployed_artifact_identifier": "sha256:" + "a" * 64,
        "timestamp_utc": _fresh_timestamp(),
        "provider": "groq",
        "model": "approved-model",
        "request_type": "metered_insights_report",
        "operation_reference": "sha256:" + "b" * 64,
        "consent_present": True,
        "credits_reserved": True,
        "quoted_credit_amount": 2,
        "reserved_credit_amount": 2,
        "settled_credit_amount": 1,
        "prior_credit_balance": 10,
        "resulting_credit_balance": 9,
        "provider_invocation_count": 1,
        "reservation_count": 1,
        "settlement_count": 1,
        "retry_attempted": False,
        "retry_evidence_reference": None,
        "result_category": "success",
        "usage_metadata": {
            "input_tokens": 120,
            "output_tokens": 30,
            "total_tokens": 150,
        },
        "settlement_reference": "sha256:" + "c" * 64,
        "settlement_result": "settled_once",
        "cleanup_revocation_status": "temporary_key_revoked",
        "external_proof_performed": True,
    }


def _performed_deployment_record():
    return {
        "commit_sha": "b" * 40,
        "deployment_identifier": "release-candidate-17",
        "environment_identifier": "authorized-staging",
        "timestamp_utc": _fresh_timestamp(),
        "service_image_versions": {
            service: "sha256:" + digit * 64
            for service, digit in (
                ("postgres", "1"),
                ("redis", "2"),
                ("clamav", "3"),
                ("backend", "4"),
                ("action-worker", "5"),
                ("notification-reminder-worker", "6"),
                ("frontend", "7"),
                ("caddy", "8"),
            )
        },
        "migration_revision": "credit_purchase_reversals",
        "stripe_identity_gate_result": "passed: zero unresolved identities",
        "health_readiness_results": {
            "liveness": "passed",
            "readiness": "passed",
        },
        "critical_path_result": "passed",
        "backup_restore_result": "passed",
        "security_header_result": "passed",
        "worker_status": {
            "action_worker": "healthy",
            "notification_reminder_worker": "healthy",
            "malware_scanner": "healthy",
        },
        "known_warnings": [],
        "rollback_readiness": "verified",
        "operator_identifier": "operator-pseudonym",
        "external_proof_performed": True,
    }


def _performed_stripe_case(
    *,
    evidence_digit,
    event_types,
    event_digits,
    object_digit,
    expected_delta,
    prior_status,
    resulting_status,
    prior_balance,
    resulting_balance,
):
    return {
        "outcome": "PASS",
        "reason": None,
        "evidence_reference": "sha256:" + evidence_digit * 64,
        "risk_acceptance_reference": None,
        "event_types": event_types,
        "event_references": ["sha256:" + digit * 64 for digit in event_digits],
        "object_reference": "sha256:" + object_digit * 64,
        "expected_credit_delta": expected_delta,
        "observed_credit_delta": resulting_balance - prior_balance,
        "prior_status": prior_status,
        "resulting_status": resulting_status,
        "prior_credit_balance": prior_balance,
        "resulting_credit_balance": resulting_balance,
        "replay_count": max(2, len(event_types) * 2),
        "replay_result": "PASS",
    }


def _performed_stripe_record():
    return {
        "commit_sha": "c" * 40,
        "deployed_artifact_identifier": "sha256:" + "c" * 64,
        "stripe_mode": "test",
        "event_type": "checkout.session.completed",
        "event_id_reference": "sha256:" + "d" * 64,
        "checkout_intent_reference": "sha256:" + "e" * 64,
        "webhook_signature_verified": True,
        "expected_purchased_credits": 10,
        "prior_credit_balance": 3,
        "resulting_credit_balance": 13,
        "idempotency_replay_result": _performed_stripe_case(
            evidence_digit="1",
            event_types=["checkout.session.completed"],
            event_digits=["d"],
            object_digit="e",
            expected_delta=10,
            prior_status="OPEN",
            resulting_status="CREDITED",
            prior_balance=3,
            resulting_balance=13,
        ),
        "delayed_or_out_of_order_result": _performed_stripe_case(
            evidence_digit="2",
            event_types=[
                "checkout.session.completed",
                "checkout.session.expired",
            ],
            event_digits=["3", "4"],
            object_digit="e",
            expected_delta=0,
            prior_status="CREDITED",
            resulting_status="CREDITED",
            prior_balance=13,
            resulting_balance=13,
        ),
        "refund_lifecycle_result": _performed_stripe_case(
            evidence_digit="5",
            event_types=["refund.created", "refund.updated"],
            event_digits=["6", "7"],
            object_digit="8",
            expected_delta=-4,
            prior_status="CREDITED",
            resulting_status="PARTIALLY_REVERSED",
            prior_balance=13,
            resulting_balance=9,
        ),
        "dispute_funds_result": _performed_stripe_case(
            evidence_digit="9",
            event_types=[
                "charge.dispute.created",
                "charge.dispute.funds_withdrawn",
                "charge.dispute.funds_reinstated",
            ],
            event_digits=["a", "b", "c"],
            object_digit="d",
            expected_delta=0,
            prior_status="PARTIALLY_REVERSED",
            resulting_status="PARTIALLY_REVERSED",
            prior_balance=9,
            resulting_balance=9,
        ),
        "timestamp_utc": _fresh_timestamp(),
        "cleanup_result": "test_resources_removed",
        "external_proof_performed": True,
    }


def _performed_non_technical_record():
    tasks = []
    for task_number in range(1, 17):
        tasks.append({
            "task_number": task_number,
            "task_attempted": True,
            "completed_without_assistance": True,
            "time_taken_seconds": 30,
            "confusing_text": "",
            "misleading_state": "",
            "missing_explanation": "",
            "unexpected_error": "",
            "needed_developer_assistance": False,
            "severity": "none",
            "evidence_reference": "",
            "tester_recommendation": "No change requested.",
        })
    return {
        "commit_sha": "d" * 40,
        "tester_identifier": "independent-tester-pseudonym",
        "independent_non_technical_confirmed": True,
        "timestamp_utc": _fresh_timestamp(),
        "environment_identifier": "authorized-disposable-test-environment",
        "tasks": tasks,
        "acceptance_summary": "PASS",
        "developer_assistance_required": False,
        "final_recommendation": "The protocol passed without assistance.",
        "external_proof_performed": True,
    }


@pytest.mark.parametrize(
    ("kind", "factory"),
    (
        ("provider", _performed_provider_record),
        ("deployment", _performed_deployment_record),
        ("stripe", _performed_stripe_record),
        ("non_technical_user", _performed_non_technical_record),
    ),
)
def test_completed_external_evidence_requires_and_accepts_exact_contract(kind, factory):
    validate_external_evidence(kind, factory())

    record = factory()
    record["unreviewed_extra"] = "must not silently enter release evidence"
    with pytest.raises(ExternalEvidenceValidationError, match="unexpected fields"):
        validate_external_evidence(kind, record)


@pytest.mark.parametrize(
    ("kind", "factory"),
    (
        ("provider", _performed_provider_record),
        ("deployment", _performed_deployment_record),
        ("stripe", _performed_stripe_record),
        ("non_technical_user", _performed_non_technical_record),
    ),
)
def test_performed_evidence_requires_trusted_sha_and_freshness_context(kind, factory):
    record = factory()

    with pytest.raises(ExternalEvidenceValidationError, match="expected_commit_sha"):
        _validate_external_evidence(kind, record)

    with pytest.raises(ExternalEvidenceValidationError, match="max_age_seconds"):
        _validate_external_evidence(
            kind,
            record,
            expected_commit_sha=TRUSTED_COMMIT_SHAS[kind],
        )


@pytest.mark.parametrize(
    ("kind", "factory"),
    (
        ("provider", _performed_provider_record),
        ("non_technical_user", _performed_non_technical_record),
    ),
)
def test_performed_evidence_rejects_wrong_trusted_commit_sha(kind, factory):
    with pytest.raises(ExternalEvidenceValidationError, match="does not match"):
        _validate_external_evidence(
            kind,
            factory(),
            expected_commit_sha="f" * 40,
            max_age_seconds=TEST_MAX_AGE_SECONDS,
        )


def test_performed_evidence_rejects_stale_timestamp():
    record = _performed_provider_record()
    record["timestamp_utc"] = _fresh_timestamp(
        -timedelta(seconds=TEST_MAX_AGE_SECONDS + 30)
    )

    with pytest.raises(ExternalEvidenceValidationError, match="older than"):
        _validate_external_evidence(
            "provider",
            record,
            expected_commit_sha=TRUSTED_COMMIT_SHAS["provider"],
            max_age_seconds=TEST_MAX_AGE_SECONDS,
        )


def test_performed_evidence_rejects_timestamp_beyond_future_clock_skew():
    record = _performed_deployment_record()
    record["timestamp_utc"] = _fresh_timestamp(
        timedelta(seconds=FUTURE_TIMESTAMP_SKEW_SECONDS + 30)
    )

    with pytest.raises(ExternalEvidenceValidationError, match="future"):
        _validate_external_evidence(
            "deployment",
            record,
            expected_commit_sha=TRUSTED_COMMIT_SHAS["deployment"],
            max_age_seconds=TEST_MAX_AGE_SECONDS,
        )


@pytest.mark.parametrize(
    "max_age_seconds",
    (0, MAX_EXTERNAL_EVIDENCE_AGE_SECONDS + 1),
)
def test_performed_evidence_rejects_unbounded_freshness_window(max_age_seconds):
    with pytest.raises(ExternalEvidenceValidationError, match="between 1"):
        _validate_external_evidence(
            "provider",
            _performed_provider_record(),
            expected_commit_sha=TRUSTED_COMMIT_SHAS["provider"],
            max_age_seconds=max_age_seconds,
        )


@pytest.mark.parametrize(
    "invalid_sha",
    ("ABC", "A" * 40, "a" * 39, "a" * 41, " " + "a" * 40),
)
def test_completed_evidence_requires_exact_lowercase_commit_sha(invalid_sha):
    record = _performed_provider_record()
    record["commit_sha"] = invalid_sha

    with pytest.raises(ExternalEvidenceValidationError, match="commit_sha"):
        validate_external_evidence("provider", record)


@pytest.mark.parametrize(
    "timestamp",
    (
        "2026-08-08",
        "2026-08-08T10:11:12+01:00",
        "2026-13-08T10:11:12Z",
        "not-a-timestamp",
    ),
)
def test_completed_evidence_requires_rfc3339_utc_timestamp(timestamp):
    record = _performed_deployment_record()
    record["timestamp_utc"] = timestamp

    with pytest.raises(ExternalEvidenceValidationError, match="UTC timestamp"):
        validate_external_evidence("deployment", record)


def test_provider_evidence_enforces_consent_reservation_and_consistent_usage():
    for field in ("consent_present", "credits_reserved"):
        record = _performed_provider_record()
        record[field] = False
        expected = "consent" if field == "consent_present" else "credit reservation"
        with pytest.raises(ExternalEvidenceValidationError, match=expected):
            validate_external_evidence("provider", record)

    record = _performed_provider_record()
    record["usage_metadata"]["total_tokens"] = 151
    with pytest.raises(ExternalEvidenceValidationError, match="total_tokens"):
        validate_external_evidence("provider", record)

    record = _performed_provider_record()
    record["deployed_artifact_identifier"] = "mutable-latest"
    with pytest.raises(ExternalEvidenceValidationError, match="deployed_artifact"):
        validate_external_evidence("provider", record)

    record = _performed_provider_record()
    record["deployed_artifact_identifier"] = "revision:mutable-latest"
    with pytest.raises(ExternalEvidenceValidationError, match="deployed_artifact"):
        validate_external_evidence("provider", record)

    record = _performed_provider_record()
    record["operation_reference"] = "operation-17"
    with pytest.raises(ExternalEvidenceValidationError, match="operation_reference"):
        validate_external_evidence("provider", record)

    record = _performed_provider_record()
    record["reserved_credit_amount"] = 3
    with pytest.raises(ExternalEvidenceValidationError, match="quoted amount"):
        validate_external_evidence("provider", record)

    record = _performed_provider_record()
    record["retry_attempted"] = True
    with pytest.raises(ExternalEvidenceValidationError, match="retry_evidence"):
        validate_external_evidence("provider", record)

    record["retry_evidence_reference"] = "sha256:" + "d" * 64
    validate_external_evidence("provider", record)

    record["provider_invocation_count"] = 2
    with pytest.raises(ExternalEvidenceValidationError, match="exactly 1"):
        validate_external_evidence("provider", record)


def test_provider_evidence_accepts_partial_and_full_quote_settlement():
    record = _performed_provider_record()
    assert record["settled_credit_amount"] < record["reserved_credit_amount"]
    validate_external_evidence("provider", record)

    record["settled_credit_amount"] = record["reserved_credit_amount"]
    record["resulting_credit_balance"] = (
        record["prior_credit_balance"] - record["settled_credit_amount"]
    )
    validate_external_evidence("provider", record)


@pytest.mark.parametrize(
    ("settled_credit_amount", "expected_error"),
    ((-1, "cannot be negative"), (3, "between zero")),
)
def test_provider_evidence_rejects_settlement_outside_reserved_quote(
    settled_credit_amount,
    expected_error,
):
    record = _performed_provider_record()
    record["settled_credit_amount"] = settled_credit_amount

    with pytest.raises(ExternalEvidenceValidationError, match=expected_error):
        validate_external_evidence("provider", record)


def test_provider_evidence_balance_uses_final_settled_amount():
    record = _performed_provider_record()
    record["resulting_credit_balance"] = (
        record["prior_credit_balance"] - record["reserved_credit_amount"]
    )

    with pytest.raises(ExternalEvidenceValidationError, match="settlement outcome"):
        validate_external_evidence("provider", record)


@pytest.mark.parametrize(
    ("input_tokens", "output_tokens", "total_tokens"),
    ((0, 30, 30), (120, 0, 120), (0, 0, 0)),
)
def test_provider_success_requires_positive_input_and_output_usage(
    input_tokens,
    output_tokens,
    total_tokens,
):
    record = _performed_provider_record()
    record["usage_metadata"] = {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total_tokens,
    }

    with pytest.raises(ExternalEvidenceValidationError, match="positive input"):
        validate_external_evidence("provider", record)


def test_provider_success_requires_positive_settlement_and_failure_requires_refund():
    record = _performed_provider_record()
    record["settled_credit_amount"] = 0
    record["resulting_credit_balance"] = record["prior_credit_balance"]
    with pytest.raises(ExternalEvidenceValidationError, match="positive settled"):
        validate_external_evidence("provider", record)

    record = _performed_provider_record()
    record["result_category"] = "provider_5xx"
    with pytest.raises(ExternalEvidenceValidationError, match="full reserved-credit refund"):
        validate_external_evidence("provider", record)


def test_provider_success_cannot_omit_usage_and_counts_are_never_partial():
    record = _performed_provider_record()
    record["usage_metadata"] = {
        "input_tokens": None,
        "output_tokens": None,
        "total_tokens": None,
    }
    with pytest.raises(ExternalEvidenceValidationError, match="complete token"):
        validate_external_evidence("provider", record)

    record["result_category"] = "provider_5xx"
    record["settled_credit_amount"] = 0
    record["resulting_credit_balance"] = record["prior_credit_balance"]
    validate_external_evidence("provider", record)
    record["usage_metadata"]["input_tokens"] = 10
    with pytest.raises(ExternalEvidenceValidationError, match="all integers or all null"):
        validate_external_evidence("provider", record)


def test_deployment_evidence_requires_images_and_no_nested_placeholders():
    record = _performed_deployment_record()
    record["service_image_versions"] = {}
    with pytest.raises(ExternalEvidenceValidationError, match="service_image_versions"):
        validate_external_evidence("deployment", record)

    record = _performed_deployment_record()
    record["service_image_versions"]["backend"] = "latest"
    with pytest.raises(ExternalEvidenceValidationError, match="SHA-256"):
        validate_external_evidence("deployment", record)

    record = _performed_deployment_record()
    del record["service_image_versions"]["caddy"]
    with pytest.raises(ExternalEvidenceValidationError, match="missing required fields"):
        validate_external_evidence("deployment", record)

    record = _performed_deployment_record()
    record["worker_status"]["action_worker"] = "NOT_PERFORMED"
    with pytest.raises(ExternalEvidenceValidationError, match="placeholders"):
        validate_external_evidence("deployment", record)

    record = _performed_deployment_record()
    record["stripe_identity_gate_result"] = "NOT_PERFORMED"
    with pytest.raises(ExternalEvidenceValidationError, match="placeholder"):
        validate_external_evidence("deployment", record)


def test_stripe_evidence_requires_mode_signature_balances_and_supported_event():
    record = _performed_stripe_record()
    record["webhook_signature_verified"] = False
    with pytest.raises(ExternalEvidenceValidationError, match="verified webhook"):
        validate_external_evidence("stripe", record)

    record = _performed_stripe_record()
    record["resulting_credit_balance"] = None
    with pytest.raises(ExternalEvidenceValidationError, match="all be integers"):
        validate_external_evidence("stripe", record)

    record = _performed_stripe_record()
    record["stripe_mode"] = "unknown"
    with pytest.raises(ExternalEvidenceValidationError, match="test or live"):
        validate_external_evidence("stripe", record)

    record = _performed_stripe_record()
    record["event_type"] = "customer.created"
    with pytest.raises(ExternalEvidenceValidationError, match="checkout success"):
        validate_external_evidence("stripe", record)

    record = _performed_stripe_record()
    record["event_id_reference"] = "evt_raw_provider_identifier"
    with pytest.raises(ExternalEvidenceValidationError, match="SHA-256"):
        validate_external_evidence("stripe", record)

    record = _performed_stripe_record()
    record["checkout_intent_reference"] = "checkout-intent-17"
    with pytest.raises(ExternalEvidenceValidationError, match="checkout_intent_reference"):
        validate_external_evidence("stripe", record)

    record = _performed_stripe_record()
    record["checkout_intent_reference"] = (
        "pi_3Qx123456789_secret_thismustneverenterevidence"
    )
    with pytest.raises(ExternalEvidenceValidationError, match="Secret-shaped"):
        validate_external_evidence("stripe", record)

    record = _performed_stripe_record()
    record["deployed_artifact_identifier"] = "revision:mutable-latest"
    with pytest.raises(ExternalEvidenceValidationError, match="deployed_artifact"):
        validate_external_evidence("stripe", record)

    for field in (
        "idempotency_replay_result",
        "delayed_or_out_of_order_result",
        "refund_lifecycle_result",
        "dispute_funds_result",
    ):
        record = _performed_stripe_record()
        record[field]["outcome"] = "NOT_PERFORMED_WITH_APPROVED_RISK"
        record[field]["reason"] = "The authorized test account lacks this event."
        record[field]["risk_acceptance_reference"] = "sha256:" + "f" * 64
        for proof_field in (
            "evidence_reference",
            "object_reference",
            "expected_credit_delta",
            "observed_credit_delta",
            "prior_status",
            "resulting_status",
            "prior_credit_balance",
            "resulting_credit_balance",
            "replay_count",
            "replay_result",
        ):
            record[field][proof_field] = None
        record[field]["event_types"] = []
        record[field]["event_references"] = []
        validate_external_evidence("stripe", record)

        record[field]["risk_acceptance_reference"] = None
        with pytest.raises(ExternalEvidenceValidationError, match="risk_acceptance"):
            validate_external_evidence("stripe", record)

        record = _performed_stripe_record()
        record[field]["outcome"] = "unknown"
        with pytest.raises(ExternalEvidenceValidationError, match="outcome must be"):
            validate_external_evidence("stripe", record)


def test_stripe_case_results_require_auditable_proof_and_truthful_deltas():
    record = _performed_stripe_record()
    record["refund_lifecycle_result"]["evidence_reference"] = None
    with pytest.raises(ExternalEvidenceValidationError, match="evidence_reference"):
        validate_external_evidence("stripe", record)

    record = _performed_stripe_record()
    record["refund_lifecycle_result"]["observed_credit_delta"] = -3
    with pytest.raises(ExternalEvidenceValidationError, match="recorded balance change"):
        validate_external_evidence("stripe", record)

    record = _performed_stripe_record()
    record["refund_lifecycle_result"]["expected_credit_delta"] = -5
    with pytest.raises(ExternalEvidenceValidationError, match="expected credit deltas"):
        validate_external_evidence("stripe", record)

    record = _performed_stripe_record()
    record["refund_lifecycle_result"]["replay_result"] = "FAIL"
    with pytest.raises(ExternalEvidenceValidationError, match="replay result failed"):
        validate_external_evidence("stripe", record)

    record = _performed_stripe_record()
    record["refund_lifecycle_result"]["event_types"] = ["customer.created"]
    record["refund_lifecycle_result"]["event_references"] = [
        "sha256:" + "1" * 64
    ]
    with pytest.raises(ExternalEvidenceValidationError, match="unsupported Stripe"):
        validate_external_evidence("stripe", record)

    record = _performed_stripe_record()
    record["idempotency_replay_result"]["event_references"] = [
        "sha256:" + "f" * 64
    ]
    with pytest.raises(ExternalEvidenceValidationError, match="exact top-level"):
        validate_external_evidence("stripe", record)

    record = _performed_stripe_record()
    record["idempotency_replay_result"]["object_reference"] = (
        "sha256:" + "f" * 64
    )
    with pytest.raises(ExternalEvidenceValidationError, match="exact top-level"):
        validate_external_evidence("stripe", record)

    record = _performed_stripe_record()
    record["delayed_or_out_of_order_result"]["object_reference"] = (
        "sha256:" + "f" * 64
    )
    with pytest.raises(ExternalEvidenceValidationError, match="top-level checkout"):
        validate_external_evidence("stripe", record)


def test_stripe_case_failure_requires_reason_and_can_record_observed_mismatch():
    record = _performed_stripe_record()
    case = record["delayed_or_out_of_order_result"]
    case["outcome"] = "FAIL"
    case["reason"] = "The older terminal event incorrectly changed the balance."
    case["expected_credit_delta"] = 0
    case["observed_credit_delta"] = -1
    case["resulting_credit_balance"] = case["prior_credit_balance"] - 1
    case["replay_result"] = "FAIL"
    validate_external_evidence("stripe", record)

    case["reason"] = None
    with pytest.raises(ExternalEvidenceValidationError, match="reason is required"):
        validate_external_evidence("stripe", record)


def test_non_technical_evidence_requires_exact_unique_protocol_tasks():
    record = _performed_non_technical_record()
    record["tasks"][1]["task_number"] = 1
    with pytest.raises(ExternalEvidenceValidationError, match="task numbers"):
        validate_external_evidence("non_technical_user", record)

    record = _performed_non_technical_record()
    record["tasks"][0]["unexpected_field"] = True
    with pytest.raises(ExternalEvidenceValidationError, match="unexpected fields"):
        validate_external_evidence("non_technical_user", record)

    record = _performed_non_technical_record()
    record["tasks"][0]["severity"] = "unknown"
    with pytest.raises(ExternalEvidenceValidationError, match="severity"):
        validate_external_evidence("non_technical_user", record)


def test_non_technical_pass_rejects_assistance_incomplete_tasks_and_high_findings():
    record = _performed_non_technical_record()
    record["developer_assistance_required"] = True
    with pytest.raises(ExternalEvidenceValidationError, match="cannot require"):
        validate_external_evidence("non_technical_user", record)

    record = _performed_non_technical_record()
    record["tasks"][3]["completed_without_assistance"] = False
    with pytest.raises(ExternalEvidenceValidationError, match="all tasks"):
        validate_external_evidence("non_technical_user", record)

    record = _performed_non_technical_record()
    record["tasks"][7]["severity"] = "high"
    with pytest.raises(ExternalEvidenceValidationError, match="all tasks"):
        validate_external_evidence("non_technical_user", record)

    record = _performed_non_technical_record()
    record["acceptance_summary"] = "REMEDIATION_REQUIRED"
    record["tasks"][7]["severity"] = "high"
    validate_external_evidence("non_technical_user", record)


def test_external_evidence_cli_validates_completed_record(tmp_path):
    backend_root = Path(__file__).resolve().parents[1]
    record_path = tmp_path / "provider.json"
    record_path.write_text(json.dumps(_performed_provider_record()), encoding="utf-8")

    completed = subprocess.run(
        [
            sys.executable,
            "validate_external_evidence.py",
            "provider",
            str(record_path),
            "--expected-commit-sha",
            TRUSTED_COMMIT_SHAS["provider"],
            "--max-age-seconds",
            str(TEST_MAX_AGE_SECONDS),
        ],
        cwd=backend_root,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip() == (
        "valid provider schema/sanitization/context; external claims and provenance "
        "were not independently verified"
    )


def test_external_evidence_cli_validates_completed_non_technical_record(tmp_path):
    backend_root = Path(__file__).resolve().parents[1]
    record_path = tmp_path / "non-technical-user.json"
    record_path.write_text(
        json.dumps(_performed_non_technical_record()),
        encoding="utf-8",
    )

    completed = subprocess.run(
        [
            sys.executable,
            "validate_external_evidence.py",
            "non_technical_user",
            str(record_path),
            "--expected-commit-sha",
            TRUSTED_COMMIT_SHAS["non_technical_user"],
            "--max-age-seconds",
            str(TEST_MAX_AGE_SECONDS),
        ],
        cwd=backend_root,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip() == (
        "valid non_technical_user schema/sanitization/context; external claims and "
        "provenance were not independently verified"
    )


@pytest.mark.parametrize(
    ("trusted_args", "expected_error"),
    (
        ([], "expected_commit_sha"),
        (
            ["--expected-commit-sha", TRUSTED_COMMIT_SHAS["provider"]],
            "max_age_seconds",
        ),
    ),
)
def test_external_evidence_cli_rejects_performed_record_without_trusted_context(
    tmp_path,
    trusted_args,
    expected_error,
):
    backend_root = Path(__file__).resolve().parents[1]
    record_path = tmp_path / "provider.json"
    record_path.write_text(json.dumps(_performed_provider_record()), encoding="utf-8")

    completed = subprocess.run(
        [
            sys.executable,
            "validate_external_evidence.py",
            "provider",
            str(record_path),
            *trusted_args,
        ],
        cwd=backend_root,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )

    assert completed.returncode == 2
    assert expected_error in completed.stdout


def test_external_evidence_cli_accepts_safe_unperformed_template_without_context():
    backend_root = Path(__file__).resolve().parents[1]

    completed = subprocess.run(
        [
            sys.executable,
            "validate_external_evidence.py",
            "provider",
            str(TEMPLATES["provider"]),
        ],
        cwd=backend_root,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip() == (
        "valid unperformed provider schema/sanitization; no external proof was "
        "claimed or independently verified"
    )
