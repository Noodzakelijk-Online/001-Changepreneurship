"""Pure decisions/URL/commit boundaries; actual PG/native proof is separate."""
from contextlib import contextmanager
from datetime import datetime
from itertools import product
from types import SimpleNamespace
from uuid import uuid4

from flask import Flask
from psycopg.adapt import PyFormat
from psycopg.pq import Format
import pytest

from src.models.assessment import db
from src.models import ai_execution, credits
from src.services import ai_execution_policy as policy, ai_execution_service as orm
from src.services import ai_execution_registry_channel as channel
from src.services import ai_execution_registry_store as core
from tests.test_owner_http_sealer import _arguments, _dumper_signature


def test_existing_identity_constants_clock_and_errors_are_exact_reexports():
    for name in ('ExecutionClaim', 'ExecutionUnavailable', 'ActiveExecutionExists'):
        assert getattr(orm, name) is getattr(policy, name)
    assert channel.ExecutionClaim is policy.ExecutionClaim
    assert ai_execution.utc_now is policy.utc_now
    assert credits.AI_INSIGHTS_ATTEMPT_PREFIX == policy.AI_INSIGHTS_ATTEMPT_PREFIX
    assert credits.CATEGORY_AI_REASONING == policy.CATEGORY_AI_REASONING
    claim = policy.ExecutionClaim('synthetic', 'synthetic-private-token')
    assert claim.token not in repr(claim)
    with pytest.raises(AttributeError):
        claim.token = 'changed'


def test_public_status_never_requires_deferred_private_identity_or_hash_fields():
    narrow = SimpleNamespace(admission_state='ADMITTED', local_state='UNKNOWN', provider_outcome='UNKNOWN',
        stop_requested_at=None, local_exit_confirmed_at=None)
    assert ai_execution.AIExecution.public_status(narrow) == policy.execution_public_status(vars(narrow))


@pytest.mark.parametrize('url', [
    'postgresql+psycopg://synthetic:synthetic@127.0.0.1/test',
    'postgresql+psycopg://u%40%3A%2F%25%2B:p%20%2B%40%3A%2F%25@localhost:55432/db%2Fname',
    'postgresql+psycopg://u%C3%A9:p%C3%A9@[::1]:55432/db%C3%A9',
    'postgresql+psycopg:///test', 'postgresql+psycopg://:@localhost/test',
    'postgresql+psycopg://user@/test?hostaddr=127.0.0.1',
    'postgresql+psycopg://user@localhost/test?sslmode=verify-full&sslrootcert=%2Ftmp%2Fca%20file.pem',
    'postgresql+psycopg://user@localhost/test?sslcert=%2Ftmp%2Fclient.pem&sslkey=%2Ftmp%2Fkey.pem&channel_binding=require',
    'postgresql+psycopg://user@localhost/test?sslmode=&sslrootcert=',
    'postgresql+psycopg://user@localhost/test?sslmode=require&sslmode=verify-full',
])
def test_sdk_core_keeps_former_worker_exact_connect_arguments(url):
    incarnation = str(uuid4())
    store = core.ExecutionRegistryStore(url, incarnation)
    try:
        actual = _arguments(store._engine)
    finally:
        store.close()
    # Exact old worker engine configuration, not a database double. Intercept
    # both engines' actual DBAPI arguments before opening a connection.
    app = Flask('ai-registry-' + incarnation)
    app.config.update(SQLALCHEMY_DATABASE_URI=url, SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ECHO=False, SQLALCHEMY_ENGINE_OPTIONS={'pool_size': 1, 'max_overflow': 0,
            'pool_timeout': 1, 'pool_pre_ping': False, 'connect_args': {
                'connect_timeout': 2, 'application_name': 'cp_ai_registry_' + incarnation,
                'options': '-c statement_timeout=1000 -c lock_timeout=500 -c idle_in_transaction_session_timeout=1000'}})
    db.init_app(app)
    with app.app_context():
        expected = _arguments(db.engine)
    left, right = actual[1].pop('context'), expected[1].pop('context')
    assert type(left) is type(right)
    for kind, format in product((str, int, bool, type(None), datetime), PyFormat):
        assert _dumper_signature(left, kind, format) == _dumper_signature(right, kind, format)
    for oid, format in product((16, 20, 23, 25, 1114, 1184, 2950), Format):
        assert left.get_loader(oid, format) is right.get_loader(oid, format)
    assert actual == expected


@pytest.mark.parametrize('url', [
    'postgresql://user@localhost/test', 'postgresql+psycopg://user@localhost/',
    'postgresql+psycopg://user@localhost:not-a-port/test',
    *['postgresql+psycopg://user@localhost/test?' + key + '=synthetic'
        for key in ('options', 'connect_timeout', 'application_name', 'service', 'client_encoding', 'host', 'port', 'unknown')],
])
def test_sdk_core_retains_full_database_url_policy(url):
    with pytest.raises(ValueError):
        core.ExecutionRegistryStore(url, str(uuid4()))


def test_admission_policy_vectors_keep_denial_monotonicity_and_no_optimistic_stop():
    now = datetime(2026, 1, 2)
    for admission, local in product(('PREPARED', 'ADMITTED', 'DENIED'), ('NOT_STARTED', 'RUNNING', 'UNKNOWN', 'EXIT_CONFIRMED')):
        for stopped, valid, outer, consent in product((False, True), repeat=4):
            row = {'admission_state': admission, 'local_state': local,
                'stop_requested_at': datetime(2026, 1, 1) if stopped else None}
            accepted, changes = policy.admission_transition(row, valid_reservation=valid,
                outer_matches=outer, consented=consent, now=now)
            if admission != 'PREPARED' or local != 'NOT_STARTED':
                assert accepted is False and changes == {}
            elif stopped or not all((valid, outer, consent)):
                assert accepted is False
                assert changes == {'admission_state': 'DENIED', 'stop_requested_at': row['stop_requested_at'] or now}
            else:
                assert accepted is True and changes == {'admission_state': 'ADMITTED', 'local_state': 'RUNNING',
                    'provider_outcome': 'UNKNOWN', 'admitted_at': now}


@pytest.mark.parametrize('admitted,outcome,input_attempted,allowed', [
    (False, 'NOT_DISPATCHED', False, True), (False, 'NOT_DISPATCHED', None, True),
    (True, 'NOT_DISPATCHED', False, True), (True, 'NOT_DISPATCHED', None, False),
    (True, 'NOT_DISPATCHED', True, False), (False, 'SUCCEEDED', True, False),
    (True, 'SUCCEEDED', False, False), (True, 'SUCCEEDED', True, True),
    (True, 'REJECTED', True, True), (False, 'UNKNOWN', False, True),
    (True, 'UNKNOWN', True, True), (True, 'invalid', True, False),
])
def test_exit_policy_preserves_original_disposition_and_input_evidence(admitted, outcome, input_attempted, allowed):
    row = {'admission_state': 'ADMITTED' if admitted else 'PREPARED', 'local_exit_confirmed_at': None}
    now = datetime(2026, 1, 2)
    if allowed:
        assert policy.exit_transition(row, outcome, input_attempted=input_attempted, now=now) == {
            'local_state': 'EXIT_CONFIRMED', 'local_exit_confirmed_at': now, 'provider_outcome': outcome}
    else:
        with pytest.raises(ValueError):
            policy.exit_transition(row, outcome, input_attempted=input_attempted, now=now)


def test_uncertainty_and_terminal_public_status_never_claim_remote_cancellation():
    times = (None, datetime(2026, 1, 1))
    for exited, stopped, outcome in product(times, times, ('NOT_DISPATCHED', 'UNKNOWN', 'SUCCEEDED', 'REJECTED')):
        row = {'admission_state': 'PREPARED' if outcome == 'NOT_DISPATCHED' else 'ADMITTED',
            'local_state': 'EXIT_CONFIRMED' if exited is not None else 'UNKNOWN',
            'provider_outcome': outcome, 'stop_requested_at': stopped,
            'local_exit_confirmed_at': exited, 'executor_claim_hash': 'synthetic-private-hash'}
        assert policy.unknown_transition(row) == ({} if exited is not None else {'local_state': 'UNKNOWN'})
        if exited is not None:
            assert policy.exit_transition(row, 'UNKNOWN', input_attempted=True, now=datetime(2026, 2, 1)) == {}
        assert policy.execution_public_status(row) == {
            'admission_state': row['admission_state'], 'local_state': row['local_state'], 'provider_outcome': outcome,
            'stop_requested': stopped is not None, 'execution_unresolved': exited is None,
            'local_stop_pending': stopped is not None and exited is None,
            'provider_reconciliation_pending': outcome == 'UNKNOWN', 'remote_cancellation_confirmed': False}


def test_prepare_attempt_is_consumed_on_connect_failure_without_retry(monkeypatch):
    attempts, disposed = [], []
    class Engine:
        def begin(self):
            attempts.append(True)
            raise ConnectionError('synthetic connect acknowledgement unavailable')
        def dispose(self):
            disposed.append(True)
    monkeypatch.setattr(core, 'create_engine', lambda *args, **kwargs: Engine())
    incarnation = str(uuid4())
    store = core.ExecutionRegistryStore('postgresql+psycopg://user@localhost/test', incarnation)
    with pytest.raises(ConnectionError):
        store.prepare_execution(1, 1, policy.AI_INSIGHTS_ATTEMPT_PREFIX + 'a' * 64, incarnation)
    with pytest.raises(policy.ExecutionUnavailable):
        store.prepare_execution(1, 1, policy.AI_INSIGHTS_ATTEMPT_PREFIX + 'a' * 64, incarnation)
    with pytest.raises(policy.ExecutionUnavailable):
        store.execution_stop_requested(1, policy.ExecutionClaim(str(uuid4()), 'x' * 43))
    assert attempts == [True] and disposed == [True]


@pytest.mark.parametrize('operation', ['prepare', 'admit', 'poll', 'unknown', 'exit'])
def test_no_command_returns_before_its_commit_acknowledges(monkeypatch, operation):
    class Connection:
        def execute(self, statement, parameters):
            class Result:
                rowcount = 1
                def mappings(self): return self
                def first(self): return {'id': 1, 'is_deleted': False} if 'FROM "user"' in str(statement) else None
            return Result()
    class Engine:
        @contextmanager
        def begin(self):
            yield Connection()
            raise OSError('synthetic commit acknowledgement unavailable')
        def dispose(self): pass
    monkeypatch.setattr(core, 'create_engine', lambda *args, **kwargs: Engine())
    monkeypatch.setattr(core.ExecutionRegistryStore, '_consented', staticmethod(lambda *_args: True))
    monkeypatch.setattr(core.ExecutionRegistryStore, '_require_outer', lambda *_args: None)
    reservation = {'description': policy.AI_INSIGHTS_ATTEMPT_PREFIX + 'a' * 64,
        'status': 'CHARGED', 'refunded_at': None, 'action_type': 'ai_insights_report', 'category': policy.CATEGORY_AI_REASONING}
    monkeypatch.setattr(core.ExecutionRegistryStore, '_reservation', staticmethod(lambda *_args: reservation))
    row = {'id': 'synthetic', 'admission_state': 'ADMITTED', 'local_state': 'RUNNING',
        'provider_outcome': 'UNKNOWN', 'stop_requested_at': datetime(2026, 1, 1), 'local_exit_confirmed_at': None}
    monkeypatch.setattr(core.ExecutionRegistryStore, '_claimed_execution', staticmethod(lambda *_args: dict(row)))
    incarnation = str(uuid4())
    store = core.ExecutionRegistryStore('postgresql+psycopg://user@localhost/test', incarnation)
    claim = policy.ExecutionClaim(str(uuid4()), 'x' * 43)
    with pytest.raises(OSError):
        if operation == 'prepare':
            store.prepare_execution(1, 1, reservation['description'], incarnation)
        elif operation == 'admit':
            store.admit_execution(1, claim)
        elif operation == 'poll':
            store.execution_stop_requested(1, claim)
        elif operation == 'unknown':
            store.record_execution_unknown(1, claim)
        else:
            store.record_observed_local_exit(1, claim, 'UNKNOWN', input_attempted=True)
    assert store._failed and store._closed
