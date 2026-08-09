"""Repository-controlled validation for sanitized external-evidence records.

Validation covers shape, sanitization, internal consistency, and—only when an
external proof is marked performed—trusted candidate/freshness context. It does
not contact or independently verify a provider, Stripe, a deployment, a tester,
an artifact, a receipt, a signature, or any other provenance system.
"""
from __future__ import annotations

import base64
import binascii
import json
import re
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta, timezone


REQUIRED_FIELDS = {
    "provider": {
        "commit_sha",
        "deployed_artifact_identifier",
        "timestamp_utc",
        "provider",
        "model",
        "request_type",
        "operation_reference",
        "consent_present",
        "credits_reserved",
        "quoted_credit_amount",
        "reserved_credit_amount",
        "settled_credit_amount",
        "prior_credit_balance",
        "resulting_credit_balance",
        "provider_invocation_count",
        "reservation_count",
        "settlement_count",
        "retry_attempted",
        "retry_evidence_reference",
        "result_category",
        "usage_metadata",
        "settlement_reference",
        "settlement_result",
        "cleanup_revocation_status",
        "external_proof_performed",
    },
    "deployment": {
        "commit_sha",
        "deployment_identifier",
        "environment_identifier",
        "timestamp_utc",
        "service_image_versions",
        "migration_revision",
        "stripe_identity_gate_result",
        "health_readiness_results",
        "critical_path_result",
        "backup_restore_result",
        "security_header_result",
        "worker_status",
        "known_warnings",
        "rollback_readiness",
        "operator_identifier",
        "external_proof_performed",
    },
    "stripe": {
        "commit_sha",
        "deployed_artifact_identifier",
        "stripe_mode",
        "event_type",
        "event_id_reference",
        "checkout_intent_reference",
        "webhook_signature_verified",
        "expected_purchased_credits",
        "prior_credit_balance",
        "resulting_credit_balance",
        "idempotency_replay_result",
        "delayed_or_out_of_order_result",
        "refund_lifecycle_result",
        "dispute_funds_result",
        "timestamp_utc",
        "cleanup_result",
        "external_proof_performed",
    },
    "non_technical_user": {
        "commit_sha",
        "tester_identifier",
        "independent_non_technical_confirmed",
        "timestamp_utc",
        "environment_identifier",
        "tasks",
        "acceptance_summary",
        "developer_assistance_required",
        "final_recommendation",
        "external_proof_performed",
    },
}

FORBIDDEN_KEY_FRAGMENTS = (
    "api_key",
    "password",
    "prompt",
    "raw_response",
    "founder_content",
    "card_data",
    "card_number",
    "webhook_secret",
    "signing_secret",
    "database_url",
)
SECRET_VALUE_PATTERN = re.compile(
    r"(?:"
    r"\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9_-]{8,}"
    r"|\bwhsec_[A-Za-z0-9_-]{8,}"
    r"|\bgsk_[A-Za-z0-9_-]{20,}"
    r"|\bsk-[A-Za-z0-9_-]{20,}"
    r"|\bAIza[0-9A-Za-z_-]{20,}"
    r"|\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"
    r"|\bBearer\s+[A-Za-z0-9._~+/-]{8,}=*"
    r"|\bBasic\s+[A-Za-z0-9+/]{12,}={0,2}"
    r"|\b[a-z][a-z0-9+.-]*://[^/\s@]+@"
    r"|\b(?:api[_-]?key|access[_-]?token|client[_-]?secret|password)"
    r"\s*[:=]\s*['\"]?[A-Za-z0-9._~+/-]{12,}"
    r")",
    re.IGNORECASE,
)
HIGH_CONFIDENCE_SECRET_VALUE_PATTERNS = (
    # GitHub classic and integration token bodies are bounded but may evolve.
    re.compile(
        r"(?<![A-Za-z0-9_])gh[pousr]_[A-Za-z0-9]{36,255}"
        r"(?![A-Za-z0-9_])"
    ),
    # Fine-grained personal access tokens use a distinct, high-confidence prefix.
    re.compile(
        r"(?<![A-Za-z0-9_])github_pat_[A-Za-z0-9_]{36,255}"
        r"(?![A-Za-z0-9_])"
    ),
    # Slack xox tokens vary by type and may contain several bounded segments.
    re.compile(
        r"(?<![A-Za-z0-9_])xox[abprs]-"
        r"[A-Za-z0-9]{10,48}(?:-[A-Za-z0-9]{10,48}){0,3}"
        r"(?![A-Za-z0-9-])"
    ),
    # Slack app-level tokens include a version, one to three IDs, and a secret.
    re.compile(
        r"(?<![A-Za-z0-9_])xapp-[0-9]+"
        r"(?:-[A-Za-z0-9]{8,48}){1,3}"
        r"-[A-Za-z0-9]{20,}"
        r"(?![A-Za-z0-9-])"
    ),
    # Standard encoded JWT fixtures are sensitive even when their JSON is redacted.
    re.compile(
        r"(?<![A-Za-z0-9_-])"
        r"eyJ[A-Za-z0-9_-]{5,}\.eyJ[A-Za-z0-9_-]{5,}\."
        r"[A-Za-z0-9_-]{16,}"
        r"(?![A-Za-z0-9_-])"
    ),
    # A private-key preamble is sufficient to keep key material out of evidence.
    re.compile(
        r"-----BEGIN (?:ENCRYPTED |RSA |DSA |EC |OPENSSH )?PRIVATE KEY-----"
    ),
    # Stripe intent client secrets must never be used as evidence references.
    re.compile(
        r"(?<![A-Za-z0-9_])(?:pi|seti)_[A-Za-z0-9]+_secret_"
        r"[A-Za-z0-9_-]{8,}(?![A-Za-z0-9_-])"
    ),
)
JWT_CANDIDATE_PATTERN = re.compile(
    r"(?<![A-Za-z0-9_-])"
    r"(?P<header>[A-Za-z0-9_-]{8,})\."
    r"(?P<payload>[A-Za-z0-9_-]{8,})\."
    r"(?P<signature>[A-Za-z0-9_-]*)"
    r"(?![A-Za-z0-9_-])"
)
PLACEHOLDER_VALUES = {
    "REQUIRED_AFTER_REAL_ACTION",
    "NOT_PERFORMED",
    "PENDING_EXTERNAL_ACTION",
}
COMMIT_SHA_PATTERN = re.compile(r"[0-9a-f]{40}")
UTC_TIMESTAMP_PATTERN = re.compile(
    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z"
)
MAX_EXTERNAL_EVIDENCE_AGE_SECONDS = 7 * 24 * 60 * 60
FUTURE_TIMESTAMP_SKEW_SECONDS = 5 * 60
HASHED_REFERENCE_PATTERN = re.compile(r"sha256:[0-9a-f]{64}")
USAGE_FIELDS = {"input_tokens", "output_tokens", "total_tokens"}
DEPLOYMENT_SERVICE_IMAGE_FIELDS = {
    "postgres",
    "redis",
    "clamav",
    "backend",
    "action-worker",
    "notification-reminder-worker",
    "frontend",
    "caddy",
}
DEPLOYMENT_HEALTH_FIELDS = {"liveness", "readiness"}
DEPLOYMENT_WORKER_FIELDS = {
    "action_worker",
    "notification_reminder_worker",
    "malware_scanner",
}
STRIPE_CHECKOUT_SUCCESS_EVENTS = {
    "checkout.session.completed",
    "checkout.session.async_payment_succeeded",
}
STRIPE_DELAYED_TERMINAL_EVENTS = {
    "checkout.session.async_payment_failed",
    "checkout.session.expired",
}
STRIPE_REFUND_EVENTS = {
    "refund.created",
    "refund.updated",
    "refund.failed",
    "charge.refunded",
}
STRIPE_DISPUTE_WORKFLOW_EVENTS = {
    "charge.dispute.created",
    "charge.dispute.updated",
    "charge.dispute.closed",
}
STRIPE_DISPUTE_FINANCIAL_EVENTS = {
    "charge.dispute.funds_withdrawn",
    "charge.dispute.funds_reinstated",
}
STRIPE_SUPPORTED_EVENTS = (
    STRIPE_CHECKOUT_SUCCESS_EVENTS
    | STRIPE_DELAYED_TERMINAL_EVENTS
    | STRIPE_REFUND_EVENTS
    | STRIPE_DISPUTE_WORKFLOW_EVENTS
    | STRIPE_DISPUTE_FINANCIAL_EVENTS
)
STRIPE_CASE_FIELDS = {
    "outcome",
    "reason",
    "evidence_reference",
    "risk_acceptance_reference",
    "event_types",
    "event_references",
    "object_reference",
    "expected_credit_delta",
    "observed_credit_delta",
    "prior_status",
    "resulting_status",
    "prior_credit_balance",
    "resulting_credit_balance",
    "replay_count",
    "replay_result",
}
STRIPE_CASE_RESULTS = {"PASS", "FAIL", "NOT_PERFORMED_WITH_APPROVED_RISK"}
STRIPE_CASE_NAMES = (
    "idempotency_replay_result",
    "delayed_or_out_of_order_result",
    "refund_lifecycle_result",
    "dispute_funds_result",
)
NON_TECHNICAL_TASK_FIELDS = {
    "task_number",
    "task_attempted",
    "completed_without_assistance",
    "time_taken_seconds",
    "confusing_text",
    "misleading_state",
    "missing_explanation",
    "unexpected_error",
    "needed_developer_assistance",
    "severity",
    "evidence_reference",
    "tester_recommendation",
}
NON_TECHNICAL_SEVERITIES = {"blocker", "high", "medium", "low", "none"}
NON_TECHNICAL_ACCEPTANCE_RESULTS = {"PASS", "FAIL", "REMEDIATION_REQUIRED"}


class ExternalEvidenceValidationError(ValueError):
    pass


def _walk(value, path: str = "$"):
    if isinstance(value, Mapping):
        for key, item in value.items():
            yield path, str(key), item
            yield from _walk(item, f"{path}.{key}")
    elif isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        for index, item in enumerate(value):
            yield path, f"[{index}]", item
            yield from _walk(item, f"{path}[{index}]")


def _contains_placeholder(value) -> bool:
    if isinstance(value, str):
        return value.strip() in PLACEHOLDER_VALUES
    if isinstance(value, Mapping):
        return any(_contains_placeholder(item) for item in value.values())
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return any(_contains_placeholder(item) for item in value)
    return False


def _decode_base64url_json(segment: str):
    padding = "=" * (-len(segment) % 4)
    decoded = base64.urlsafe_b64decode(segment + padding)
    return json.loads(decoded)


def _contains_compact_jwt(value: str) -> bool:
    for candidate in JWT_CANDIDATE_PATTERN.finditer(value):
        try:
            header = _decode_base64url_json(candidate.group("header"))
            payload = _decode_base64url_json(candidate.group("payload"))
        except (binascii.Error, UnicodeDecodeError, ValueError):
            continue
        if (
            isinstance(header, Mapping)
            and isinstance(header.get("alg"), str)
            and isinstance(payload, Mapping)
        ):
            return True
    return False


def _contains_secret_shaped_value(value: str) -> bool:
    return any(
        pattern.search(value) for pattern in HIGH_CONFIDENCE_SECRET_VALUE_PATTERNS
    ) or _contains_compact_jwt(value)


def _require_exact_fields(
    value: Mapping[str, object], expected: set[str], label: str
) -> None:
    actual = set(value)
    missing = sorted(expected - actual)
    unexpected = sorted(actual - expected)
    if missing:
        raise ExternalEvidenceValidationError(
            f"{label} is missing required fields: " + ", ".join(missing)
        )
    if unexpected:
        raise ExternalEvidenceValidationError(
            f"{label} contains unexpected fields: " + ", ".join(unexpected)
        )


def _require_mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise ExternalEvidenceValidationError(f"{label} must be an object")
    if any(not isinstance(key, str) or not key.strip() for key in value):
        raise ExternalEvidenceValidationError(
            f"{label} keys must be non-empty strings"
        )
    return value


def _require_bool(value: object, label: str) -> bool:
    if not isinstance(value, bool):
        raise ExternalEvidenceValidationError(f"{label} must be boolean")
    return value


def _require_string(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ExternalEvidenceValidationError(f"{label} must be a non-empty string")
    return value.strip()


def _require_text(value: object, label: str) -> str:
    if not isinstance(value, str):
        raise ExternalEvidenceValidationError(f"{label} must be a string")
    return value.strip()


def _require_integer(value: object, label: str, *, allow_none: bool = False):
    if allow_none and value is None:
        return None
    if not isinstance(value, int) or isinstance(value, bool):
        suffix = " or null" if allow_none else ""
        raise ExternalEvidenceValidationError(f"{label} must be an integer{suffix}")
    return value


def _require_utc_timestamp(value: object, label: str) -> datetime:
    timestamp = _require_string(value, label)
    if not UTC_TIMESTAMP_PATTERN.fullmatch(timestamp):
        raise ExternalEvidenceValidationError(f"{label} must be an RFC 3339 UTC timestamp")
    try:
        parsed = datetime.fromisoformat(timestamp[:-1] + "+00:00")
    except ValueError as exc:
        raise ExternalEvidenceValidationError(
            f"{label} must be an RFC 3339 UTC timestamp"
        ) from exc
    if parsed.tzinfo != timezone.utc:
        raise ExternalEvidenceValidationError(f"{label} must use UTC")
    return parsed


def _require_commit_sha(value: object, label: str = "commit_sha") -> str:
    if not isinstance(value, str) or not COMMIT_SHA_PATTERN.fullmatch(value):
        raise ExternalEvidenceValidationError(
            f"{label} must be the exact 40-character lowercase commit SHA"
        )
    return value


def _validate_trusted_performed_context(
    record: Mapping[str, object],
    *,
    expected_commit_sha: str | None,
    max_age_seconds: int | None,
) -> None:
    if expected_commit_sha is None:
        raise ExternalEvidenceValidationError(
            "performed evidence requires caller-supplied trusted "
            "expected_commit_sha context"
        )
    expected_sha = _require_commit_sha(
        expected_commit_sha,
        "expected_commit_sha",
    )
    observed_sha = _require_commit_sha(record.get("commit_sha"))
    if observed_sha != expected_sha:
        raise ExternalEvidenceValidationError(
            "commit_sha does not match the trusted expected commit SHA"
        )

    if max_age_seconds is None:
        raise ExternalEvidenceValidationError(
            "performed evidence requires caller-supplied max_age_seconds context"
        )
    max_age = _require_integer(max_age_seconds, "max_age_seconds")
    if not 1 <= max_age <= MAX_EXTERNAL_EVIDENCE_AGE_SECONDS:
        raise ExternalEvidenceValidationError(
            "max_age_seconds must be between 1 and "
            f"{MAX_EXTERNAL_EVIDENCE_AGE_SECONDS}"
        )

    observed_at = _require_utc_timestamp(
        record.get("timestamp_utc"),
        "timestamp_utc",
    )
    now_utc = datetime.now(timezone.utc)
    if observed_at > now_utc + timedelta(seconds=FUTURE_TIMESTAMP_SKEW_SECONDS):
        raise ExternalEvidenceValidationError(
            "timestamp_utc is too far in the future for the trusted clock"
        )
    if now_utc - observed_at > timedelta(seconds=max_age):
        raise ExternalEvidenceValidationError(
            "timestamp_utc is older than the trusted freshness window"
        )


def _require_completed_string(record: Mapping[str, object], field: str) -> str:
    value = _require_string(record.get(field), field)
    if value in PLACEHOLDER_VALUES:
        raise ExternalEvidenceValidationError(
            f"performed evidence cannot leave {field} as a placeholder"
        )
    return value


def _require_deployed_artifact_identifier(record: Mapping[str, object]) -> str:
    value = _require_completed_string(record, "deployed_artifact_identifier")
    if not HASHED_REFERENCE_PATTERN.fullmatch(value):
        raise ExternalEvidenceValidationError(
            "deployed_artifact_identifier must be sha256:<64 lowercase hex>"
        )
    return value


def _require_hashed_reference(value: object, label: str) -> str:
    reference = _require_string(value, label)
    if not HASHED_REFERENCE_PATTERN.fullmatch(reference):
        raise ExternalEvidenceValidationError(
            f"{label} must be a lowercase SHA-256 reference"
        )
    return reference


def _require_nonnegative_integer(value: object, label: str) -> int:
    number = _require_integer(value, label)
    if number < 0:
        raise ExternalEvidenceValidationError(f"{label} cannot be negative")
    return number


def _validate_provider(record: Mapping[str, object], performed: bool) -> None:
    _require_string(
        record.get("deployed_artifact_identifier"),
        "deployed_artifact_identifier",
    )
    _require_string(record.get("provider"), "provider")
    _require_string(record.get("model"), "model")
    _require_string(record.get("request_type"), "request_type")
    _require_string(record.get("operation_reference"), "operation_reference")
    _require_bool(record.get("consent_present"), "consent_present")
    _require_bool(record.get("credits_reserved"), "credits_reserved")
    credit_fields = {
        field: _require_integer(record.get(field), field, allow_none=True)
        for field in (
            "quoted_credit_amount",
            "reserved_credit_amount",
            "settled_credit_amount",
            "prior_credit_balance",
            "resulting_credit_balance",
            "provider_invocation_count",
            "reservation_count",
            "settlement_count",
        )
    }
    retry_attempted = _require_bool(record.get("retry_attempted"), "retry_attempted")
    retry_reference = record.get("retry_evidence_reference")
    if retry_reference is not None:
        _require_string(retry_reference, "retry_evidence_reference")
    _require_string(record.get("result_category"), "result_category")
    _require_string(record.get("settlement_reference"), "settlement_reference")
    _require_string(record.get("settlement_result"), "settlement_result")
    _require_string(
        record.get("cleanup_revocation_status"), "cleanup_revocation_status"
    )
    usage = _require_mapping(record.get("usage_metadata"), "usage_metadata")
    _require_exact_fields(usage, USAGE_FIELDS, "usage_metadata")
    token_values = {
        field: _require_integer(
            usage.get(field), f"usage_metadata.{field}", allow_none=True
        )
        for field in USAGE_FIELDS
    }
    if any(value is not None and value < 0 for value in token_values.values()):
        raise ExternalEvidenceValidationError("usage token counts cannot be negative")
    if all(value is not None for value in token_values.values()):
        if token_values["total_tokens"] != (
            token_values["input_tokens"] + token_values["output_tokens"]
        ):
            raise ExternalEvidenceValidationError(
                "usage_metadata.total_tokens must equal input_tokens plus output_tokens"
            )
    elif any(value is not None for value in token_values.values()):
        raise ExternalEvidenceValidationError(
            "usage token counts must be all integers or all null"
        )

    if not performed:
        return
    _require_commit_sha(record.get("commit_sha"))
    _require_utc_timestamp(record.get("timestamp_utc"), "timestamp_utc")
    _require_deployed_artifact_identifier(record)
    _require_hashed_reference(record.get("operation_reference"), "operation_reference")
    _require_hashed_reference(
        record.get("settlement_reference"), "settlement_reference"
    )
    if str(record["provider"]).strip().lower() != "groq":
        raise ExternalEvidenceValidationError(
            "performed provider evidence must use the current metered provider"
        )
    if str(record["request_type"]).strip() != "metered_insights_report":
        raise ExternalEvidenceValidationError(
            "performed provider evidence must use the metered insights request path"
        )
    for field in (
        "model",
        "result_category",
        "settlement_result",
        "cleanup_revocation_status",
    ):
        _require_completed_string(record, field)
    if record["consent_present"] is not True:
        raise ExternalEvidenceValidationError(
            "performed provider evidence requires explicit consent"
        )
    if record["credits_reserved"] is not True:
        raise ExternalEvidenceValidationError(
            "performed provider evidence requires a pre-provider credit reservation"
        )
    if any(value is None for value in credit_fields.values()):
        raise ExternalEvidenceValidationError(
            "performed provider evidence requires quote, reservation, settlement, "
            "balance, and boundary-count integers"
        )
    quoted = _require_nonnegative_integer(
        credit_fields["quoted_credit_amount"], "quoted_credit_amount"
    )
    reserved = _require_nonnegative_integer(
        credit_fields["reserved_credit_amount"], "reserved_credit_amount"
    )
    settled = _require_nonnegative_integer(
        credit_fields["settled_credit_amount"], "settled_credit_amount"
    )
    prior_balance = _require_nonnegative_integer(
        credit_fields["prior_credit_balance"], "prior_credit_balance"
    )
    resulting_balance = _require_nonnegative_integer(
        credit_fields["resulting_credit_balance"], "resulting_credit_balance"
    )
    if quoted <= 0 or reserved <= 0 or quoted != reserved:
        raise ExternalEvidenceValidationError(
            "performed provider evidence requires one positive quoted amount equal "
            "to the reserved credit amount"
        )
    if settled > reserved:
        raise ExternalEvidenceValidationError(
            "settled_credit_amount must be between zero and reserved_credit_amount"
        )
    if prior_balance < reserved:
        raise ExternalEvidenceValidationError(
            "prior_credit_balance cannot be lower than reserved_credit_amount"
        )
    for field in (
        "provider_invocation_count",
        "reservation_count",
        "settlement_count",
    ):
        if credit_fields[field] != 1:
            raise ExternalEvidenceValidationError(
                f"{field} must be exactly 1 for the one-call verification record"
            )
    if retry_attempted:
        _require_hashed_reference(retry_reference, "retry_evidence_reference")
    elif retry_reference is not None:
        raise ExternalEvidenceValidationError(
            "retry_evidence_reference must be null when retry_attempted is false"
        )
    result_category = str(record["result_category"]).strip().lower()
    expected_balance = prior_balance - settled
    if resulting_balance != expected_balance:
        raise ExternalEvidenceValidationError(
            "resulting_credit_balance does not match the recorded settlement outcome"
        )
    if result_category == "success":
        if any(value is None for value in token_values.values()):
            raise ExternalEvidenceValidationError(
                "successful provider evidence requires complete token usage metadata"
            )
        if (
            token_values["input_tokens"] <= 0
            or token_values["output_tokens"] <= 0
            or token_values["total_tokens"] <= 0
        ):
            raise ExternalEvidenceValidationError(
                "successful provider evidence requires positive input and output "
                "token usage"
            )
        if settled <= 0:
            raise ExternalEvidenceValidationError(
                "successful provider evidence requires a positive settled credit amount"
            )
    elif settled != 0:
        raise ExternalEvidenceValidationError(
            "non-success provider evidence requires a full reserved-credit refund"
        )


def _validate_deployment(record: Mapping[str, object], performed: bool) -> None:
    for field in (
        "commit_sha",
        "deployment_identifier",
        "environment_identifier",
        "timestamp_utc",
        "migration_revision",
        "stripe_identity_gate_result",
        "critical_path_result",
        "backup_restore_result",
        "security_header_result",
        "rollback_readiness",
        "operator_identifier",
    ):
        _require_string(record.get(field), field)
    images = _require_mapping(
        record.get("service_image_versions"), "service_image_versions"
    )
    _require_exact_fields(
        images,
        DEPLOYMENT_SERVICE_IMAGE_FIELDS,
        "service_image_versions",
    )
    for service, version in images.items():
        _require_string(service, "service_image_versions key")
        _require_string(version, f"service_image_versions.{service}")
    health = _require_mapping(
        record.get("health_readiness_results"), "health_readiness_results"
    )
    _require_exact_fields(
        health, DEPLOYMENT_HEALTH_FIELDS, "health_readiness_results"
    )
    for field in DEPLOYMENT_HEALTH_FIELDS:
        _require_string(health.get(field), f"health_readiness_results.{field}")
    workers = _require_mapping(record.get("worker_status"), "worker_status")
    _require_exact_fields(workers, DEPLOYMENT_WORKER_FIELDS, "worker_status")
    for field in DEPLOYMENT_WORKER_FIELDS:
        _require_string(workers.get(field), f"worker_status.{field}")
    warnings = record.get("known_warnings")
    if not isinstance(warnings, list) or any(
        not isinstance(item, str) or not item.strip() for item in warnings
    ):
        raise ExternalEvidenceValidationError(
            "known_warnings must be a list of non-empty strings"
        )

    if not performed:
        return
    _require_commit_sha(record.get("commit_sha"))
    _require_utc_timestamp(record.get("timestamp_utc"), "timestamp_utc")
    for service, version in images.items():
        _require_hashed_reference(version, f"service_image_versions.{service}")
    for field in (
        "deployment_identifier",
        "environment_identifier",
        "migration_revision",
        "stripe_identity_gate_result",
        "critical_path_result",
        "backup_restore_result",
        "security_header_result",
        "rollback_readiness",
        "operator_identifier",
    ):
        _require_completed_string(record, field)
    for label, values in (
        ("health_readiness_results", health),
        ("worker_status", workers),
    ):
        for field, value in values.items():
            if str(value).strip() in PLACEHOLDER_VALUES:
                raise ExternalEvidenceValidationError(
                    f"performed evidence cannot leave {label}.{field} as a placeholder"
                )


def _validate_stripe_case_result(
    record: Mapping[str, object],
    field: str,
    *,
    expected_purchased_credits: int,
    checkout_prior_balance: int,
    checkout_resulting_balance: int,
    checkout_event_type: str,
    checkout_event_reference: str,
    checkout_intent_reference: str,
) -> None:
    case = _require_mapping(record.get(field), field)
    _require_exact_fields(case, STRIPE_CASE_FIELDS, field)
    outcome = _require_string(case.get("outcome"), f"{field}.outcome")
    if outcome not in STRIPE_CASE_RESULTS:
        raise ExternalEvidenceValidationError(
            f"{field}.outcome must be PASS, FAIL, or "
            "NOT_PERFORMED_WITH_APPROVED_RISK"
        )

    reason = case.get("reason")
    if reason is not None:
        reason = _require_string(reason, f"{field}.reason")
    risk_reference = case.get("risk_acceptance_reference")
    if risk_reference is not None:
        _require_string(risk_reference, f"{field}.risk_acceptance_reference")
    event_types = case.get("event_types")
    event_references = case.get("event_references")
    if not isinstance(event_types, list) or any(
        not isinstance(item, str) or not item.strip() for item in event_types
    ):
        raise ExternalEvidenceValidationError(
            f"{field}.event_types must be a list of non-empty strings"
        )
    if not isinstance(event_references, list) or any(
        not isinstance(item, str) or not item.strip() for item in event_references
    ):
        raise ExternalEvidenceValidationError(
            f"{field}.event_references must be a list of non-empty strings"
        )

    proof_fields = (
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
    )
    if outcome == "NOT_PERFORMED_WITH_APPROVED_RISK":
        if reason is None:
            raise ExternalEvidenceValidationError(
                f"{field}.reason is required for an approved-risk omission"
            )
        _require_hashed_reference(
            risk_reference, f"{field}.risk_acceptance_reference"
        )
        if event_types or event_references or any(case.get(name) is not None for name in proof_fields):
            raise ExternalEvidenceValidationError(
                f"{field} cannot contain fabricated proof when it was not performed"
            )
        return

    if outcome == "PASS" and reason is not None:
        raise ExternalEvidenceValidationError(
            f"{field}.reason must be null for a passing case"
        )
    if outcome == "FAIL" and reason is None:
        raise ExternalEvidenceValidationError(
            f"{field}.reason is required for a failing case"
        )
    if risk_reference is not None:
        raise ExternalEvidenceValidationError(
            f"{field}.risk_acceptance_reference must be null for performed cases"
        )
    _require_hashed_reference(case.get("evidence_reference"), f"{field}.evidence_reference")
    object_reference = _require_hashed_reference(
        case.get("object_reference"), f"{field}.object_reference"
    )
    if not event_types or len(event_types) != len(event_references):
        raise ExternalEvidenceValidationError(
            f"{field} requires paired event_types and event_references"
        )
    normalized_event_types = [item.strip() for item in event_types]
    unsupported = sorted(set(normalized_event_types) - STRIPE_SUPPORTED_EVENTS)
    if unsupported:
        raise ExternalEvidenceValidationError(
            f"{field} contains unsupported Stripe event types: " + ", ".join(unsupported)
        )
    normalized_references = [
        _require_hashed_reference(value, f"{field}.event_references[{index}]")
        for index, value in enumerate(event_references)
    ]
    expected_delta = _require_integer(
        case.get("expected_credit_delta"), f"{field}.expected_credit_delta"
    )
    observed_delta = _require_integer(
        case.get("observed_credit_delta"), f"{field}.observed_credit_delta"
    )
    prior_balance = _require_nonnegative_integer(
        case.get("prior_credit_balance"), f"{field}.prior_credit_balance"
    )
    resulting_balance = _require_nonnegative_integer(
        case.get("resulting_credit_balance"), f"{field}.resulting_credit_balance"
    )
    if observed_delta != resulting_balance - prior_balance:
        raise ExternalEvidenceValidationError(
            f"{field}.observed_credit_delta must equal the recorded balance change"
        )
    if outcome == "PASS" and observed_delta != expected_delta:
        raise ExternalEvidenceValidationError(
            f"{field} cannot pass when observed and expected credit deltas differ"
        )
    _require_completed_string(case, "prior_status")
    _require_completed_string(case, "resulting_status")
    replay_count = _require_nonnegative_integer(
        case.get("replay_count"), f"{field}.replay_count"
    )
    if replay_count < 2:
        raise ExternalEvidenceValidationError(
            f"{field}.replay_count must prove at least one replay"
        )
    replay_result = _require_string(case.get("replay_result"), f"{field}.replay_result")
    if replay_result not in {"PASS", "FAIL"}:
        raise ExternalEvidenceValidationError(
            f"{field}.replay_result must be PASS or FAIL"
        )
    if outcome == "PASS" and replay_result != "PASS":
        raise ExternalEvidenceValidationError(
            f"{field} cannot pass when its replay result failed"
        )

    events = set(normalized_event_types)
    if field == "idempotency_replay_result":
        if not events <= STRIPE_CHECKOUT_SUCCESS_EVENTS:
            raise ExternalEvidenceValidationError(
                "idempotency replay evidence must use checkout success events"
            )
        if (
            checkout_event_type not in normalized_event_types
            or checkout_event_reference not in normalized_references
            or object_reference != checkout_intent_reference
        ):
            raise ExternalEvidenceValidationError(
                "idempotency replay evidence must reference the exact top-level "
                "checkout event and intent"
            )
        if outcome == "PASS" and (
            expected_delta != expected_purchased_credits
            or prior_balance != checkout_prior_balance
            or resulting_balance != checkout_resulting_balance
        ):
            raise ExternalEvidenceValidationError(
                "passing idempotency evidence must match the checkout credit receipt"
            )
    elif field == "delayed_or_out_of_order_result":
        allowed = STRIPE_CHECKOUT_SUCCESS_EVENTS | STRIPE_DELAYED_TERMINAL_EVENTS
        if not events <= allowed:
            raise ExternalEvidenceValidationError(
                "delayed/out-of-order evidence must use checkout lifecycle events"
            )
        if object_reference != checkout_intent_reference:
            raise ExternalEvidenceValidationError(
                "delayed/out-of-order evidence must reference the top-level "
                "checkout intent"
            )
        if outcome == "PASS" and (
            not events & STRIPE_CHECKOUT_SUCCESS_EVENTS
            or not events & STRIPE_DELAYED_TERMINAL_EVENTS
            or expected_delta != 0
            or len(set(normalized_references)) < 2
        ):
            raise ExternalEvidenceValidationError(
                "passing delayed/out-of-order evidence must prove paid and older "
                "terminal events with no balance change"
            )
    elif field == "refund_lifecycle_result":
        if not events <= STRIPE_REFUND_EVENTS:
            raise ExternalEvidenceValidationError(
                "refund lifecycle evidence must use canonical refund events"
            )
        if outcome == "PASS" and (
            "refund.created" not in events
            or not events & {"refund.updated", "refund.failed", "charge.refunded"}
            or len(set(normalized_references)) < 2
        ):
            raise ExternalEvidenceValidationError(
                "passing refund evidence must prove created and terminal/update events"
            )
    elif field == "dispute_funds_result":
        allowed = STRIPE_DISPUTE_WORKFLOW_EVENTS | STRIPE_DISPUTE_FINANCIAL_EVENTS
        if not events <= allowed:
            raise ExternalEvidenceValidationError(
                "dispute evidence must use canonical dispute events"
            )
        if outcome == "PASS" and (
            not events & STRIPE_DISPUTE_WORKFLOW_EVENTS
            or not STRIPE_DISPUTE_FINANCIAL_EVENTS <= events
            or expected_delta != 0
            or len(set(normalized_references)) < 3
        ):
            raise ExternalEvidenceValidationError(
                "passing dispute evidence must prove workflow, funds withdrawal, "
                "and funds reinstatement with no net balance change"
            )


def _validate_stripe(record: Mapping[str, object], performed: bool) -> None:
    _require_string(record.get("commit_sha"), "commit_sha")
    _require_string(
        record.get("deployed_artifact_identifier"),
        "deployed_artifact_identifier",
    )
    mode = _require_string(record.get("stripe_mode"), "stripe_mode")
    if mode not in {"test", "live"}:
        raise ExternalEvidenceValidationError("stripe_mode must be test or live")
    for field in (
        "event_type",
        "event_id_reference",
        "checkout_intent_reference",
        "timestamp_utc",
        "cleanup_result",
    ):
        _require_string(record.get(field), field)
    for field in STRIPE_CASE_NAMES:
        case = _require_mapping(record.get(field), field)
        _require_exact_fields(case, STRIPE_CASE_FIELDS, field)
    _require_bool(
        record.get("webhook_signature_verified"), "webhook_signature_verified"
    )
    expected_credits = _require_integer(
        record.get("expected_purchased_credits"),
        "expected_purchased_credits",
        allow_none=True,
    )
    prior = _require_integer(
        record.get("prior_credit_balance"),
        "prior_credit_balance",
        allow_none=True,
    )
    resulting = _require_integer(
        record.get("resulting_credit_balance"),
        "resulting_credit_balance",
        allow_none=True,
    )
    if len({value is None for value in (expected_credits, prior, resulting)}) != 1:
        raise ExternalEvidenceValidationError(
            "expected purchased credits and prior/resulting balances must all be "
            "integers or all be null"
        )

    if not performed:
        return
    _require_commit_sha(record.get("commit_sha"))
    _require_utc_timestamp(record.get("timestamp_utc"), "timestamp_utc")
    _require_deployed_artifact_identifier(record)
    for field in (
        "event_type",
        "event_id_reference",
        "checkout_intent_reference",
        "cleanup_result",
    ):
        _require_completed_string(record, field)
    event_type = str(record["event_type"]).strip()
    if event_type not in STRIPE_CHECKOUT_SUCCESS_EVENTS:
        raise ExternalEvidenceValidationError(
            "performed Stripe evidence requires a canonical checkout success event"
        )
    event_reference = _require_hashed_reference(
        record.get("event_id_reference"), "event_id_reference"
    )
    checkout_reference = _require_hashed_reference(
        record.get("checkout_intent_reference"), "checkout_intent_reference"
    )
    if record["webhook_signature_verified"] is not True:
        raise ExternalEvidenceValidationError(
            "performed Stripe evidence requires a verified webhook signature"
        )
    if expected_credits is None or prior is None or resulting is None:
        raise ExternalEvidenceValidationError(
            "performed Stripe evidence requires expected credits and prior/resulting "
            "credit balances"
        )
    expected_credits = _require_nonnegative_integer(
        expected_credits, "expected_purchased_credits"
    )
    prior = _require_nonnegative_integer(prior, "prior_credit_balance")
    resulting = _require_nonnegative_integer(resulting, "resulting_credit_balance")
    if expected_credits <= 0 or resulting - prior != expected_credits:
        raise ExternalEvidenceValidationError(
            "checkout balance change must equal positive expected_purchased_credits"
        )
    for field in STRIPE_CASE_NAMES:
        _validate_stripe_case_result(
            record,
            field,
            expected_purchased_credits=expected_credits,
            checkout_prior_balance=prior,
            checkout_resulting_balance=resulting,
            checkout_event_type=event_type,
            checkout_event_reference=event_reference,
            checkout_intent_reference=checkout_reference,
        )


def _validate_non_technical_user(
    record: Mapping[str, object], performed: bool
) -> None:
    commit_sha = record.get("commit_sha")
    if performed:
        _require_commit_sha(commit_sha)
    elif commit_sha is not None:
        raise ExternalEvidenceValidationError(
            "unperformed non-technical evidence requires commit_sha to be null"
        )
    for field in (
        "tester_identifier",
        "timestamp_utc",
        "environment_identifier",
        "acceptance_summary",
        "final_recommendation",
    ):
        _require_string(record.get(field), field)
    _require_bool(
        record.get("independent_non_technical_confirmed"),
        "independent_non_technical_confirmed",
    )
    assistance = record.get("developer_assistance_required")
    if assistance is not None:
        _require_bool(assistance, "developer_assistance_required")
    tasks = record.get("tasks")
    if not isinstance(tasks, list) or any(not isinstance(item, Mapping) for item in tasks):
        raise ExternalEvidenceValidationError("tasks must be a list of objects")
    if not performed:
        return
    _require_utc_timestamp(record.get("timestamp_utc"), "timestamp_utc")
    for field in (
        "tester_identifier",
        "environment_identifier",
        "acceptance_summary",
        "final_recommendation",
    ):
        _require_completed_string(record, field)
    if record["independent_non_technical_confirmed"] is not True:
        raise ExternalEvidenceValidationError(
            "performed non-technical evidence requires independent confirmation"
        )
    if not isinstance(assistance, bool):
        raise ExternalEvidenceValidationError(
            "performed non-technical evidence requires a boolean assistance result"
        )
    if len(tasks) != 16:
        raise ExternalEvidenceValidationError(
            "performed non-technical evidence requires all 16 protocol tasks"
        )
    task_results: list[dict[str, object]] = []
    seen_numbers: set[int] = set()
    for index, raw_task in enumerate(tasks):
        task = dict(_require_mapping(raw_task, f"tasks[{index}]"))
        _require_exact_fields(
            task,
            NON_TECHNICAL_TASK_FIELDS,
            f"tasks[{index}]",
        )
        task_number = _require_integer(
            task.get("task_number"), f"tasks[{index}].task_number"
        )
        if task_number not in range(1, 17) or task_number in seen_numbers:
            raise ExternalEvidenceValidationError(
                "performed non-technical evidence requires unique task numbers 1 through 16"
            )
        seen_numbers.add(task_number)
        for field in (
            "task_attempted",
            "completed_without_assistance",
            "needed_developer_assistance",
        ):
            _require_bool(task.get(field), f"tasks[{index}].{field}")
        duration = _require_integer(
            task.get("time_taken_seconds"),
            f"tasks[{index}].time_taken_seconds",
        )
        if duration < 0:
            raise ExternalEvidenceValidationError(
                "task time_taken_seconds cannot be negative"
            )
        for field in (
            "confusing_text",
            "misleading_state",
            "missing_explanation",
            "unexpected_error",
            "evidence_reference",
        ):
            _require_text(task.get(field), f"tasks[{index}].{field}")
        _require_string(
            task.get("tester_recommendation"),
            f"tasks[{index}].tester_recommendation",
        )
        severity = _require_string(
            task.get("severity"), f"tasks[{index}].severity"
        ).lower()
        if severity not in NON_TECHNICAL_SEVERITIES:
            raise ExternalEvidenceValidationError(
                f"tasks[{index}].severity is not a supported result"
            )
        task["severity"] = severity
        task_results.append(task)
    if seen_numbers != set(range(1, 17)):
        raise ExternalEvidenceValidationError(
            "performed non-technical evidence requires unique task numbers 1 through 16"
        )

    acceptance = str(record["acceptance_summary"]).strip().upper()
    if acceptance not in NON_TECHNICAL_ACCEPTANCE_RESULTS:
        raise ExternalEvidenceValidationError(
            "acceptance_summary must be PASS, FAIL, or REMEDIATION_REQUIRED"
        )
    if acceptance == "PASS":
        if assistance:
            raise ExternalEvidenceValidationError(
                "a passing non-technical result cannot require developer assistance"
            )
        for task in task_results:
            if (
                task["task_attempted"] is not True
                or task["completed_without_assistance"] is not True
                or task["needed_developer_assistance"] is not False
                or task["severity"] in {"blocker", "high"}
            ):
                raise ExternalEvidenceValidationError(
                    "a passing non-technical result requires all tasks without assistance "
                    "and no blocker/high finding"
                )


def validate_external_evidence(
    kind: str,
    record: Mapping[str, object],
    *,
    expected_commit_sha: str | None = None,
    max_age_seconds: int | None = None,
) -> None:
    """Validate repository-controlled evidence boundaries.

    Performed evidence additionally requires a caller-supplied trusted commit
    SHA and freshness window. Passing validation confirms only schema,
    sanitization, internal consistency, candidate binding, and timestamp
    freshness; it is not independent proof of any external claim or provenance.
    """
    if kind not in REQUIRED_FIELDS:
        raise ExternalEvidenceValidationError("Unknown external evidence kind")
    record = _require_mapping(record, "Evidence record")

    _require_exact_fields(record, REQUIRED_FIELDS[kind], "Evidence record")

    for path, key, value in _walk(record):
        normalized_key = key.lower()
        if any(fragment in normalized_key for fragment in FORBIDDEN_KEY_FRAGMENTS):
            raise ExternalEvidenceValidationError(
                f"Sensitive field is not allowed at {path}.{key}"
            )
        if isinstance(value, str) and (
            SECRET_VALUE_PATTERN.search(value)
            or _contains_secret_shaped_value(value)
        ):
            raise ExternalEvidenceValidationError(
                f"Secret-shaped value is not allowed at {path}.{key}"
            )

    performed = _require_bool(
        record.get("external_proof_performed"), "external_proof_performed"
    )
    if performed and _contains_placeholder(record):
        raise ExternalEvidenceValidationError(
            "Performed evidence cannot contain external-action placeholders"
        )

    validators = {
        "provider": _validate_provider,
        "deployment": _validate_deployment,
        "stripe": _validate_stripe,
        "non_technical_user": _validate_non_technical_user,
    }
    validators[kind](record, performed)
    if performed:
        _validate_trusted_performed_context(
            record,
            expected_commit_sha=expected_commit_sha,
            max_age_seconds=max_age_seconds,
        )
