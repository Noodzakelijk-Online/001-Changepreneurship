"""Fixed Core-only SDK registry adapter; no Flask, founder models or provider.

Guard/configuration precede construction in the worker. Warmup opens no DB
connection. Every command uses a fresh owner-fenced transaction; only its
completed commit permits a reply. Errors poison this instance, never reconnect
or retry a claim. This persists trusted runtime observations, not OS evidence.
"""
from contextlib import contextmanager
from hashlib import sha256
import secrets
from uuid import UUID, uuid4

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from src.services.ai_execution_policy import (
    AI_INSIGHTS_ATTEMPT_PREFIX, ActiveExecutionExists, ExecutionClaim, ExecutionUnavailable,
    admission_candidate, admission_transition, consent_allows_admission,
    execution_public_status, exit_transition, outer_stop_requested, raw_reservation,
    require_claim_snapshot, reservation_matches_execution, stop_marked,
    unknown_transition, utc_now, validate_claim, validate_exit_evidence, validate_preparation,
)
from src.services.owner_http_operation_identity import OuterOperationUnavailable, _binding
from src.services.owner_http_operation_policy import (
    USER_ERASURE_ADVISORY_LOCK_NAMESPACE, require_binding_snapshot, require_running_binding_for_owner,
)

_UPDATES = {
    frozenset({'local_state'}): 'local_state=:local_state',
    frozenset({'admission_state', 'stop_requested_at'}):
        'admission_state=:admission_state,stop_requested_at=:stop_requested_at',
    frozenset({'admission_state', 'local_state', 'provider_outcome', 'admitted_at'}):
        'admission_state=:admission_state,local_state=:local_state,provider_outcome=:provider_outcome,admitted_at=:admitted_at',
    frozenset({'local_state', 'local_exit_confirmed_at', 'provider_outcome'}):
        'local_state=:local_state,local_exit_confirmed_at=:local_exit_confirmed_at,provider_outcome=:provider_outcome',
}


class ExecutionRegistryStore:
    def __init__(self, database_url, incarnation):
        self._incarnation = str(UUID(incarnation))
        database = make_url(database_url)
        if (database.drivername != 'postgresql+psycopg' or not database.database
                or set(database.query) - {'sslmode', 'sslrootcert', 'sslcert', 'sslkey', 'channel_binding', 'hostaddr'}):
            raise ValueError('Unsupported registry database configuration')
        self._failed = self._closed = self._prepare_attempted = False
        self._engine = create_engine(database_url, pool_size=1, max_overflow=0,
            pool_timeout=1, pool_pre_ping=False, echo=False, connect_args={
                'connect_timeout': 2, 'application_name': 'cp_ai_registry_' + self._incarnation,
                'options': '-c statement_timeout=1000 -c lock_timeout=500 -c idle_in_transaction_session_timeout=1000'})

    def __enter__(self):
        if self._closed or self._failed:
            raise ExecutionUnavailable('Execution unavailable')
        return self

    def __exit__(self, *_error):
        self.close()

    def close(self):
        if not self._closed:
            self._closed = True
            self._engine.dispose()

    @contextmanager
    def _owner_transaction(self, user_id):
        try:
            if (self._closed or self._failed or not isinstance(user_id, int)
                    or isinstance(user_id, bool) or user_id <= 0):
                raise ExecutionUnavailable('Execution unavailable')
            with self._engine.begin() as connection:
                connection.execute(text('SELECT pg_advisory_xact_lock(:namespace,:owner)'),
                    {'namespace': USER_ERASURE_ADVISORY_LOCK_NAMESPACE, 'owner': user_id})
                owner = connection.execute(text('SELECT id,password_hash=\'DELETED\' AS is_deleted '
                    'FROM "user" WHERE id=:owner FOR UPDATE'), {'owner': user_id}).mappings().first()
                if owner is None or owner['is_deleted']:
                    raise ExecutionUnavailable('Execution unavailable')
                yield connection
            # The caller returns only after this COMMIT has acknowledged.
        except BaseException:
            self._failed = True
            self.close()
            raise

    @staticmethod
    def _consented(connection, user_id):
        rows = connection.execute(text('SELECT data_category,consent_given FROM data_consent_log '
            'WHERE id IN (SELECT MAX(id) FROM data_consent_log WHERE user_id=:owner GROUP BY data_category)'),
            {'owner': user_id}).mappings()
        return consent_allows_admission({row['data_category']: row['consent_given'] for row in rows})

    @staticmethod
    def _claimed_execution(connection, user_id, claim):
        validate_claim(claim)
        row = connection.execute(text('SELECT * FROM ai_execution WHERE id=:id AND user_id=:owner FOR UPDATE'),
            {'id': claim.execution_id, 'owner': user_id}).mappings().first()
        require_claim_snapshot(claim, row)
        return dict(row)

    @staticmethod
    def _reservation(connection, user_id, reservation_id):
        return connection.execute(text('SELECT status,refunded_at,action_type,category,description '
            'FROM credit_ledger_entry WHERE id=:id AND user_id=:owner FOR UPDATE'),
            {'id': reservation_id, 'owner': user_id}).mappings().first()

    def _require_outer(self, connection, user_id, binding):
        current = None
        if binding is not None:
            binding = _binding(binding)
            # Binding-only projection: the parent's exit capability/hash is
            # never selected or required by the SDK registry.
            row = connection.execute(text('SELECT id,user_id,request_incarnation,supervisor_incarnation,'
                'worker_incarnation,binding_claim_hash,local_state,stop_requested_at,exit_confirmed_at '
                'FROM owner_http_operation WHERE id=:id FOR UPDATE'), {'id': binding.operation_id}).mappings().first()
            require_binding_snapshot(binding, row)
            consented = (row['user_id'] == user_id and row['local_state'] == 'RUNNING'
                and row['exit_confirmed_at'] is None and row['stop_requested_at'] is None
                and self._consented(connection, user_id))
            require_running_binding_for_owner(user_id, row, consented=consented)
            current = row['id']
        query = ('SELECT id FROM owner_http_operation WHERE user_id=:owner '
            'AND exit_confirmed_at IS NULL')
        if current is not None:
            query += ' AND id<>:current'
        pending = connection.execute(text(query + ' LIMIT 1'), {'owner': user_id, 'current': current}).first()
        if pending is not None:
            raise OuterOperationUnavailable('Outer operation unavailable')
        return current

    @staticmethod
    def _update(connection, row, changes):
        if not changes:
            return
        assignment = _UPDATES.get(frozenset(changes))
        if assignment is None:
            raise ExecutionUnavailable('Execution unavailable')
        # Every assignment string above is fixed source, never an input field.
        changed = connection.execute(text('UPDATE ai_execution SET ' + assignment + ' WHERE id=:id'),
            {**changes, 'id': row['id']})
        if changed.rowcount != 1:
            raise ExecutionUnavailable('Execution unavailable')
        row.update(changes)

    def prepare_execution(self, user_id, reservation_id, attempt_key, executor_incarnation, *, outer_binding=None):
        if self._prepare_attempted or self._closed or self._failed:
            raise ExecutionUnavailable('Execution unavailable')
        self._prepare_attempted = True
        try:
            incarnation = validate_preparation(attempt_key, executor_incarnation)
            if incarnation != self._incarnation:
                raise ExecutionUnavailable('Execution unavailable')
            with self._owner_transaction(user_id) as connection:
                if not self._consented(connection, user_id):
                    raise ExecutionUnavailable('Execution unavailable')
                outer_id = self._require_outer(connection, user_id, outer_binding)
                unresolved = connection.execute(text('SELECT e.id FROM ai_execution e '
                    'JOIN credit_ledger_entry r ON e.reservation_id=r.id WHERE e.user_id=:owner AND '
                    '(e.local_exit_confirmed_at IS NULL OR e.provider_outcome=\'UNKNOWN\' '
                    'OR (r.status=\'CHARGED\' AND r.description LIKE :prefix)) LIMIT 1'),
                    {'owner': user_id, 'prefix': AI_INSIGHTS_ATTEMPT_PREFIX + '%'}).first()
                if unresolved is not None:
                    raise ActiveExecutionExists('Execution disposition is unresolved')
                if not raw_reservation(self._reservation(connection, user_id, reservation_id), attempt_key):
                    raise ExecutionUnavailable('Execution unavailable')
                token, execution_id = secrets.token_urlsafe(32), str(uuid4())
                values = {'id': execution_id, 'user_id': user_id, 'reservation_id': reservation_id,
                    'outer_operation_id': outer_id, 'request_fingerprint': sha256(attempt_key.encode()).hexdigest(),
                    'executor_incarnation': incarnation, 'executor_claim_hash': sha256(token.encode()).hexdigest(),
                    'admission_state': 'PREPARED', 'local_state': 'NOT_STARTED', 'provider_outcome': 'NOT_DISPATCHED',
                    'created_at': utc_now(), 'admitted_at': None, 'stop_requested_at': None, 'local_exit_confirmed_at': None}
                inserted = connection.execute(text('INSERT INTO ai_execution '
                    '(id,user_id,reservation_id,outer_operation_id,request_fingerprint,executor_incarnation,executor_claim_hash,'
                    'admission_state,local_state,provider_outcome,created_at,admitted_at,stop_requested_at,local_exit_confirmed_at) '
                    'VALUES (:id,:user_id,:reservation_id,:outer_operation_id,:request_fingerprint,:executor_incarnation,'
                    ':executor_claim_hash,:admission_state,:local_state,:provider_outcome,:created_at,:admitted_at,'
                    ':stop_requested_at,:local_exit_confirmed_at)'), values)
                if inserted.rowcount != 1:
                    raise ExecutionUnavailable('Execution unavailable')
                claim = ExecutionClaim(execution_id, token)
            return claim
        except BaseException:
            self._failed = True
            self.close()
            raise

    def admit_execution(self, user_id, claim, *, outer_binding=None):
        with self._owner_transaction(user_id) as connection:
            row = self._claimed_execution(connection, user_id, claim)
            if not admission_candidate(row):
                return False
            valid = reservation_matches_execution(self._reservation(connection, user_id, row['reservation_id']), row)
            try:
                outer_matches = row['outer_operation_id'] == self._require_outer(connection, user_id, outer_binding)
            except OuterOperationUnavailable:
                outer_matches = False
            consented = (row['stop_requested_at'] is None and valid and outer_matches and self._consented(connection, user_id))
            admitted, changes = admission_transition(row, valid_reservation=valid, outer_matches=outer_matches,
                consented=consented, now=utc_now())
            self._update(connection, row, changes)
        return admitted

    def execution_stop_requested(self, user_id, claim):
        with self._owner_transaction(user_id) as connection:
            row = self._claimed_execution(connection, user_id, claim)
            if stop_marked(row) or not self._consented(connection, user_id):
                return True
            if row['outer_operation_id'] is not None:
                outer = connection.execute(text('SELECT local_state,stop_requested_at,exit_confirmed_at '
                    'FROM owner_http_operation WHERE id=:id AND user_id=:owner'),
                    {'id': row['outer_operation_id'], 'owner': user_id}).mappings().first()
                if outer_stop_requested(outer):
                    return True
            return not reservation_matches_execution(self._reservation(connection, user_id, row['reservation_id']), row)

    def record_execution_unknown(self, user_id, claim):
        with self._owner_transaction(user_id) as connection:
            row = self._claimed_execution(connection, user_id, claim)
            self._update(connection, row, unknown_transition(row))
            result = execution_public_status(row)
        return result

    def record_observed_local_exit(self, user_id, claim, provider_outcome, *, input_attempted=None):
        try:
            validate_exit_evidence(provider_outcome, input_attempted)
        except BaseException:
            self._failed = True
            self.close()
            raise
        with self._owner_transaction(user_id) as connection:
            row = self._claimed_execution(connection, user_id, claim)
            self._update(connection, row, exit_transition(row, provider_outcome,
                input_attempted=input_attempted, now=utc_now()))
            result = execution_public_status(row)
        return result
