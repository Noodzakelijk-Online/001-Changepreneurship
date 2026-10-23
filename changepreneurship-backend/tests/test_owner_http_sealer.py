"""Core sealer configuration/policy; native and PostgreSQL proof is separate."""
from contextlib import contextmanager
from datetime import datetime

import pytest
from sqlalchemy import event
from psycopg.adapt import PyFormat
from psycopg.pq import Format
from psycopg import ProgrammingError

from src.models.assessment import db, _USER_ERASURE_ADVISORY_LOCK_NAMESPACE
from src.services import owner_http_registry_worker as worker
from src.services import owner_http_sealer as sealer
from src.services.owner_http_operation_identity import new_operation_authority, OuterOperationUnavailable
from src.services.owner_http_operation_policy import (
    USER_ERASURE_ADVISORY_LOCK_NAMESPACE, outer_public_status, parent_final_transition,
)


class ConnectObserved(BaseException):
    pass


def _arguments(engine):
    observed = []
    def capture(_dialect, _record, args, kwargs):
        observed.append((list(args), dict(kwargs)))
        raise ConnectObserved
    event.listen(engine, 'do_connect', capture)
    try:
        with pytest.raises(ConnectObserved):
            engine.connect()
    finally:
        event.remove(engine, 'do_connect', capture)
        engine.dispose()
    assert len(observed) == 1
    return observed[0]


def _dumper_signature(context, kind, format):
    try:
        return ('dumper', context.get_dumper(kind, format))
    except ProgrammingError as error:
        # Unsupported combinations (e.g. NoneType/%b) must agree too; never
        # turn an adapter missing on only one engine into a passing comparison.
        return ('unsupported', type(error), str(error))


@pytest.mark.parametrize('url', [
    'postgresql+psycopg://synthetic:synthetic@127.0.0.1/test',
    'postgresql+psycopg://u%40%3A%2F%25%2B:p%20%2B%40%3A%2F%25@localhost:55432/db%2Fname',
    'postgresql+psycopg://u%C3%A9:p%C3%A9@[::1]:55432/db%C3%A9',
    'postgresql+psycopg:///test',
    'postgresql+psycopg://:@localhost/test',
    'postgresql+psycopg://user@/test?hostaddr=127.0.0.1',
    'postgresql+psycopg://user@localhost/test?sslmode=verify-full&sslrootcert=%2Ftmp%2Fca%20file.pem',
    'postgresql+psycopg://user@localhost/test?sslcert=%2Ftmp%2Fclient.pem&sslkey=%2Ftmp%2Fkey.pem&channel_binding=require',
    'postgresql+psycopg://user@localhost/test?sslmode=&sslrootcert=',
    'postgresql+psycopg://user@localhost/test?sslmode=require&sslmode=verify-full',
])
def test_core_sealer_keeps_exact_existing_engine_connect_arguments(url):
    authority = new_operation_authority()
    store = sealer.ParentSealer(url, authority)
    try:
        actual = _arguments(store._engine)
    finally:
        store.close()
    app = worker._create_app(url, authority.binding.supervisor_incarnation)
    with app.app_context():
        expected = _arguments(db.engine)
    actual_context, expected_context = actual[1].pop('context'), expected[1].pop('context')
    assert type(actual_context) is type(expected_context)
    # Each engine owns a distinct adaptation context. Compare the adapters
    # used by this fixed scalar operation, not identity of two context objects.
    for kind in (str, int, bool, type(None), datetime):
        for format in (PyFormat.AUTO, PyFormat.TEXT, PyFormat.BINARY):
            assert _dumper_signature(actual_context, kind, format) == _dumper_signature(expected_context, kind, format)
    for oid in (16, 20, 21, 23, 25, 1043, 1114, 1184, 2950):
        for format in (Format.TEXT, Format.BINARY):
            assert actual_context.get_loader(oid, format) is expected_context.get_loader(oid, format)
    assert actual == expected
    args, keywords = actual
    assert keywords['connect_timeout'] == 2
    assert keywords['application_name'] == 'outer-registry-' + authority.binding.supervisor_incarnation
    assert keywords['options'] == '-c statement_timeout=1000 -c lock_timeout=500 -c idle_in_transaction_session_timeout=1000'


@pytest.mark.parametrize('url', [
    'postgresql://user@localhost/test', 'postgresql+psycopg://user@localhost/',
    'postgresql+psycopg://user@localhost:not-a-port/test',
    *['postgresql+psycopg://user@localhost/test?' + key + '=synthetic'
        for key in ('options', 'connect_timeout', 'application_name', 'service',
            'client_encoding', 'host', 'port', 'unknown')],
])
def test_core_sealer_retains_full_url_policy_before_warmup(url):
    with pytest.raises(ValueError):
        sealer.ParentSealer(url, new_operation_authority())


def test_core_sealer_consumes_attempt_even_when_connect_or_commit_is_unknown(monkeypatch):
    attempts, disposed = [], []
    class Engine:
        def begin(self):
            attempts.append(True)
            raise ConnectionError('synthetic connect acknowledgement unavailable')
        def dispose(self):
            disposed.append(True)
    monkeypatch.setattr(sealer, 'create_engine', lambda *args, **kwargs: Engine())
    store = sealer.ParentSealer('postgresql+psycopg://user@localhost/test', new_operation_authority())
    with pytest.raises(ConnectionError):
        store.seal(observed_exit=True)
    with pytest.raises(OuterOperationUnavailable):
        store.seal(observed_exit=True)
    store.close()
    assert attempts == [True] and disposed == [True]


def test_core_sealer_never_returns_status_before_commit_ack(monkeypatch):
    row = {'id': 'synthetic', 'local_state': 'RUNNING', 'stop_requested_at': None, 'exit_confirmed_at': None}
    class Connection:
        def execute(self, *args, **kwargs):
            return type('Updated', (), {'rowcount': 1})()
    class Engine:
        @contextmanager
        def begin(self):
            yield Connection()
            raise ConnectionError('synthetic commit acknowledgement unavailable')
        def dispose(self):
            pass
    monkeypatch.setattr(sealer, 'create_engine', lambda *args, **kwargs: Engine())
    monkeypatch.setattr(sealer, '_locked_parent', lambda *args: row)
    store = sealer.ParentSealer('postgresql+psycopg://user@localhost/test', new_operation_authority())
    with pytest.raises(ConnectionError):
        store.seal(observed_exit=True)
    with pytest.raises(OuterOperationUnavailable):
        store.seal(observed_exit=False)


@pytest.mark.parametrize('state,exited', [('PREPARED', None), ('RUNNING', None),
    ('UNKNOWN', None), ('EXIT_CONFIRMED', datetime(2026, 1, 1))])
@pytest.mark.parametrize('observed_exit', [False, True])
@pytest.mark.parametrize('stopped', [None, datetime(2026, 1, 1)])
def test_shared_final_policy_is_monotone_and_preserves_status_contract(state, exited, observed_exit, stopped):
    now = datetime(2026, 1, 2)
    next_state, timestamp = parent_final_transition({'local_state': state, 'exit_confirmed_at': exited},
        observed_exit=observed_exit, now=now)
    assert next_state == (state if exited is not None else 'EXIT_CONFIRMED' if observed_exit else 'UNKNOWN')
    assert timestamp == (exited if exited is not None else now if observed_exit else None)
    assert outer_public_status(next_state, stopped, timestamp) == {
        'local_state': next_state, 'stop_requested': stopped is not None,
        'execution_unresolved': timestamp is None,
        'local_stop_pending': stopped is not None and timestamp is None,
        'remote_cancellation_confirmed': False}
    assert USER_ERASURE_ADVISORY_LOCK_NAMESPACE == _USER_ERASURE_ADVISORY_LOCK_NAMESPACE == 0x43485052
