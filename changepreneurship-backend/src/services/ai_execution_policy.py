"""Pure execution identity/decisions. Never SQL, a provider or OS exit evidence."""
from dataclasses import dataclass, field
from datetime import UTC, datetime
from hashlib import sha256
import hmac
import re
from uuid import UUID

AI_INSIGHTS_ATTEMPT_PREFIX = 'ai-insights-attempt:v1:'
CATEGORY_AI_REASONING = 'AI_REASONING'
EXECUTION_FIELDS = ('id', 'user_id', 'reservation_id', 'outer_operation_id',
    'request_fingerprint', 'executor_incarnation', 'executor_claim_hash',
    'admission_state', 'local_state', 'provider_outcome', 'created_at',
    'admitted_at', 'stop_requested_at', 'local_exit_confirmed_at')
RESERVATION_FIELDS = ('status', 'refunded_at', 'action_type', 'category', 'description')
PUBLIC_STATUS_FIELDS = ('admission_state', 'local_state', 'provider_outcome',
    'stop_requested_at', 'local_exit_confirmed_at')


class ExecutionUnavailable(RuntimeError):
    """Missing/stale/wrong-owner claims are deliberately indistinguishable."""


class ActiveExecutionExists(RuntimeError):
    pass


@dataclass(frozen=True)
class ExecutionClaim:
    execution_id: str
    token: str = field(repr=False)


def utc_now():
    return datetime.now(UTC).replace(tzinfo=None)


def raw_reservation(reservation, attempt_key=None):
    description = None if reservation is None else reservation['description']
    return (reservation is not None and reservation['status'] == 'CHARGED'
        and reservation['refunded_at'] is None
        and reservation['action_type'] == 'ai_insights_report'
        and reservation['category'] == CATEGORY_AI_REASONING
        and isinstance(description, str)
        and re.fullmatch(re.escape(AI_INSIGHTS_ATTEMPT_PREFIX) + r'[0-9a-f]{64}', description) is not None
        and (attempt_key is None or description == attempt_key))


def validate_preparation(attempt_key, executor_incarnation):
    if (not isinstance(attempt_key, str)
            or re.fullmatch(re.escape(AI_INSIGHTS_ATTEMPT_PREFIX) + r'[0-9a-f]{64}', attempt_key) is None):
        raise ValueError('A raw AI reservation identity is required')
    try:
        return str(UUID(executor_incarnation))
    except (ValueError, TypeError, AttributeError):
        raise ValueError('An opaque executor incarnation UUID is required') from None


def validate_claim(claim):
    if (not isinstance(claim, ExecutionClaim) or not isinstance(claim.token, str)
            or not 32 <= len(claim.token) <= 128):
        raise ExecutionUnavailable('Execution unavailable')
    return claim


def require_claim_snapshot(claim, row):
    validate_claim(claim)
    digest = sha256(claim.token.encode()).hexdigest()
    if row is None or not hmac.compare_digest(row['executor_claim_hash'], digest):
        raise ExecutionUnavailable('Execution unavailable')


def consent_allows_admission(status):
    return status.get('AI_PROCESSING', False) and status.get('SENSITIVE_DATA', False)


def admission_candidate(row):
    return row['admission_state'] == 'PREPARED' and row['local_state'] == 'NOT_STARTED'


def reservation_matches_execution(reservation, row):
    return (raw_reservation(reservation)
        and sha256(reservation['description'].encode()).hexdigest() == row['request_fingerprint'])


def admission_transition(row, *, valid_reservation, outer_matches, consented, now):
    if not admission_candidate(row):
        return False, {}
    if (row['stop_requested_at'] is not None or not valid_reservation or not outer_matches or not consented):
        return False, {'admission_state': 'DENIED', 'stop_requested_at': row['stop_requested_at'] or now}
    return True, {'admission_state': 'ADMITTED', 'local_state': 'RUNNING',
        'provider_outcome': 'UNKNOWN', 'admitted_at': now}


def stop_marked(row):
    return (row['local_exit_confirmed_at'] is not None or row['admission_state'] == 'DENIED'
        or row['stop_requested_at'] is not None)


def outer_stop_requested(row):
    return (row is None or row['local_state'] != 'RUNNING'
        or row['stop_requested_at'] is not None or row['exit_confirmed_at'] is not None)


def unknown_transition(row):
    return {'local_state': 'UNKNOWN'} if row['local_exit_confirmed_at'] is None else {}


def validate_exit_evidence(provider_outcome, input_attempted):
    if provider_outcome not in ('NOT_DISPATCHED', 'UNKNOWN', 'SUCCEEDED', 'REJECTED'):
        raise ValueError('Invalid provider disposition')
    if input_attempted is not None and type(input_attempted) is not bool:
        raise ValueError('Invalid input transmission evidence')
    if ((provider_outcome == 'NOT_DISPATCHED' and input_attempted is True)
            or (provider_outcome in ('SUCCEEDED', 'REJECTED') and input_attempted is False)):
        raise ValueError('Disposition conflicts with input evidence')


def exit_transition(row, provider_outcome, *, input_attempted, now):
    validate_exit_evidence(provider_outcome, input_attempted)
    if row['local_exit_confirmed_at'] is not None:
        return {}
    admitted = row['admission_state'] == 'ADMITTED'
    if ((provider_outcome == 'NOT_DISPATCHED' and admitted and input_attempted is not False)
            or (provider_outcome in ('SUCCEEDED', 'REJECTED') and not admitted)):
        raise ValueError('Disposition conflicts with admission')
    return {'local_state': 'EXIT_CONFIRMED', 'local_exit_confirmed_at': now,
        'provider_outcome': provider_outcome}


def execution_public_status(row):
    return {'admission_state': row['admission_state'], 'local_state': row['local_state'],
        'provider_outcome': row['provider_outcome'],
        'stop_requested': row['stop_requested_at'] is not None,
        'execution_unresolved': row['local_exit_confirmed_at'] is None,
        'local_stop_pending': row['stop_requested_at'] is not None and row['local_exit_confirmed_at'] is None,
        'provider_reconciliation_pending': row['provider_outcome'] == 'UNKNOWN',
        'remote_cancellation_confirmed': False}
