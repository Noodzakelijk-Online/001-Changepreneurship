"""Durable outer lifetime policy, not an OS observer or public evidence API.

Mutators own a fresh transaction. Runtime must prepare before forwarding input,
bind before founder reads, and confirm exit only after original-handle/cleanup
evidence via bounded registry I/O. Calling this bookkeeping module proves no
native behavior; no timeout/TTL/PID/child JSON stands in for exit observation.
"""
from contextlib import contextmanager
from datetime import datetime
from hashlib import sha256
import hmac

from src.services.owner_http_operation_identity import (
    OuterOperationUnavailable, OwnerHTTPAuthority, OwnerHTTPBinding, _PrivateValue,
    _authority, _binding, new_operation_authority,
)

from src.models.assessment import User, UserSession, db, lock_user_erasure_fences
from src.models.ai_execution import utc_now
from src.models.owner_http_operation import OwnerHTTPOperation
from src.models.data_consent_log import CATEGORY_AI_PROCESSING, CATEGORY_SENSITIVE, get_user_consent_status
from src.services.owner_http_operation_policy import (
    PARENT_SNAPSHOT_FIELDS, parent_final_transition, require_parent_snapshot, require_parent_update_allowed,
)


class _AuthenticationExpired(RuntimeError):
    """Rollback a prospective binding before returning an authentication denial."""


@contextmanager
def _transaction():
    session = db.session()
    if session.in_transaction():
        raise OuterOperationUnavailable('Explicit fresh transaction handoff required')
    try:
        yield
        session.commit()
    except Exception:
        session.rollback()
        raise


def _owner_lock(user_id, *, allow_deleted=False):
    if type(user_id) is not int or user_id <= 0:
        raise OuterOperationUnavailable('Outer operation unavailable')
    lock_user_erasure_fences([user_id])
    owner = db.session.query(User.id, (User.password_hash == 'DELETED').label('is_deleted')).filter(
        User.id == user_id).with_for_update().first()
    if owner is None or (not allow_deleted and owner.is_deleted):
        raise OuterOperationUnavailable('Outer operation unavailable')
    return owner


def _consented(user_id):
    status = get_user_consent_status(user_id)
    return status.get(CATEGORY_AI_PROCESSING, False) and status.get(CATEGORY_SENSITIVE, False)


def _claimed_row(binding):
    binding = _binding(binding)
    row = OwnerHTTPOperation.query.populate_existing().filter_by(id=binding.operation_id).with_for_update().first()
    if (row is None or (row.request_incarnation, row.supervisor_incarnation, row.worker_incarnation)
            != (binding.request_incarnation, binding.supervisor_incarnation, binding.worker_incarnation)
            or not hmac.compare_digest(row.binding_claim_hash, sha256(binding.token.encode('ascii')).hexdigest())):
        raise OuterOperationUnavailable('Outer operation unavailable')
    return row


def unresolved_outer_query(user_id):
    return OwnerHTTPOperation.query.populate_existing().filter_by(user_id=user_id, exit_confirmed_at=None)


def prepare_operation(authority):
    binding = _authority(authority)
    with _transaction():
        # Never upsert/recreate after a missing prepare acknowledgement.
        db.session.add(OwnerHTTPOperation(id=binding.operation_id,
            request_incarnation=binding.request_incarnation,
            supervisor_incarnation=binding.supervisor_incarnation,
            worker_incarnation=binding.worker_incarnation,
            binding_claim_hash=sha256(binding.token.encode('ascii')).hexdigest(),
            exit_capability_hash=sha256(authority.exit_capability.encode('ascii')).hexdigest()))
    return True


def _bind_owner_locked(binding, user_id):
    """Caller owns the canonical User fence and the fresh transaction."""
    row = _claimed_row(binding)
    if (row.user_id is not None or row.local_state != 'PREPARED'
            or row.stop_requested_at is not None or row.exit_confirmed_at is not None):
        raise OuterOperationUnavailable('Outer operation unavailable')
    if not _consented(user_id):
        row.local_state, row.stop_requested_at = 'UNKNOWN', utc_now()
        return False
    from src.services.ai_execution_service import unresolved_execution_query
    if unresolved_outer_query(user_id).first() or unresolved_execution_query(user_id).first():
        raise OuterOperationUnavailable('Outer operation unavailable')
    row.user_id, row.bound_at, row.local_state = user_id, utc_now(), 'RUNNING'
    return True


def bind_owner(binding, user_id):
    """Trusted scalar authentication supplies owner; no caller JSON owner API."""
    with _transaction():
        _owner_lock(user_id)
        return _bind_owner_locked(binding, user_id)


def authenticate_and_bind_owner(binding, selected_token, *, bind_for_ai):
    """Authenticate scalars and bind in ONE fresh, explicitly committed TX.

    The selected credential comes from the existing HTTP credential selector,
    not a claimed user ID. No User/UserSession entity or founder data is loaded.
    Recheck identity/activity/expiry after canonical User then Session locking;
    transaction-start time must never hide expiry during a lock wait. For a
    method-only rejection, authentication does not require AI consent or bind.
    This private helper is not an endpoint and does not select cookie/header.
    """
    _binding(binding)
    if (not isinstance(selected_token, str) or not 1 <= len(selected_token) <= 8192
            or type(bind_for_ai) is not bool):
        raise OuterOperationUnavailable('Outer authentication unavailable')
    denied = {'owner_id': None, 'session_id': None, 'status_code': 401}
    try:
        with _transaction():
            candidate = db.session.query(UserSession.id, UserSession.user_id).filter_by(
                session_token=selected_token, is_active=True).first()
            if candidate is None:
                return denied
            owner = _owner_lock(candidate.user_id, allow_deleted=True)
            session = db.session.query(UserSession.id, UserSession.user_id,
                UserSession.expires_at, UserSession.is_active).filter_by(
                    id=candidate.id, user_id=candidate.user_id,
                    session_token=selected_token).with_for_update().first()
            if (owner.is_deleted or session is None or session.is_active is not True
                    or session.expires_at is None or datetime.utcnow() > session.expires_at):
                return denied
            status_code = 200
            if bind_for_ai:
                if not _bind_owner_locked(binding, candidate.user_id):
                    status_code = 403
            else:
                row = _claimed_row(binding)
                if (row.user_id is not None or row.local_state != 'PREPARED'
                        or row.stop_requested_at is not None or row.exit_confirmed_at is not None):
                    raise OuterOperationUnavailable('Outer operation unavailable')
            # Binding/consent/pending SQL may itself have waited. Returning a
            # denial inside _transaction here would COMMIT a RUNNING binding.
            if datetime.utcnow() > session.expires_at:
                raise _AuthenticationExpired
            # A 403 is authenticated but NOT bound. Keeping scalar identity
            # permits the unchanged per-user quota, not founder-data access.
            result = {'owner_id': candidate.user_id, 'session_id': candidate.id, 'status_code': status_code}
    except _AuthenticationExpired:
        return denied
    # Positive identity is not observable to the caller before COMMIT returns.
    return result


def require_admission_for_locked_owner(user_id, binding=None):
    """New-work permit only. Caller already holds the stable User row lock.

    Invalid explicit permits fail closed even with no other pending row. This
    does NOT override unresolved SDK records or authorize financial settlement.
    """
    if type(user_id) is not int or user_id <= 0:
        raise OuterOperationUnavailable('Outer operation unavailable')
    current = None
    if binding is not None:
        row = _claimed_row(binding)
        if (row.user_id != user_id or row.local_state != 'RUNNING'
                or row.exit_confirmed_at is not None or row.stop_requested_at is not None
                or not _consented(user_id)):
            raise OuterOperationUnavailable('Outer operation unavailable')
        current = row.id
    pending = unresolved_outer_query(user_id)
    if current is not None:
        pending = pending.filter(OwnerHTTPOperation.id != current)
    if pending.first() is not None:
        raise OuterOperationUnavailable('Outer operation unavailable')
    return current


def request_outer_stop_for_locked_owner(user_id):
    rows = unresolved_outer_query(user_id).order_by(OwnerHTTPOperation.id).with_for_update().all()
    for row in rows:
        row.stop_requested_at = row.stop_requested_at or utc_now()
    db.session.flush()
    return len(rows)


def _parent_row(authority):
    binding = _authority(authority)
    # Observe without locking a dependent row. If unbound becomes bound before
    # FOR UPDATE, fail this fresh transaction rather than invert User/row order.
    identity = db.session.query(OwnerHTTPOperation.user_id).filter_by(id=binding.operation_id).first()
    if identity is None:
        raise OuterOperationUnavailable('Outer operation unavailable')
    owner_deleted = False
    if identity.user_id is not None:
        owner_deleted = _owner_lock(identity.user_id, allow_deleted=True).is_deleted
    row = _claimed_row(binding)
    require_parent_snapshot(authority, identity.user_id,
        {name: getattr(row, name) for name in PARENT_SNAPSHOT_FIELDS})
    require_parent_update_allowed(owner_deleted, row.exit_confirmed_at)
    return row


def record_outer_unknown(authority):
    with _transaction():
        row = _parent_row(authority)
        if row.exit_confirmed_at is None:
            row.local_state, row.exit_confirmed_at = parent_final_transition(
                {'local_state': row.local_state, 'exit_confirmed_at': row.exit_confirmed_at},
                observed_exit=False)
        status = row.public_status()
    return status


def confirm_observed_outer_exit(authority):
    """Trusted supervisor-only hook AFTER original-handle exit and cleanup.

    Capability/SQL bookkeeping is not native exit evidence. Never expose this
    as an HTTP endpoint or give the capability to the executing HTTP child.
    """
    with _transaction():
        row = _parent_row(authority)
        if row.exit_confirmed_at is None:
            row.local_state, row.exit_confirmed_at = parent_final_transition(
                {'local_state': row.local_state, 'exit_confirmed_at': row.exit_confirmed_at},
                observed_exit=True, now=utc_now())
        status = row.public_status()
    return status
