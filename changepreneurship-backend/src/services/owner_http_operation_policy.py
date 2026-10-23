"""Pure parent authority/transition/status policy; never native exit evidence."""
from hashlib import sha256
import hmac

from src.services.owner_http_operation_identity import OuterOperationUnavailable, _authority, _binding

USER_ERASURE_ADVISORY_LOCK_NAMESPACE = 0x43485052  # canonical CHPR owner fence
PARENT_SNAPSHOT_FIELDS = ('id', 'user_id', 'request_incarnation',
    'supervisor_incarnation', 'worker_incarnation', 'binding_claim_hash',
    'exit_capability_hash', 'local_state', 'stop_requested_at', 'exit_confirmed_at')


def require_binding_snapshot(binding, row):
    binding = _binding(binding)
    if (row is None or row['id'] != binding.operation_id
            or (row['request_incarnation'], row['supervisor_incarnation'], row['worker_incarnation'])
                != (binding.request_incarnation, binding.supervisor_incarnation, binding.worker_incarnation)
            or not hmac.compare_digest(row['binding_claim_hash'], sha256(binding.token.encode('ascii')).hexdigest())):
        raise OuterOperationUnavailable('Outer operation unavailable')


def require_running_binding_for_owner(user_id, row, *, consented):
    if (row['user_id'] != user_id or row['local_state'] != 'RUNNING'
            or row['exit_confirmed_at'] is not None or row['stop_requested_at'] is not None or not consented):
        raise OuterOperationUnavailable('Outer operation unavailable')


def require_parent_snapshot(authority, observed_owner, row):
    """After canonical locks: forbid late binding, wrong identity or capability."""
    binding = _authority(authority)
    require_binding_snapshot(binding, row)
    if (row['user_id'] != observed_owner
            or not hmac.compare_digest(row['exit_capability_hash'], sha256(authority.exit_capability.encode('ascii')).hexdigest())):
        raise OuterOperationUnavailable('Outer operation unavailable')


def parent_final_transition(row, *, observed_exit, now=None):
    """Monotone bookkeeping only; caller must already possess exit evidence."""
    if type(observed_exit) is not bool:
        raise OuterOperationUnavailable('Outer operation unavailable')
    if row['exit_confirmed_at'] is not None:
        return row['local_state'], row['exit_confirmed_at']
    if observed_exit:
        if now is None:
            raise OuterOperationUnavailable('Outer operation unavailable')
        return 'EXIT_CONFIRMED', now
    return 'UNKNOWN', None


def require_parent_update_allowed(owner_deleted, exit_confirmed_at):
    # Match the existing assessment before_flush fence. An existing terminal
    # row is read-only; do not silently grant new writes for tombstoned owners.
    if owner_deleted and exit_confirmed_at is None:
        raise ValueError('deleted accounts cannot receive new data')


def outer_public_status(local_state, stop_requested_at, exit_confirmed_at):
    return {'local_state': local_state,
        'stop_requested': stop_requested_at is not None,
        'execution_unresolved': exit_confirmed_at is None,
        'local_stop_pending': stop_requested_at is not None and exit_confirmed_at is None,
        'remote_cancellation_confirmed': False}
