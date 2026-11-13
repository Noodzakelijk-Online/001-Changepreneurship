"""Create bounded lifecycle audit metadata in the caller's transaction."""
from __future__ import annotations

import hashlib
from uuid import uuid4

from src.models.assessment import db
from src.models.owner_audit_event import OwnerAuditEvent


_EVENT_RESOURCES = {
    "account.created": "user",
    "account.email_verified": "user",
    "account.password_changed": "user",
    "account.password_reset_completed": "user",
    "account.password_reset_requested": "user",
    "account.profile_updated": "user",
    "account.session_created": "user_session",
    "account.session_revoked": "user_session",
    "assessment.completed": "assessment",
    "assessment.invalidated": "assessment",
    "assessment.response_saved": "assessment",
    "assessment.started": "assessment",
    "venture.outcome_snapshot.created": "exit_snapshot_record",
    "venture.outcome_followup.completed": "venture_outcome_follow_up",
    "credit.purchase_adjusted": "credit_checkout_intent",
    "credit.purchase_credited": "credit_checkout_intent",
    "notification.created": "notification",
    "notification.dismissed": "notification",
    "reminder.cancelled": "notification_reminder",
    "reminder.created": "notification_reminder",
    "reminder.delivery_recorded": "notification_reminder",
    "reminder.retried": "notification_reminder",
}
_MAX_CORRELATION_KEY_BYTES = 4096
_ACTOR_KINDS = frozenset({"OWNER", "SYSTEM", "WORKER"})
_METADATA_KEYS = frozenset({
    "changed_fields",
    "delivery_result",
    "phase_id",
    "reason",
    "revoked_session_count",
    "starter_credits_granted",
    "status",
})
_CHANGED_FIELDS = frozenset({"password_hash", "username"})
_DELIVERY_RESULTS = frozenset({"DELIVERED", "FAILED", "RESCHEDULED", "RETRIED"})
_ASSESSMENT_INVALIDATION_REASONS = frozenset({
    "A saved response no longer satisfies the current contract",
    "The owner moved assessment progress below completion",
})
_PHASE_IDS = frozenset({
    "self_discovery",
    "idea_discovery",
    "market_research",
    "business_pillars",
    "product_concept_testing",
    "business_development",
    "business_prototype_testing",
})
_STATUSES = frozenset({
    "ACTIVE",
    "CREATING",
    "INACTIVE",
    "SCHEDULED",
    "CANCELLED",
    "DISMISSED",
    "DELIVERED",
    "FAILED",
    "IN_PROGRESS",
    "COMPLETE",
    "OPEN",
    "CREDITED",
    "RECONCILIATION_REQUIRED",
    "PARTIALLY_REVERSED",
    "REVERSED",
})


def _bounded_metadata(metadata: dict | None) -> dict:
    if metadata is None:
        return {}
    if not isinstance(metadata, dict) or set(metadata) - _METADATA_KEYS:
        raise ValueError("Unsupported owner audit metadata")

    bounded = {}
    for key, value in metadata.items():
        if key == "changed_fields":
            if (
                not isinstance(value, (list, tuple))
                or not value
                or len(value) > len(_CHANGED_FIELDS)
                or any(item not in _CHANGED_FIELDS for item in value)
            ):
                raise ValueError("Unsupported owner audit changed fields")
            bounded[key] = list(value)
        elif key == "delivery_result":
            if value not in _DELIVERY_RESULTS:
                raise ValueError("Unsupported owner audit delivery result")
            bounded[key] = value
        elif key == "phase_id":
            if value not in _PHASE_IDS:
                raise ValueError("Unsupported owner audit phase")
            bounded[key] = value
        elif key == "reason":
            if value not in _ASSESSMENT_INVALIDATION_REASONS:
                raise ValueError("Unsupported owner audit reason")
            bounded[key] = value
        elif key == "revoked_session_count":
            if type(value) is not int or not 0 <= value <= 1_000_000:
                raise ValueError("Unsupported owner audit session count")
            bounded[key] = value
        elif key == "starter_credits_granted":
            if type(value) is not int or not 0 <= value <= 10_000:
                raise ValueError("Unsupported owner audit starter credits")
            bounded[key] = value
        elif key == "status":
            if value not in _STATUSES:
                raise ValueError("Unsupported owner audit status")
            bounded[key] = value
    return bounded


def record_owner_event(
    *,
    user_id: int,
    event_type: str,
    resource_type: str,
    resource_id=None,
    actor_kind: str = "OWNER",
    correlation_key: str | None = None,
    metadata: dict | None = None,
    session=None,
) -> OwnerAuditEvent:
    """Append one metadata-only event without committing the caller's work."""
    if type(user_id) is not int or user_id <= 0:
        raise ValueError("A valid audit owner is required")
    if actor_kind not in _ACTOR_KINDS:
        raise ValueError("Unsupported audit actor kind")
    expected_resource = _EVENT_RESOURCES.get(event_type)
    if expected_resource is None:
        raise ValueError("Unsupported audit event type")
    if resource_type != expected_resource:
        raise ValueError("Unsupported audit event resource")
    if type(resource_id) is not int or resource_id <= 0:
        raise ValueError("Audit resource id must be a positive integer")
    resource_key = str(resource_id)
    if correlation_key is None:
        correlation = uuid4().hex
    else:
        if not isinstance(correlation_key, str):
            raise ValueError("A valid audit correlation key is required")
        if (
            not correlation_key
            or len(correlation_key) > _MAX_CORRELATION_KEY_BYTES
            or not correlation_key.strip()
        ):
            raise ValueError("A valid audit correlation key is required")
        try:
            correlation_bytes = correlation_key.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise ValueError("A valid audit correlation key is required") from exc
        if len(correlation_bytes) > _MAX_CORRELATION_KEY_BYTES:
            raise ValueError("A valid audit correlation key is required")
        correlation = hashlib.sha256(correlation_bytes).hexdigest()

    audit_event = OwnerAuditEvent(
        user_id=user_id,
        actor_kind=actor_kind,
        event_type=event_type,
        resource_type=resource_type,
        resource_id=resource_key,
        correlation_key=correlation,
        event_metadata=_bounded_metadata(metadata),
    )
    (db.session if session is None else session).add(audit_event)
    return audit_event
