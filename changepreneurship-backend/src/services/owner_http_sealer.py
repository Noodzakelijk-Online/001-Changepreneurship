"""One-use Core-only parent finalizer. No Flask, models, auth or retry API.

This persists the trusted parent's decision; a SQL capability is not OS exit
evidence. Guard, original process-handle observation and ACK ownership remain
in owner_http_registry_runtime. No connection/query occurs during warmup.
"""
from datetime import UTC, datetime

from sqlalchemy import create_engine, text

from src.services.owner_http_operation_identity import OuterOperationUnavailable, _authority
from src.services.owner_http_operation_policy import (
    USER_ERASURE_ADVISORY_LOCK_NAMESPACE, outer_public_status,
    parent_final_transition, require_parent_snapshot, require_parent_update_allowed,
)


def _observe_owner(connection, operation_id):
    identity = connection.execute(text('SELECT user_id FROM owner_http_operation WHERE id=:id'),
        {'id': operation_id}).mappings().first()
    if identity is None:
        raise OuterOperationUnavailable('Outer operation unavailable')
    return identity['user_id']


def _locked_parent(connection, authority):
    binding = _authority(authority)
    observed_owner = _observe_owner(connection, binding.operation_id)
    owner_deleted = False
    if observed_owner is not None:
        connection.execute(text('SELECT pg_advisory_xact_lock(:namespace, :owner)'),
            {'namespace': USER_ERASURE_ADVISORY_LOCK_NAMESPACE, 'owner': observed_owner})
        # Same canonical order and existing deleted-account write fence. Read
        # only scalar identity/sentinel, never hydrate a founder entity.
        owner = connection.execute(text('SELECT id,(password_hash=\'DELETED\') AS is_deleted '
            'FROM "user" WHERE id=:owner FOR UPDATE'),
            {'owner': observed_owner}).mappings().first()
        if owner is None:
            raise OuterOperationUnavailable('Outer operation unavailable')
        owner_deleted = owner['is_deleted']
    row = connection.execute(text('SELECT id,user_id,request_incarnation,'
        'supervisor_incarnation,worker_incarnation,binding_claim_hash,exit_capability_hash,'
        'local_state,stop_requested_at,exit_confirmed_at '
        'FROM owner_http_operation WHERE id=:id FOR UPDATE'),
        {'id': binding.operation_id}).mappings().first()
    # An initially unbound row may have bound while waiting. Do not acquire a
    # new User lock here: reject and rollback rather than invert lock order.
    require_parent_snapshot(authority, observed_owner, row)
    require_parent_update_allowed(owner_deleted, row['exit_confirmed_at'])
    return row


class ParentSealer:
    """Fixed exit/unknown only, one fresh transaction and no uncertainty replay."""
    __slots__ = ('_engine', '_authority', '_used', '_closed')

    def __init__(self, database_url, authority):
        from src.services.owner_http_registry_runtime import _authority_wire, _validate_configuration
        binding = _authority(authority)
        _validate_configuration({'database_url': database_url, 'role': 'sealer',
            'authority': _authority_wire(authority)})
        self._authority, self._used, self._closed = authority, False, False
        # Retain the existing dialect, URL semantics, pool and fixed settings.
        # Engine construction imports the driver but never opens a connection.
        self._engine = create_engine(database_url, pool_size=1, max_overflow=0,
            pool_timeout=1, pool_pre_ping=False, echo=False, connect_args={
                'connect_timeout': 2,
                'application_name': 'outer-registry-' + binding.supervisor_incarnation,
                'options': '-c statement_timeout=1000 -c lock_timeout=500 -c idle_in_transaction_session_timeout=1000'})

    def seal(self, *, observed_exit):
        if self._used or self._closed or type(observed_exit) is not bool:
            raise OuterOperationUnavailable('Outer operation unavailable')
        self._used = True  # even a lost connect/commit ACK never permits replay
        try:
            with self._engine.begin() as connection:
                row = _locked_parent(connection, self._authority)
                state, exited_at = parent_final_transition(row, observed_exit=observed_exit,
                    now=datetime.now(UTC).replace(tzinfo=None) if observed_exit else None)
                if row['exit_confirmed_at'] is None:
                    changed = connection.execute(text('UPDATE owner_http_operation '
                        'SET local_state=:state,exit_confirmed_at=:exited WHERE id=:id'),
                        {'state': state, 'exited': exited_at, 'id': row['id']})
                    if changed.rowcount != 1:
                        raise OuterOperationUnavailable('Outer operation unavailable')
                status = outer_public_status(state, row['stop_requested_at'], exited_at)
            # COMMIT must return before the caller can emit its acknowledgement.
            return status
        finally:
            self.close()

    def close(self):
        if not self._closed:
            self._closed = True
            self._engine.dispose()
