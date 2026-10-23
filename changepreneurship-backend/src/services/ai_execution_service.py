"""Durable admission/stop state. Runtime, privacy routes and billing stay separate.

This foundation does not start/kill children or certify caller-supplied evidence.
Only trusted runtime code may record observed local exit. No lease expiry,
heartbeat, exception or database rollback is interpreted as cancellation.
"""
from contextlib import contextmanager
from dataclasses import dataclass, field
from hashlib import sha256
import hmac
import re
import secrets
from uuid import UUID

from sqlalchemy import or_

from src.models.ai_execution import AIExecution, utc_now
from src.models.assessment import User, db, lock_user_erasure_fences
from src.models.credits import AI_INSIGHTS_ATTEMPT_PREFIX, CATEGORY_AI_REASONING, CreditLedgerEntry
from src.models.data_consent_log import (
    CATEGORY_AI_PROCESSING, CATEGORY_SENSITIVE, get_user_consent_status,
)


class ExecutionUnavailable(RuntimeError):
    """Missing/stale/wrong-owner claims are deliberately indistinguishable."""


class ActiveExecutionExists(RuntimeError):
    pass


def _raw_reservation(reservation, attempt_key=None):
    description = None if reservation is None else reservation.description
    return (reservation is not None and reservation.status == 'CHARGED'
        and reservation.refunded_at is None
        and reservation.action_type == 'ai_insights_report'
        and reservation.category == CATEGORY_AI_REASONING
        and isinstance(description, str)
        and re.fullmatch(re.escape(AI_INSIGHTS_ATTEMPT_PREFIX) + r'[0-9a-f]{64}', description) is not None
        and (attempt_key is None or description == attempt_key))


@dataclass(frozen=True)
class ExecutionClaim:
    execution_id: str
    token: str = field(repr=False)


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
    return status.get(CATEGORY_AI_PROCESSING, False) and status.get(CATEGORY_SENSITIVE, False)


def _claimed_execution(user_id, claim):
    if (not isinstance(claim, ExecutionClaim) or not isinstance(claim.token, str)
            or not 32 <= len(claim.token) <= 128):
        raise ExecutionUnavailable('Execution unavailable')
    execution = AIExecution.query.filter_by(id=claim.execution_id, user_id=user_id).populate_existing().with_for_update().first()
    digest = sha256(claim.token.encode()).hexdigest()
    if execution is None or not hmac.compare_digest(execution.executor_claim_hash, digest):
        raise ExecutionUnavailable('Execution unavailable')
    return execution


def prepare_execution(user_id, reservation_id, attempt_key, executor_incarnation, *, outer_binding=None):
    """Commit identity before admission; caller retains the non-persisted claim.

    This commits the caller's transaction. Invoke only at the explicit runtime
    boundary after an already committed raw credit reservation, before sending
    any sensitive inputs to a worker. It is not wired into dispatch yet.
    """
    if (not isinstance(attempt_key, str)
            or re.fullmatch(re.escape(AI_INSIGHTS_ATTEMPT_PREFIX) + r'[0-9a-f]{64}', attempt_key) is None):
        raise ValueError('A raw AI reservation identity is required')
    try:
        incarnation = str(UUID(executor_incarnation))
    except (ValueError, TypeError, AttributeError):
        raise ValueError('An opaque executor incarnation UUID is required') from None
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
        if execution.admission_state != 'PREPARED' or execution.local_state != 'NOT_STARTED':
            return False
        reservation = CreditLedgerEntry.query.filter_by(
            id=execution.reservation_id, user_id=user_id,
        ).populate_existing().with_for_update().first()
        valid_reservation = (_raw_reservation(reservation)
            and sha256(reservation.description.encode()).hexdigest() == execution.request_fingerprint)
        from src.services.owner_http_operation_service import (
            OuterOperationUnavailable, require_admission_for_locked_owner,
        )
        try:
            outer_matches = execution.outer_operation_id == require_admission_for_locked_owner(user_id, outer_binding)
        except OuterOperationUnavailable:
            outer_matches = False
        if (execution.stop_requested_at is not None or not valid_reservation
                or not outer_matches or not _consent_allows_admission(user_id)):
            execution.admission_state = 'DENIED'
            execution.stop_requested_at = execution.stop_requested_at or utc_now()
            return False
        execution.admission_state = 'ADMITTED'
        execution.local_state = 'RUNNING'
        execution.provider_outcome = 'UNKNOWN'
        execution.admitted_at = utc_now()
    return True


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
        if execution.local_exit_confirmed_at is None:
            execution.local_state = 'UNKNOWN'
        result = execution.public_status()
    return result


def execution_stop_requested(user_id, claim):
    """Fresh, claim-bound control read; release all locks before SDK I/O.

    Call through the bounded registry process, not an unbounded in-process
    database callback. Exceptions are not evidence of revoked consent or exit.
    """
    with _owner_transaction(user_id):
        execution = _claimed_execution(user_id, claim)
        if (execution.local_exit_confirmed_at is not None
                or execution.admission_state == 'DENIED'
                or execution.stop_requested_at is not None
                or not _consent_allows_admission(user_id)):
            return True
        if execution.outer_operation_id is not None:
            from src.models.owner_http_operation import OwnerHTTPOperation
            outer = OwnerHTTPOperation.query.populate_existing().filter_by(
                id=execution.outer_operation_id, user_id=user_id).first()
            if (outer is None or outer.local_state != 'RUNNING'
                    or outer.stop_requested_at is not None or outer.exit_confirmed_at is not None):
                return True
        reservation = CreditLedgerEntry.query.filter_by(
            id=execution.reservation_id, user_id=user_id,
        ).populate_existing().with_for_update().first()
        return (not _raw_reservation(reservation)
            or sha256(reservation.description.encode()).hexdigest() != execution.request_fingerprint)


def record_observed_local_exit(user_id, claim, provider_outcome, *, input_attempted=None):
    """Trusted runtime hook after OS exit evidence; not a public evidence API.

    A local stop with UNKNOWN remote outcome is still financially unresolved.
    The future runtime integration must produce real exit evidence before this
    hook. Passing an outcome here alone proves no native behavior.
    """
    if provider_outcome not in ('NOT_DISPATCHED', 'UNKNOWN', 'SUCCEEDED', 'REJECTED'):
        raise ValueError('Invalid provider disposition')
    if input_attempted is not None and type(input_attempted) is not bool:
        raise ValueError('Invalid input transmission evidence')
    if ((provider_outcome == 'NOT_DISPATCHED' and input_attempted is True)
            or (provider_outcome in ('SUCCEEDED', 'REJECTED') and input_attempted is False)):
        raise ValueError('Disposition conflicts with input evidence')
    with _owner_transaction(user_id):
        execution = _claimed_execution(user_id, claim)
        if execution.local_exit_confirmed_at is None:
            admitted = execution.admission_state == 'ADMITTED'
            if ((provider_outcome == 'NOT_DISPATCHED' and admitted and input_attempted is not False)
                    or (provider_outcome in ('SUCCEEDED', 'REJECTED') and not admitted)):
                raise ValueError('Disposition conflicts with admission')
            execution.local_state = 'EXIT_CONFIRMED'
            execution.local_exit_confirmed_at = utc_now()
            execution.provider_outcome = provider_outcome
        result = execution.public_status()
    return result
