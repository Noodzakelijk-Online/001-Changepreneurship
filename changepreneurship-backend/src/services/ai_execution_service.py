"""Durable admission/stop state. Runtime, privacy routes and billing stay separate.

This foundation does not start/kill children or certify caller-supplied evidence.
Only trusted runtime code may record observed local exit. No lease expiry,
heartbeat, exception or database rollback is interpreted as cancellation.
"""
from contextlib import contextmanager
from hashlib import sha256
import secrets

from sqlalchemy import or_

from src.models.ai_execution import AIExecution, utc_now
from src.models.assessment import User, db, lock_user_erasure_fences
from src.models.credits import AI_INSIGHTS_ATTEMPT_PREFIX, CATEGORY_AI_REASONING, CreditLedgerEntry
from src.models.data_consent_log import (
    CATEGORY_AI_PROCESSING, CATEGORY_SENSITIVE, get_user_consent_status,
)
from src.services.ai_execution_policy import (
    ActiveExecutionExists, ExecutionClaim, ExecutionUnavailable, EXECUTION_FIELDS,
    RESERVATION_FIELDS, admission_candidate, admission_transition,
    consent_allows_admission, exit_transition, outer_stop_requested,
    raw_reservation, require_claim_snapshot, reservation_matches_execution,
    stop_marked, unknown_transition, validate_claim, validate_exit_evidence, validate_preparation,
)


def _execution_snapshot(execution):
    return {name: getattr(execution, name) for name in EXECUTION_FIELDS}


def _reservation_snapshot(reservation):
    return None if reservation is None else {name: getattr(reservation, name) for name in RESERVATION_FIELDS}


def _apply_changes(execution, changes):
    for name, value in changes.items():
        setattr(execution, name, value)


def _raw_reservation(reservation, attempt_key=None):
    return raw_reservation(_reservation_snapshot(reservation), attempt_key)


@contextmanager
def _owner_transaction(user_id):
    if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
        raise ExecutionUnavailable('Execution unavailable')
    try:
        lock_user_erasure_fences([user_id])
        owner = User.query.filter_by(id=user_id).populate_existing().with_for_update().first()
        if owner is None or owner.password_hash == 'DELETED':
            raise ExecutionUnavailable('Execution unavailable')
        yield
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise


def _consent_allows_admission(user_id):
    status = get_user_consent_status(user_id)
    return consent_allows_admission(status)


def _claimed_execution(user_id, claim):
    validate_claim(claim)
    execution = AIExecution.query.filter_by(id=claim.execution_id, user_id=user_id).populate_existing().with_for_update().first()
    require_claim_snapshot(claim, None if execution is None else _execution_snapshot(execution))
    return execution


def prepare_execution(user_id, reservation_id, attempt_key, executor_incarnation, *, outer_binding=None):
    """Commit identity before admission; caller retains the non-persisted claim.

    This commits the caller's transaction. Invoke only at the explicit runtime
    boundary after an already committed raw credit reservation, before sending
    any sensitive inputs to a worker. It is not wired into dispatch yet.
    """
    incarnation = validate_preparation(attempt_key, executor_incarnation)
    with _owner_transaction(user_id):
        if not _consent_allows_admission(user_id):
            raise ExecutionUnavailable('Execution unavailable')
        from src.services.owner_http_operation_service import require_admission_for_locked_owner
        outer_id = require_admission_for_locked_owner(user_id, outer_binding)
        if unresolved_execution_query(user_id).first():
            raise ActiveExecutionExists('Execution disposition is unresolved')
        reservation = CreditLedgerEntry.query.filter_by(id=reservation_id, user_id=user_id).populate_existing().with_for_update().first()
        if not _raw_reservation(reservation, attempt_key):
            raise ExecutionUnavailable('Execution unavailable')
        token = secrets.token_urlsafe(32)
        execution = AIExecution(user_id=user_id, reservation_id=reservation_id,
            outer_operation_id=outer_id,
            request_fingerprint=sha256(attempt_key.encode()).hexdigest(),
            executor_incarnation=incarnation, executor_claim_hash=sha256(token.encode()).hexdigest())
        db.session.add(execution)
        db.session.flush()
        claim = ExecutionClaim(execution.id, token)
    return claim


def admit_execution(user_id, claim, *, outer_binding=None):
    """Commit permission for this exact execution, not an SDK completion claim."""
    with _owner_transaction(user_id):
        execution = _claimed_execution(user_id, claim)
        snapshot = _execution_snapshot(execution)
        if not admission_candidate(snapshot):
            return False
        reservation = CreditLedgerEntry.query.filter_by(
            id=execution.reservation_id, user_id=user_id,
        ).populate_existing().with_for_update().first()
        valid_reservation = reservation_matches_execution(_reservation_snapshot(reservation), snapshot)
        from src.services.owner_http_operation_service import (
            OuterOperationUnavailable, require_admission_for_locked_owner,
        )
        try:
            outer_matches = execution.outer_operation_id == require_admission_for_locked_owner(user_id, outer_binding)
        except OuterOperationUnavailable:
            outer_matches = False
        consented = (execution.stop_requested_at is None and valid_reservation
            and outer_matches and _consent_allows_admission(user_id))
        admitted, changes = admission_transition(snapshot, valid_reservation=valid_reservation,
            outer_matches=outer_matches, consented=consented, now=utc_now())
        _apply_changes(execution, changes)
    return admitted


def request_stop_for_locked_owner(user_id):
    """Append stop intent inside an existing owner-locked privacy transaction.

    No commit and no advisory-lock acquisition here: record_consent already
    holds the User row. Acquiring an advisory lock after it would invert the
    erasure/dispatch order. The integrating privacy caller owns this boundary.
    """
    executions = AIExecution.query.filter_by(
        user_id=user_id, local_exit_confirmed_at=None,
    ).order_by(AIExecution.id).populate_existing().with_for_update().all()
    for execution in executions:
        execution.stop_requested_at = execution.stop_requested_at or utc_now()
        if execution.admission_state == 'PREPARED':
            execution.admission_state = 'DENIED'
    db.session.flush()
    return len(executions)


def request_execution_stop(user_id):
    with _owner_transaction(user_id):
        return request_stop_for_locked_owner(user_id)


def unresolved_execution_query(user_id):
    """Local exit alone cannot authorize destruction of uncertain billing state."""
    return AIExecution.query.populate_existing().join(CreditLedgerEntry,
        AIExecution.reservation_id == CreditLedgerEntry.id).filter(
        AIExecution.user_id == user_id,
        or_(AIExecution.local_exit_confirmed_at.is_(None),
            AIExecution.provider_outcome == 'UNKNOWN',
            (CreditLedgerEntry.status == 'CHARGED')
            & CreditLedgerEntry.description.like(AI_INSIGHTS_ATTEMPT_PREFIX + '%')),
    )


def record_execution_unknown(user_id, claim):
    """Durably retain uncertainty; never clear a raw credit fence or retry it."""
    with _owner_transaction(user_id):
        execution = _claimed_execution(user_id, claim)
        _apply_changes(execution, unknown_transition(_execution_snapshot(execution)))
        result = execution.public_status()
    return result


def execution_stop_requested(user_id, claim):
    """Fresh, claim-bound control read; release all locks before SDK I/O.

    Call through the bounded registry process, not an unbounded in-process
    database callback. Exceptions are not evidence of revoked consent or exit.
    """
    with _owner_transaction(user_id):
        execution = _claimed_execution(user_id, claim)
        snapshot = _execution_snapshot(execution)
        if stop_marked(snapshot) or not _consent_allows_admission(user_id):
            return True
        if execution.outer_operation_id is not None:
            from src.models.owner_http_operation import OwnerHTTPOperation
            outer = OwnerHTTPOperation.query.populate_existing().filter_by(
                id=execution.outer_operation_id, user_id=user_id).first()
            if outer_stop_requested(None if outer is None else {name: getattr(outer, name)
                    for name in ('local_state', 'stop_requested_at', 'exit_confirmed_at')}):
                return True
        reservation = CreditLedgerEntry.query.filter_by(
            id=execution.reservation_id, user_id=user_id,
        ).populate_existing().with_for_update().first()
        return not reservation_matches_execution(_reservation_snapshot(reservation), snapshot)


def record_observed_local_exit(user_id, claim, provider_outcome, *, input_attempted=None):
    """Trusted runtime hook after OS exit evidence; not a public evidence API.

    A local stop with UNKNOWN remote outcome is still financially unresolved.
    The future runtime integration must produce real exit evidence before this
    hook. Passing an outcome here alone proves no native behavior.
    """
    validate_exit_evidence(provider_outcome, input_attempted)
    with _owner_transaction(user_id):
        execution = _claimed_execution(user_id, claim)
        _apply_changes(execution, exit_transition(_execution_snapshot(execution), provider_outcome,
            input_attempted=input_attempted, now=utc_now()))
        result = execution.public_status()
    return result
