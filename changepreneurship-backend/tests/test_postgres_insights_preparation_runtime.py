"""Actual PG/auth preparation in a prewarmed owned process, not HTTP activation."""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
import importlib.util
import json
import os
from pathlib import Path
import socket
from threading import Event, Thread
from time import monotonic, sleep
from uuid import uuid4

import pytest
from flask import Flask
from sqlalchemy import text

from src.models.assessment import UserSession, db
from src.models.ai_execution import AIExecution
from src.models.credits import CreditLedgerEntry
from src.models.data_consent_log import CATEGORY_AI_PROCESSING, record_consent
from src.utils.auth import verify_session_token
from tests.test_postgres_ai_execution_registry import registry
from tests.test_postgres_ai_boundaries import _seed_user


def _identity(registry):
    app, _ = registry
    owner = _seed_user(app, [])
    token = 'synthetic-preparation-' + uuid4().hex
    with app.app_context():
        db.session.add(UserSession(user_id=owner, session_token=token,
            expires_at=datetime.now(UTC).replace(tzinfo=None) + timedelta(hours=1), is_active=True))
        db.session.commit()
    return app, owner, token


def _configuration(app):
    with app.app_context():
        return {'database_url': db.engine.url.render_as_string(hide_password=False),
            'redis_url': '', 'secret_key': app.secret_key, 'provider': 'groq',
            'model': 'synthetic-preparation', 'api_key': 'synthetic-unused-preparation-key',
            'input_rate': '1', 'output_rate': '1', 'operator_stop': ''}


def _runner(app, configuration=None):
    if importlib.util.find_spec('src.services.insights_preparation_runtime') is None:
        return None  # RED exercises the actual existing blocking auth path.
    from src.services.insights_preparation_runtime import InsightsPreparationRunner
    # Startup/prewarm explicitly precedes request admission and its budget.
    return InsightsPreparationRunner(configuration or _configuration(app), startup_deadline=monotonic() + 10)


def test_actual_auth_lock_wait_cannot_outlive_preparation_execution_budget(registry, record_property):
    app, _, token = _identity(registry)
    runner = _runner(app)
    with app.app_context():
        connection = db.engine.connect()
        transaction = connection.begin()
        connection.execute(text('LOCK TABLE user_session IN ACCESS EXCLUSIVE MODE'))
        locker = connection.execute(text('SELECT pg_backend_pid()')).scalar_one()
        deadline = monotonic() + 2
        started = monotonic()

        def run():
            if runner is not None:
                return runner.prepare(token, deadline=deadline)
            with app.test_request_context(headers={'Authorization': 'Bearer ' + token}):
                return verify_session_token()

        with ThreadPoolExecutor(max_workers=1) as pool:
            worker = pool.submit(run)
            blocked = False
            try:
                while monotonic() < deadline - 0.6:
                    with app.app_context():
                        blocked = bool(db.session.execute(text('SELECT pid FROM pg_stat_activity '
                            'WHERE :locker = ANY(pg_blocking_pids(pid))'), {'locker': locker}).first())
                    if blocked:
                        break
                    sleep(0.02)
                assert blocked, 'The actual PostgreSQL auth-table wait was not observed'
                # Original auth is not released until after the bounded verdict.
                while monotonic() < deadline + 0.5 and not worker.done():
                    sleep(0.02)
                completed_in_budget = worker.done()
            finally:
                transaction.rollback()
                connection.close()
            outcome = worker.result(timeout=20)
        assert completed_in_budget, 'Actual authentication outlived the fixed two-second request execution budget'
        record_property('request_execution_seconds', round(monotonic() - started, 6))
        assert outcome.status == 'unconfirmed'
        assert outcome.local_exit_confirmed is True and outcome.cleanup_confirmed is True
        assert runner._process.poll() is not None
        assert runner._process.stdin.closed and runner._process.stdout.closed


@pytest.mark.parametrize('identity', ['valid', 'missing', 'expired', 'revoked'])
def test_owned_preparation_uses_actual_auth_consent_context_and_quote_without_billing(registry, identity):
    app, owner, token = _identity(registry)
    with app.app_context():
        if identity == 'expired':
            UserSession.query.filter_by(session_token=token).one().expires_at = datetime(2020, 1, 1)
            db.session.commit()
        elif identity == 'revoked':
            record_consent(owner, CATEGORY_AI_PROCESSING, False)
            db.session.commit()
    runner = _runner(app)
    result = runner.prepare('' if identity == 'missing' else token, deadline=monotonic() + 4)
    assert result.local_exit_confirmed and result.cleanup_confirmed
    assert result.status == ('prepared' if identity == 'valid' else 'denied')
    if identity == 'valid':
        assert result.value['owner_id'] == owner
        assert result.value['assessment'] == {'phases': [], 'responses': {}}
        assert result.value['prompt']['context'] is not None
        assert result.value['usage_quote']['input_tokens'] > 0
        assert result.value['cache_available'] is False
        assert token not in json.dumps(result.value)
        for secret in (_configuration(app)['database_url'], _configuration(app)['api_key']):
            assert secret not in repr(result) and secret not in json.dumps(result.value)
    else:
        assert result.value == {'status_code': 403 if identity == 'revoked' else 401}
    with pytest.raises(TypeError):
        Flask('preparation-private-json').json.dumps(result)
    with pytest.raises(TypeError):
        bool(result)
    with pytest.raises(AttributeError):
        result.status = 'prepared'
    with app.app_context():
        assert CreditLedgerEntry.query.filter_by(user_id=owner).count() == 0
        assert AIExecution.query.filter_by(user_id=owner).count() == 0


@pytest.mark.parametrize('mode', ['dns-stall', 'connect-stall', 'redis-reply-stall', 'connect-stall-delayed-warmup'])
def test_owned_preparation_stalls_cannot_trap_supervisor(registry, monkeypatch, record_property, mode):
    from src.services import insights_preparation_runtime as runtime
    app, _, token = _identity(registry)
    configuration = _configuration(app)
    server = socket.socket()
    server.bind(('127.0.0.1', 0))
    server.listen(2)
    server.settimeout(5)
    reached, release = Event(), Event()
    port = server.getsockname()[1]
    connections = []

    def receive():
        try:
            connection, _ = server.accept()
            connections.append(connection)
            connection.settimeout(5)
            if connection.recv(1024):
                reached.set()
            if mode == 'redis-reply-stall':
                release.wait(5)
            connection.close()
        except OSError:
            pass

    observer = Thread(target=receive)
    if mode != 'redis-reply-stall':
        actual = runtime._worker_command()
        wrapper = Path(__file__).with_name('fixtures') / 'insights_preparation_fault_worker.py'
        injected_mode = 'connect-stall' if mode == 'connect-stall-delayed-warmup' else mode
        monkeypatch.setattr(runtime, '_worker_command', lambda: actual[:4] + [str(wrapper), actual[4], actual[5], injected_mode, str(port)])
        if mode == 'dns-stall':
            configuration['redis_url'] = 'redis://synthetic-stalled.invalid:6379/0'
    else:
        configuration['redis_url'] = f'redis://127.0.0.1:{port}/0'
    runner = None
    try:
        warm_started = monotonic()
        if mode == 'connect-stall-delayed-warmup':
            # Deliberately exceed ONLY the observer's pre-admission accept
            # window. The actual operation budget must remain two seconds.
            sleep(5.25)
        runner = _runner(app, configuration)
        record_property('prewarm_seconds', round(monotonic() - warm_started, 6))
        # Accept observation belongs to the admitted operation. Starting its
        # five-second wait before prewarm can expire the observer before any
        # request input is authorized, especially under constrained scheduling.
        observer.start()
        started = monotonic()
        result = runner.prepare(token, deadline=started + 2)
        assert reached.is_set(), 'The actual injected/wire boundary was not reached'
        assert result.status == 'unconfirmed' and result.value is None
        assert result.local_exit_confirmed and result.cleanup_confirmed
        assert monotonic() < started + 2.5
        record_property('request_execution_seconds', round(monotonic() - started, 6))
        assert runner._process.poll() is not None
    finally:
        release.set()
        server.close()
        if runner is not None and not runner._closed:
            runner.close(deadline=monotonic() + 1)
        if observer.ident is not None:
            observer.join(6)
        for connection in connections:
            connection.close()
        assert not observer.is_alive()


def test_prepare_never_cold_spawns_and_never_reuses_an_admitted_worker(registry, monkeypatch):
    from src.services import insights_preparation_runtime as runtime
    app, _, _ = _identity(registry)
    runner = _runner(app)
    monkeypatch.setattr(runtime, '_spawn_worker', lambda: pytest.fail('prepare must never spawn'))
    first = runner.prepare('', deadline=monotonic() + 2)
    assert first.status == 'denied'
    second = runner.prepare('', deadline=monotonic() + 2)
    assert second.status == 'unconfirmed' and second.input_attempted is False
    assert second.value is None
