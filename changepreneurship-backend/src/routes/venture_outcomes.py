"""Consent-gated, owner-scoped longitudinal outcome capture."""
from __future__ import annotations

import calendar
import hashlib
import json
import re
from datetime import datetime, timedelta
from datetime import date as date_type
from uuid import NAMESPACE_URL, uuid5

from flask import Blueprint, jsonify, request
from sqlalchemy.exc import IntegrityError

from src.models.assessment import db
from src.models.data_consent_log import (
    CATEGORY_OUTCOME_FOLLOWUP,
    CATEGORY_OUTCOME_INSOLVENCY,
    get_user_consent_status,
)
from src.models.notification import NotificationReminder
from src.models.venture_outcomes import (
    ExitSnapshotRecord,
    FollowUpRecord,
    OutcomeFollowUpResponse,
)
from src.models.venture_record import VentureRecord
from src.services.owner_audit_service import record_owner_event
from src.utils.auth import verify_session_token
from src.utils.limiter import authenticated_user_or_ip, limiter

venture_outcomes_bp = Blueprint("venture_outcomes", __name__)

_ALLOWED_FIELDS = {"venture_id", "last_active_phase", "outcome_status", "activation_level"}
_OUTCOME_STATUSES = {"ACTIVE", "PAUSED", "PIVOTED", "STOPPED", "NOT_STARTED", "UNKNOWN"}
_CHECKPOINT_OFFSETS = (
    ("30D", "days", 30),
    ("90D", "days", 90),
    ("6M", "months", 6),
    ("1Y", "months", 12),
    ("2Y", "months", 24),
    ("3Y", "months", 36),
    ("5Y", "months", 60),
    ("7Y", "months", 84),
    ("10Y", "months", 120),
)
_IDEMPOTENCY_KEY_RE = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")
_RESPONSE_FIELDS = {
    "venture_status",
    "activation_level",
    "first_external_commitment",
    "formal_launch",
    "revenue_or_funding",
    "responsible_stop",
    "debt_increased",
    "founder_reported_harm",
    "insolvency_status",
    "insolvency_event_date",
}
_RESPONSE_STATUSES = {
    "ACTIVE", "PAUSED", "PIVOTED", "CLOSED_RESPONSIBLY", "CLOSED_WITH_LOSS",
    "SOLD_MERGED", "UNKNOWN",
}
_RESPONSE_BOOLEAN_FIELDS = {
    "first_external_commitment", "formal_launch", "revenue_or_funding",
    "responsible_stop", "debt_increased", "founder_reported_harm",
}
_INSOLVENCY_STATUSES = {
    "BANKRUPTCY", "INSOLVENCY", "NO_KNOWN_EVENT", "UNKNOWN", "PREFER_NOT_TO_SAY",
}


def _add_months(value: datetime, months: int) -> datetime:
    month_index = value.month - 1 + months
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return value.replace(year=year, month=month, day=day)


def _validation_error(message: str, status: int = 400):
    return jsonify({"error": message}), status


def _snapshot_replay_response(snapshot: ExitSnapshotRecord):
    return jsonify({
        "snapshot": snapshot.to_dict(),
        "scheduled_checkpoints": FollowUpRecord.query.filter_by(
            user_id=snapshot.user_id, exit_snapshot_id=snapshot.id
        ).count(),
        "replayed": True,
    }), 200


@venture_outcomes_bp.route("/outcome-snapshots", methods=["POST"])
@limiter.limit("10 per hour", key_func=authenticated_user_or_ip)
def create_outcome_snapshot():
    """Save a bounded self-report and schedule consented in-app check-ins."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify({"error": error}), code

    raw_key = request.headers.get("Idempotency-Key", "").strip()
    if not _IDEMPOTENCY_KEY_RE.fullmatch(raw_key):
        return _validation_error("A valid Idempotency-Key header is required.")
    key_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _validation_error("A JSON object is required.")
    if set(data) - _ALLOWED_FIELDS:
        return _validation_error("The request contains unsupported fields.")

    venture_id = data.get("venture_id")
    if venture_id is not None and (
        not isinstance(venture_id, int) or isinstance(venture_id, bool) or venture_id < 1
    ):
        return _validation_error("venture_id must be a positive integer or null.")
    phase = data.get("last_active_phase")
    if phase is not None and (
        not isinstance(phase, int) or isinstance(phase, bool) or not 1 <= phase <= 7
    ):
        return _validation_error("last_active_phase must be between 1 and 7 or null.")
    status = data.get("outcome_status", "UNKNOWN")
    if not isinstance(status, str) or status not in _OUTCOME_STATUSES:
        return _validation_error("outcome_status is not supported.")
    activation_level = data.get("activation_level")
    if activation_level is not None and (
        not isinstance(activation_level, int)
        or isinstance(activation_level, bool)
        or not 0 <= activation_level <= 8
    ):
        return _validation_error("activation_level must be between 0 and 8 or null.")

    fingerprint = hashlib.sha256(
        json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    consent = get_user_consent_status(user.id, for_update=True)
    if not consent.get(CATEGORY_OUTCOME_FOLLOWUP, False):
        db.session.rollback()
        return _validation_error("Explicit outcome follow-up consent is required.", 403)

    if venture_id is not None and VentureRecord.query.filter_by(
        id=venture_id, user_id=user.id
    ).first() is None:
        db.session.rollback()
        return _validation_error("Venture not found.", 404)

    existing = ExitSnapshotRecord.query.filter_by(
        user_id=user.id, request_key_hash=key_hash
    ).first()
    if existing:
        if existing.request_fingerprint != fingerprint:
            db.session.rollback()
            return _validation_error("Idempotency-Key was already used for another request.", 409)
        response = _snapshot_replay_response(existing)
        db.session.rollback()
        return response

    now = datetime.utcnow()
    snapshot = ExitSnapshotRecord(
        user_id=user.id,
        venture_id=venture_id,
        last_active_phase=phase,
        outcome_status=status,
        activation_level=activation_level,
        eligible_for_activation=False,
        source_kind="SELF_REPORTED",
        survey_version="outcome-v1",
        request_key_hash=key_hash,
        request_fingerprint=fingerprint,
        recorded_at=now,
    )
    try:
        db.session.add(snapshot)
        db.session.flush()
        for checkpoint, unit, offset in _CHECKPOINT_OFFSETS:
            due_at = now + timedelta(days=offset) if unit == "days" else _add_months(now, offset)
            follow_up = FollowUpRecord(
                user_id=user.id,
                exit_snapshot_id=snapshot.id,
                checkpoint=checkpoint,
                scheduled_for=due_at,
            )
            db.session.add(follow_up)
            db.session.flush()
            reminder_data = {
                "purpose": "OUTCOME_FOLLOWUP",
                "follow_up_id": follow_up.id,
                "checkpoint": checkpoint,
                "path": f"/outcome-follow-up?followUpId={follow_up.id}",
            }
            operation_id = str(uuid5(
                NAMESPACE_URL,
                f"changepreneurship:outcome-follow-up:{user.id}:{snapshot.id}:{checkpoint}",
            ))
            request_fingerprint = hashlib.sha256(json.dumps({
                "operation_id": operation_id,
                "due_at": due_at.isoformat(timespec="microseconds"),
                "data": reminder_data,
            }, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
            db.session.add(NotificationReminder(
                user_id=user.id,
                operation_id=operation_id,
                request_fingerprint=request_fingerprint,
                title="Venture follow-up / Opvolging onderneming",
                body="A check-in is ready to review / Er staat een opvolgcheck klaar.",
                data=reminder_data,
                due_at=due_at,
            ))
        record_owner_event(
            user_id=user.id,
            event_type="venture.outcome_snapshot.created",
            resource_type="exit_snapshot_record",
            resource_id=snapshot.id,
            metadata={"status": "SCHEDULED"},
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        existing = ExitSnapshotRecord.query.filter_by(
            user_id=user.id, request_key_hash=key_hash
        ).first()
        if existing and existing.request_fingerprint == fingerprint:
            return _snapshot_replay_response(existing)
        if existing:
            return _validation_error("Idempotency-Key was already used for another request.", 409)
        return _validation_error("Outcome snapshot could not be saved.", 500)
    except Exception:
        db.session.rollback()
        return _validation_error("Outcome snapshot could not be saved.", 500)

    response = jsonify({
        "snapshot": snapshot.to_dict(),
        "scheduled_checkpoints": len(_CHECKPOINT_OFFSETS),
        "replayed": False,
    })
    response.headers["Location"] = f"/api/v1/outcome-snapshots/{snapshot.id}"
    return response, 201


@venture_outcomes_bp.route("/outcome-snapshots/<int:snapshot_id>", methods=["GET"])
@limiter.limit("60 per hour", key_func=authenticated_user_or_ip)
def get_outcome_snapshot(snapshot_id: int):
    """Read one snapshot and its schedule, never crossing owner boundaries."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify({"error": error}), code
    snapshot = ExitSnapshotRecord.query.filter_by(id=snapshot_id, user_id=user.id).first()
    if snapshot is None:
        return _validation_error("Outcome snapshot not found.", 404)
    checkpoints = (
        FollowUpRecord.query.filter_by(user_id=user.id, exit_snapshot_id=snapshot.id)
        .order_by(FollowUpRecord.scheduled_for.asc(), FollowUpRecord.id.asc())
        .all()
    )
    return jsonify({
        "snapshot": snapshot.to_dict(),
        "checkpoints": [checkpoint.to_dict() for checkpoint in checkpoints],
    }), 200


@venture_outcomes_bp.route("/outcome-snapshots", methods=["GET"])
@limiter.limit("60 per hour", key_func=authenticated_user_or_ip)
def list_outcome_snapshots():
    """List one owner's consented outcome series without exposing responses."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify({"error": error}), code
    consent = get_user_consent_status(user.id)
    if not consent.get(CATEGORY_OUTCOME_FOLLOWUP, False):
        return _validation_error("Explicit outcome follow-up consent is required.", 403)

    try:
        page = int(request.args.get("page", "1"))
        per_page = int(request.args.get("per_page", "20"))
    except (TypeError, ValueError):
        return _validation_error("page and per_page must be integers.")
    if page < 1 or per_page < 1 or per_page > 100:
        return _validation_error("page must be positive and per_page must be between 1 and 100.")

    query = ExitSnapshotRecord.query.filter_by(user_id=user.id)
    venture_filter = request.args.get("venture_id")
    if venture_filter == "unassigned":
        query = query.filter(ExitSnapshotRecord.venture_id.is_(None))
    elif venture_filter is not None:
        if not venture_filter.isdecimal() or int(venture_filter) < 1:
            return _validation_error("venture_id must be a positive integer or 'unassigned'.")
        query = query.filter_by(venture_id=int(venture_filter))

    total = query.count()
    snapshots = query.order_by(
        ExitSnapshotRecord.recorded_at.desc(), ExitSnapshotRecord.id.desc()
    ).offset((page - 1) * per_page).limit(per_page).all()
    snapshot_ids = [snapshot.id for snapshot in snapshots]
    checkpoints = []
    if snapshot_ids:
        checkpoints = FollowUpRecord.query.filter(
            FollowUpRecord.user_id == user.id,
            FollowUpRecord.exit_snapshot_id.in_(snapshot_ids),
        ).order_by(FollowUpRecord.scheduled_for.asc(), FollowUpRecord.id.asc()).all()
    by_snapshot = {snapshot_id: [] for snapshot_id in snapshot_ids}
    for checkpoint in checkpoints:
        by_snapshot[checkpoint.exit_snapshot_id].append(checkpoint.to_dict())

    pages = (total + per_page - 1) // per_page
    return jsonify({
        "snapshots": [
            {"snapshot": snapshot.to_dict(), "checkpoints": by_snapshot[snapshot.id]}
            for snapshot in snapshots
        ],
        "page": page,
        "per_page": per_page,
        "pages": pages,
        "total": total,
        "has_next": page < pages,
        "has_previous": page > 1,
    }), 200


@venture_outcomes_bp.route("/outcome-follow-ups/<int:follow_up_id>", methods=["GET"])
@limiter.limit("60 per hour", key_func=authenticated_user_or_ip)
def get_outcome_follow_up(follow_up_id: int):
    """Read one owner's checkpoint and any recorded response."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify({"error": error}), code
    checkpoint = FollowUpRecord.query.filter_by(
        id=follow_up_id, user_id=user.id
    ).first()
    if checkpoint is None:
        return _validation_error("Outcome follow-up not found.", 404)
    consent = get_user_consent_status(user.id)
    if not consent.get(CATEGORY_OUTCOME_FOLLOWUP, False):
        return _validation_error("Explicit outcome follow-up consent is required.", 403)
    response = OutcomeFollowUpResponse.query.filter_by(
        follow_up_id=checkpoint.id, user_id=user.id
    ).first()
    snapshot = ExitSnapshotRecord.query.filter_by(
        id=checkpoint.exit_snapshot_id, user_id=user.id
    ).first()
    if snapshot is None:
        return _validation_error("Outcome follow-up not found.", 404)
    return jsonify({
        "follow_up": checkpoint.to_dict(),
        "snapshot": snapshot.to_dict(),
        "response": response.to_dict() if response else None,
        "insolvency_reporting_consent": consent.get(CATEGORY_OUTCOME_INSOLVENCY, False),
    }), 200


@venture_outcomes_bp.route("/outcome-follow-ups/<int:follow_up_id>/responses", methods=["POST"])
@limiter.limit("20 per hour", key_func=authenticated_user_or_ip)
def submit_outcome_follow_up_response(follow_up_id: int):
    """Record one immutable, owner-reported checkpoint response."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify({"error": error}), code

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data or set(data) - _RESPONSE_FIELDS:
        return _validation_error("A bounded response object with supported fields is required.")
    if not any(value is not None for value in data.values()):
        return _validation_error("At least one response field must be provided.")
    status = data.get("venture_status")
    if status is not None and (not isinstance(status, str) or status not in _RESPONSE_STATUSES):
        return _validation_error("venture_status is not supported.")
    level = data.get("activation_level")
    if level is not None and (
        not isinstance(level, int) or isinstance(level, bool) or not 0 <= level <= 8
    ):
        return _validation_error("activation_level must be between 0 and 8 or null.")
    for field in _RESPONSE_BOOLEAN_FIELDS:
        if field in data and data[field] is not None and not isinstance(data[field], bool):
            return _validation_error(f"{field} must be a boolean or null.")
    insolvency_status = data.get("insolvency_status")
    if insolvency_status is not None and (
        not isinstance(insolvency_status, str)
        or insolvency_status not in _INSOLVENCY_STATUSES
    ):
        return _validation_error("insolvency_status is not supported.")
    insolvency_event_date = data.get("insolvency_event_date")
    if insolvency_event_date is not None:
        if not isinstance(insolvency_event_date, str):
            return _validation_error("insolvency_event_date must be an ISO date or null.")
        try:
            insolvency_event_date = date_type.fromisoformat(insolvency_event_date)
        except ValueError:
            return _validation_error("insolvency_event_date must be an ISO date or null.")
        if insolvency_event_date > date_type.today():
            return _validation_error("insolvency_event_date cannot be in the future.")
    if insolvency_status not in {"BANKRUPTCY", "INSOLVENCY"} and insolvency_event_date is not None:
        return _validation_error("insolvency_event_date requires a bankruptcy or insolvency status.")

    checkpoint = FollowUpRecord.query.filter_by(id=follow_up_id, user_id=user.id).first()
    if checkpoint is None:
        db.session.rollback()
        return _validation_error("Outcome follow-up not found.", 404)
    consent = get_user_consent_status(user.id, for_update=True)
    if not consent.get(CATEGORY_OUTCOME_FOLLOWUP, False):
        db.session.rollback()
        return _validation_error("Explicit outcome follow-up consent is required.", 403)
    if insolvency_status is not None:
        if checkpoint.checkpoint != "10Y":
            db.session.rollback()
            return _validation_error("Insolvency reporting is available only at the 10-year checkpoint.")
        if not consent.get(CATEGORY_OUTCOME_INSOLVENCY, False):
            db.session.rollback()
            return _validation_error("Separate insolvency outcome consent is required.", 403)
    # Match consent revocation's owner-then-checkpoint lock order. Re-read after
    # taking the owner lock so revocation and response completion serialize.
    checkpoint = FollowUpRecord.query.filter_by(
        id=follow_up_id, user_id=user.id
    ).with_for_update().first()
    if checkpoint is None:
        db.session.rollback()
        return _validation_error("Outcome follow-up not found.", 404)
    normalized = {field: data.get(field) for field in sorted(_RESPONSE_FIELDS)}
    normalized["insolvency_event_date"] = insolvency_event_date
    existing = OutcomeFollowUpResponse.query.filter_by(
        user_id=user.id, follow_up_id=checkpoint.id
    ).first()
    if existing:
        same_response = all(getattr(existing, field) == value for field, value in normalized.items())
        db.session.rollback()
        if same_response:
            return jsonify({"response": existing.to_dict(), "replayed": True}), 200
        return _validation_error("A response for this checkpoint is already recorded.", 409)
    if checkpoint.status != "DUE":
        db.session.rollback()
        return _validation_error("This checkpoint is not open for a response.", 409)

    response_record = OutcomeFollowUpResponse(
        user_id=user.id,
        follow_up_id=checkpoint.id,
        source_kind="SELF_REPORTED",
        survey_version="outcome-v1",
        **normalized,
    )
    checkpoint.status = "COMPLETED"
    checkpoint.completed_at = datetime.utcnow()
    try:
        db.session.add(response_record)
        if insolvency_status in {"BANKRUPTCY", "INSOLVENCY"}:
            snapshot = ExitSnapshotRecord.query.filter_by(
                id=checkpoint.exit_snapshot_id, user_id=user.id
            ).first()
            if snapshot is None:
                db.session.rollback()
                return _validation_error("Outcome follow-up not found.", 404)
            from src.models.venture_outcomes import BankruptcyInsolvencyRecord
            db.session.add(BankruptcyInsolvencyRecord(
                user_id=user.id,
                venture_id=snapshot.venture_id,
                event_kind=insolvency_status,
                event_date=insolvency_event_date,
                source_kind="SELF_REPORTED",
                verification_state="UNVERIFIED",
                source_version="outcome-insolvency-v1",
            ))
        db.session.flush()
        record_owner_event(
            user_id=user.id,
            event_type="venture.outcome_followup.completed",
            resource_type="venture_outcome_follow_up",
            resource_id=checkpoint.id,
            metadata={"status": "COMPLETE"},
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        existing = OutcomeFollowUpResponse.query.filter_by(
            user_id=user.id, follow_up_id=follow_up_id
        ).first()
        if existing and all(getattr(existing, field) == value for field, value in normalized.items()):
            return jsonify({"response": existing.to_dict(), "replayed": True}), 200
        return _validation_error("A response for this checkpoint is already recorded.", 409)
    except Exception:
        db.session.rollback()
        return _validation_error("Outcome follow-up response could not be saved.", 500)

    return jsonify({"response": response_record.to_dict(), "replayed": False}), 201
