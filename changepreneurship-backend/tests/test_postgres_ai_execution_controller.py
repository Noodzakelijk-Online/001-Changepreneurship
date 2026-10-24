"""Real PG + guarded real SDK, network-disabled fixture; no production route.

Only the trusted SDK test command redirects the fixed official request to
loopback. The registry worker imports/calls the actual production service.
No database method, SDK response object, or exit observation is mocked.
"""
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import os
from pathlib import Path
import socket
import sys
from threading import Event, Thread
from time import monotonic
from uuid import uuid4

from alembic.migration import MigrationContext
from alembic.operations import Operations
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from src.models.ai_execution import AIExecution
from src.models.assessment import User, db
from src.models.credits import CreditLedgerEntry
from src.models.data_consent_log import CATEGORY_AI_PROCESSING, record_consent
from src.services import ai_execution_controller as controller
from src.services import ai_execution_registry_channel as registry_channel
from src.services import ai_execution_service as executions, ai_native_runtime as native, credit_service
from tests.test_postgres_ai_execution_registry import registry  # shared real-PG fixture

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('controller_native_loopback',
    ROOT / 'scripts/diagnostics/probe_ai_native_runtime.py')
LOOPBACK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(LOOPBACK)


def _run(app, monkeypatch, identity, *, mode='success', action=None):
    user_id, _, reservation, attempt = identity
    sdk_processes, registry_processes, channels = [], [], []
    spawn_sdk, spawn_registry = native._spawn_worker, registry_channel._spawn_registry
    channel_type = controller.RegistryChannel

    def capture_sdk():
        process = spawn_sdk()
        sdk_processes.append(process)
        return process

    def capture_registry():
        process = spawn_registry()
        registry_processes.append(process)
        return process

    def capture_channel(*args, **kwargs):
        channel = channel_type(*args, **kwargs)
        channels.append(channel)
        return channel

    monkeypatch.setattr(native, '_spawn_worker', capture_sdk)
    monkeypatch.setattr(registry_channel, '_spawn_registry', capture_registry)
    monkeypatch.setattr(controller, 'RegistryChannel', capture_channel)
    with LOOPBACK.loopback(mode) as (port, started, posts), ThreadPoolExecutor(max_workers=1) as pool:
        monkeypatch.setattr(native, '_worker_command', lambda: [sys.executable,
            '-I', '-B', '-u', str(LOOPBACK.WRAPPER), str(LOOPBACK.WORKER),
            str(os.getpid()), str(port), 'success', 'unused-synthetic-marker'])

        def mutate():
            assert started.wait(8), 'Real SDK POST was not observed'
            assert len(channels) == 1
            with app.app_context():
                return action(channels[0])

        future = pool.submit(mutate) if action is not None else None
        begin = monotonic()
        result = controller.run_registered_groq(app.config['SQLALCHEMY_DATABASE_URI'],
            user_id, reservation, attempt, LOOPBACK.request(), 'synthetic-native-worker-only',
            deadline=begin + 12)
        assert monotonic() - begin < 12.4
        if future is not None:
            future.result(timeout=2)
    assert len(registry_processes) == 1, 'No reconnection/replacement registry is allowed'
    assert result.registry_cleanup_confirmed
    for process in [*sdk_processes, *registry_processes]:
        assert process.poll() is not None
        assert process.stdin.closed and process.stdout.closed
    assert result.native.local_exit_confirmed and result.native.cleanup_confirmed
    assert 'synthetic-private-content' not in repr(result)
    assert 'synthetic-native-worker-only' not in repr(result)
    with app.app_context():
        row = AIExecution.query.filter_by(user_id=user_id).one()
        entry = db.session.get(CreditLedgerEntry, reservation)
        assert entry.status == 'CHARGED' and entry.refunded_at is None
        assert entry.description == attempt
        observed = row.public_status()
    return result, list(posts), observed


def test_postgres_registered_native_success_requires_committed_exit_ack(registry, monkeypatch):
    app, prepare = registry
    identity = prepare(create_execution=False)
    result, posts, status = _run(app, monkeypatch, identity)
    assert posts == ['/openai/v1/chat/completions']
    assert result.registry_confirmed
    assert result.completed_provider_response['input_tokens'] == 2
    assert status['local_state'] == 'EXIT_CONFIRMED'
    assert status['provider_outcome'] == 'SUCCEEDED'
    assert status['remote_cancellation_confirmed'] is False


def test_postgres_registered_revocation_stops_local_sdk_but_retains_uncertainty(registry, monkeypatch):
    app, prepare = registry
    identity = prepare(create_execution=False)

    def revoke(_channel):
        record_consent(identity[0], CATEGORY_AI_PROCESSING, False)
        db.session.commit()

    result, posts, status = _run(app, monkeypatch, identity, mode='stall', action=revoke)
    assert len(posts) == 1 and result.native.input_attempted
    assert result.registry_confirmed and result.completed_provider_response is None
    assert status['local_state'] == 'EXIT_CONFIRMED'
    assert status['stop_requested'] and not status['local_stop_pending']
    assert status['provider_reconciliation_pending']
    with app.app_context():
        assert credit_service.refund(identity[2], identity[0]) is False
        assert executions.unresolved_execution_query(identity[0]).count() == 1
        assert db.session.get(User, identity[0]).password_hash != 'DELETED'


def test_postgres_registry_backend_disconnect_cannot_fabricate_exit_ack(registry, monkeypatch):
    app, prepare = registry
    identity = prepare(create_execution=False)

    def disconnect(channel):
        rows = db.session.execute(text('SELECT pid,backend_start FROM pg_stat_activity '
            'WHERE datname=current_database() AND usename=current_user '
            'AND application_name=:name AND pid<>pg_backend_pid()'),
            {'name': 'cp_ai_registry_' + channel.incarnation}).all()
        assert len(rows) == 1
        pid, birth = rows[0]
        assert db.session.execute(text('SELECT pg_terminate_backend(pid) FROM pg_stat_activity '
            'WHERE pid=:pid AND backend_start=:birth AND application_name=:name'),
            {'pid': pid, 'birth': birth, 'name': 'cp_ai_registry_' + channel.incarnation}).scalar_one()
        db.session.commit()

    result, posts, status = _run(app, monkeypatch, identity, mode='stall', action=disconnect)
    assert len(posts) == 1 and result.native.provider_outcome == 'UNKNOWN'
    assert result.native.reason == 'STATE_UNAVAILABLE'
    assert not result.registry_confirmed and result.completed_provider_response is None
    assert status['local_state'] == 'RUNNING'  # exit observed locally, ACK lost
    assert status['execution_unresolved'] and status['provider_reconciliation_pending']


def test_postgres_admission_permission_does_not_claim_input_was_sent(registry, monkeypatch):
    app, prepare = registry
    identity = prepare(create_execution=False)
    admit = registry_channel.RegistryChannel.admit

    def revoke_after_admission(channel, deadline):
        assert admit(channel, deadline) is True
        with app.app_context():
            record_consent(identity[0], CATEGORY_AI_PROCESSING, False)
            db.session.commit()
        return True

    monkeypatch.setattr(registry_channel.RegistryChannel, 'admit', revoke_after_admission)
    result, posts, status = _run(app, monkeypatch, identity)
    assert posts == [] and not result.native.input_attempted
    assert result.native.provider_outcome == 'NOT_DISPATCHED'
    assert result.registry_confirmed
    assert status['admission_state'] == 'ADMITTED'  # historical permission, not input evidence
    assert status['local_state'] == 'EXIT_CONFIRMED'
    assert status['provider_outcome'] == 'NOT_DISPATCHED'


def test_postgres_operator_stop_after_sdk_post_is_not_no_dispatch(registry, monkeypatch):
    app, prepare = registry
    identity = prepare(create_execution=False)
    result, posts, status = _run(app, monkeypatch, identity, mode='stall',
        action=lambda _channel: monkeypatch.setenv('OPERATOR_SAFETY_STOP', 'ai_provider'))
    assert len(posts) == 1 and result.native.input_attempted
    assert result.native.reason == 'STOP_REQUESTED'
    assert result.registry_confirmed and status['provider_outcome'] == 'UNKNOWN'
    assert status['local_state'] == 'EXIT_CONFIRMED'


def test_postgres_registered_invalid_input_retains_prepared_fence(registry):
    app, prepare = registry
    user_id, _, reservation, attempt = prepare(create_execution=False)
    with pytest.raises(controller.AIExecutionUncertain) as failure:
        controller.run_registered_groq(app.config['SQLALCHEMY_DATABASE_URI'], user_id,
            reservation, attempt, {'url': 'https://not-allowed.invalid'},
            'synthetic-native-worker-only', deadline=monotonic() + 10)
    assert 'synthetic-native-worker-only' not in str(failure.value)
    with app.app_context():
        row = AIExecution.query.filter_by(user_id=user_id).one()
        assert row.admission_state == 'PREPARED' and row.local_state == 'NOT_STARTED'
        assert row.local_exit_confirmed_at is None
        assert db.session.get(CreditLedgerEntry, reservation).status == 'CHARGED'
        assert credit_service.refund(reservation, user_id) is False


def test_registry_connection_handshake_stall_fails_closed_within_budget(registry, monkeypatch):
    # Real accepted TCP connection, but no PostgreSQL handshake reply. This
    # proves the client wait was entered, not merely an unreachable port. The
    # server/client timeouts and owned-process tail are defense in depth; this
    # is not proof of a specific DNS/socket syscall's interruption mechanism.
    app, prepare = registry
    user_id, _, reservation, attempt = prepare(create_execution=False)
    accepted, stop, processes = Event(), Event(), []
    spawn = registry_channel._spawn_registry

    def capture():
        process = spawn()
        processes.append(process)
        return process

    monkeypatch.setattr(registry_channel, '_spawn_registry', capture)
    with socket.socket() as server:
        server.bind(('127.0.0.1', 0))
        server.listen(1)
        server.settimeout(5)

        def blackhole():
            connection, _ = server.accept()
            with connection:
                connection.settimeout(2)
                assert connection.recv(16), 'PostgreSQL handshake not entered'
                accepted.set()
                stop.wait(5)

        thread = Thread(target=blackhole)
        thread.start()
        begin = monotonic()
        try:
            with pytest.raises(registry_channel.RegistryUnavailable):
                registry_channel.RegistryChannel(
                    f'postgresql+psycopg://deadline_ci@127.0.0.1:{server.getsockname()[1]}/cp_deadline_ci',
                    user_id, reservation, attempt, deadline=begin + 5)
            assert accepted.is_set()
            assert monotonic() - begin < 5.4
            assert len(processes) == 1 and processes[0].poll() is not None
            assert processes[0].stdin.closed and processes[0].stdout.closed
        finally:
            stop.set()
            thread.join(5)
            assert not thread.is_alive()
    with app.app_context():
        assert AIExecution.query.filter_by(user_id=user_id).count() == 0
        assert db.session.get(CreditLedgerEntry, reservation).status == 'CHARGED'


def test_postgres_input_evidence_hook_rejects_inferred_no_dispatch(registry):
    app, prepare = registry
    user_id, claim, _, _ = prepare()
    with app.app_context():
        assert executions.admit_execution(user_id, claim)
        with pytest.raises(ValueError, match='admission'):
            executions.record_observed_local_exit(user_id, claim, 'NOT_DISPATCHED')
        with pytest.raises(ValueError, match='input evidence'):
            executions.record_observed_local_exit(user_id, claim, 'NOT_DISPATCHED', input_attempted=True)
        status = executions.record_observed_local_exit(user_id, claim, 'NOT_DISPATCHED', input_attempted=False)
        assert status['local_state'] == 'EXIT_CONFIRMED'


def test_postgres_preinput_uncertainty_ack_is_distinct_from_provider_evidence(registry, monkeypatch):
    app, prepare = registry
    user_id, _, reservation, attempt = prepare(create_execution=False)

    def uncertain_spawn():
        # Controlled Popen failure with no returned OS handle, not an actual
        # successful launch whose exit could be established by this test.
        raise OSError('Controlled ambiguous launch failure')

    monkeypatch.setattr(native, '_spawn_worker', uncertain_spawn)
    result = controller.run_registered_groq(app.config['SQLALCHEMY_DATABASE_URI'],
        user_id, reservation, attempt, LOOPBACK.request(), 'synthetic-native-worker-only',
        deadline=monotonic() + 10)
    assert result.registry_confirmed and result.registry_cleanup_confirmed
    assert result.native.provider_outcome == 'UNKNOWN'
    assert not result.native.local_exit_confirmed and not result.native.cleanup_confirmed
    assert result.completed_provider_response is None
    assert result.durable_status['local_state'] == 'UNKNOWN'
    assert result.durable_status['provider_outcome'] == 'NOT_DISPATCHED'
    with app.app_context():
        assert credit_service.refund(reservation, user_id) is False


@pytest.mark.parametrize('thread_name', ['cp-registry-watchdog', 'cp-registry-reader', 'cp-registry-writer'])
def test_registry_thread_start_failure_does_not_abort_process_cleanup(registry, monkeypatch, thread_name):
    app, prepare = registry
    user_id, _, reservation, attempt = prepare(create_execution=False)
    processes = []
    spawn, start = registry_channel._spawn_registry, Thread.start

    def capture():
        process = spawn()
        processes.append(process)
        return process

    def refuse(thread):
        if thread.name == thread_name:
            raise RuntimeError('Controlled thread resource exhaustion')
        return start(thread)

    monkeypatch.setattr(registry_channel, '_spawn_registry', capture)
    monkeypatch.setattr(Thread, 'start', refuse)
    with pytest.raises(registry_channel.RegistryUnavailable):
        registry_channel.RegistryChannel(app.config['SQLALCHEMY_DATABASE_URI'],
            user_id, reservation, attempt, deadline=monotonic() + 4)
    assert len(processes) == 1 and processes[0].poll() is not None
    assert processes[0].stdin.closed and processes[0].stdout.closed


def test_postgres_input_disposition_migration_preserves_evidence(registry):
    app, _ = registry
    revisions = []
    for name in ('20261023_01_ai_execution_registry.py', '20261023_02_ai_input_disposition.py'):
        spec = importlib.util.spec_from_file_location(name[:-3],
            Path(__file__).resolve().parents[1] / 'migrations/versions' / name)
        revision = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(revision)
        revisions.append(revision)
    with app.app_context(), db.engine.connect() as connection:
        transaction = connection.begin()
        try:
            schema = 'input_disposition_' + uuid4().hex
            connection.execute(text('CREATE SCHEMA ' + schema))
            connection.execute(text('SET LOCAL search_path TO ' + schema))
            connection.execute(text('CREATE TABLE "user" (id INTEGER PRIMARY KEY)'))
            connection.execute(text('CREATE TABLE credit_ledger_entry (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES "user"(id), status VARCHAR(20), description VARCHAR(255))'))
            with Operations.context(MigrationContext.configure(connection)):
                revisions[0].upgrade()
                revisions[1].upgrade()
                connection.execute(text('INSERT INTO "user" VALUES (1)'))
                connection.execute(text("INSERT INTO credit_ledger_entry VALUES (1,1,'CHARGED','synthetic')"))
                connection.execute(text('''INSERT INTO ai_execution
                    (id,user_id,reservation_id,request_fingerprint,executor_incarnation,executor_claim_hash,
                     admission_state,admitted_at,local_state,provider_outcome,created_at)
                    VALUES (:id,1,1,:fingerprint,:incarnation,:claim,'ADMITTED',CURRENT_TIMESTAMP,
                            'RUNNING','UNKNOWN',CURRENT_TIMESTAMP)'''),
                    {'id': str(uuid4()), 'fingerprint': 'a' * 64, 'incarnation': str(uuid4()), 'claim': 'b' * 64})
                with connection.begin_nested() as savepoint:
                    with pytest.raises(IntegrityError) as error:
                        connection.execute(text("UPDATE ai_execution SET provider_outcome='NOT_DISPATCHED'"))
                    assert error.value.orig.diag.constraint_name == 'ck_ai_execution_dispatch_outcome'
                    savepoint.rollback()
                connection.execute(text("UPDATE ai_execution SET local_state='EXIT_CONFIRMED', "
                    "local_exit_confirmed_at=CURRENT_TIMESTAMP,provider_outcome='NOT_DISPATCHED'"))
                with pytest.raises(RuntimeError, match='misrepresent'):
                    revisions[1].downgrade()
                assert connection.execute(text('SELECT provider_outcome FROM ai_execution')).scalar_one() == 'NOT_DISPATCHED'
                connection.execute(text("UPDATE ai_execution SET provider_outcome='UNKNOWN'"))
                revisions[1].downgrade()
                revisions[1].upgrade()
        finally:
            transaction.rollback()
