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
import re
import secrets
from uuid import UUID, uuid4

from src.models.assessment import User, UserSession, db, lock_user_erasure_fences
from src.models.ai_execution import utc_now
from src.models.owner_http_operation import OwnerHTTPOperation
from src.models.data_consent_log import CATEGORY_AI_PROCESSING, CATEGORY_SENSITIVE, get_user_consent_status


class OuterOperationUnavailable(RuntimeError):
    """Missing, stale, stopped and wrong-role claims are indistinguishable."""


class _AuthenticationExpired(RuntimeError):
    """Rollback a prospective binding before returning an authentication denial."""


class _PrivateValue:
    __slots__ = ()

    def __setattr__(self, _name, _value):
        raise AttributeError('Private operation claims are immutable')

    def __delattr__(self, _name):
        raise AttributeError('Private operation claims are immutable')

    def __repr__(self):
        return 'PrivateOuterOperationClaim()'

    def __bool__(self):
        raise TypeError('Inspect the explicit operation disposition')


class OwnerHTTPBinding(_PrivateValue):
    __slots__ = ('operation_id', 'request_incarnation', 'supervisor_incarnation', 'worker_incarnation', 'token')

    def __init__(self, operation_id, request_incarnation, supervisor_incarnation, worker_incarnation, token):
        for field, value in zip(self.__slots__, (operation_id, request_incarnation,
                supervisor_incarnation, worker_incarnation, token), strict=True):
            object.__setattr__(self, field, value)


class OwnerHTTPAuthority(_PrivateValue):
    __slots__ = ('binding', 'exit_capability')

    def __init__(self, binding, exit_capability):
        object.__setattr__(self, 'binding', binding)
        object.__setattr__(self, 'exit_capability', exit_capability)


def new_operation_authority():
    """Generate identity before mutation, so a lost prepare ACK remains known."""
    return OwnerHTTPAuthority(OwnerHTTPBinding(str(uuid4()), secrets.token_hex(16),
        str(uuid4()), str(uuid4()), secrets.token_urlsafe(32)), secrets.token_urlsafe(32))


def _binding(claim):
    if type(claim) is not OwnerHTTPBinding:
        raise OuterOperationUnavailable('Outer operation unavailable')
    try:
        if (any(str(UUID(value)) != value for value in
                (claim.operation_id, claim.supervisor_incarnation, claim.worker_incarnation))
                or not isinstance(claim.request_incarnation, str)
                or re.fullmatch('[0-9a-f]{32}', claim.request_incarnation) is None
                or not isinstance(claim.token, str) or re.fullmatch('[A-Za-z0-9_-]{32,128}', claim.token) is None):
            raise ValueError
    except (ValueError, TypeError, AttributeError):
        raise OuterOperationUnavailable('Outer operation unavailable') from None
    return claim


def _authority(authority):
    if (type(authority) is not OwnerHTTPAuthority or not isinstance(authority.exit_capability, str)
            or re.fullmatch('[A-Za-z0-9_-]{32,128}', authority.exit_capability) is None):
        raise OuterOperationUnavailable('Outer operation unavailable')
    binding = _binding(authority.binding)
    if hmac.compare_digest(binding.token, authority.exit_capability):
        raise OuterOperationUnavailable('Outer operation unavailable')
    return binding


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
    if identity.user_id is not None:
        _owner_lock(identity.user_id, allow_deleted=True)
    row = _claimed_row(binding)
    if (row.user_id != identity.user_id or not hmac.compare_digest(row.exit_capability_hash,
            sha256(authority.exit_capability.encode('ascii')).hexdigest())):
        raise OuterOperationUnavailable('Outer operation unavailable')
    return row


def record_outer_unknown(authority):
    with _transaction():
        row = _parent_row(authority)
        if row.exit_confirmed_at is None:
            row.local_state = 'UNKNOWN'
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
            row.local_state, row.exit_confirmed_at = 'EXIT_CONFIRMED', utc_now()
        status = row.public_status()
    return status
