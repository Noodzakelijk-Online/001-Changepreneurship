"""Actual owned HTTP denial/preflight dispatch and SQL/Redis stall containment.

No public interception, native-provider dispatch or successful report proof.
"""
import base64
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import socket
from threading import Event, Thread
from time import monotonic, sleep

import pytest
from flask import Flask
from sqlalchemy import text

from src.models.assessment import db
from src.models.data_consent_log import CATEGORY_AI_PROCESSING, record_consent
from src.services import insights_http_runtime as runtime
from tests.test_postgres_ai_execution_registry import registry
from tests.test_postgres_insights_http_runtime import (
    _assert_no_billing, _configuration, _identity, redis_server,
)


def _runner(registry, url):
    return runtime.InsightsHTTPRunner(_configuration(registry, url), startup_deadline=monotonic() + 10)


def _request(runner, headers, *, method='POST', seconds=3):
    return runner.request(method=method, headers=headers, body=b'{}', peer='192.0.2.9',
        deadline=monotonic() + seconds)


@pytest.mark.parametrize('mode,code', [('missing', 401), ('cookie-missing-origin', 403),
    ('empty-bearer-cookie', 403), ('revoked-bearer', 403), ('revoked-cookie', 403), ('preflight', 200)])
def test_owned_http_runs_actual_policy_limiter_and_route_once(registry, redis_server, mode, code):
    _, redis, url = redis_server
    owner, tokens = _identity(registry)
    headers = []
    if 'cookie' in mode:
        headers.append(['Cookie', 'session_token=' + tokens[0]])
    if mode == 'empty-bearer-cookie':
        headers.append(['Authorization', 'Bearer '])
    elif mode == 'revoked-bearer':
        headers.append(['Authorization', 'Bearer ' + tokens[0]])
    if mode in ('revoked-cookie', 'preflight'):
        headers.append(['Origin', 'https://app.example.test'])
    if mode == 'preflight':
        headers.append(['Access-Control-Request-Method', 'POST'])
    runner = _runner(registry, url)
    try:
        result = _request(runner, headers, method='OPTIONS' if mode == 'preflight' else 'POST')
        assert result.status == 'response' and result.value['status_code'] == code
        assert result.input_attempted and result.local_exit_confirmed and result.cleanup_confirmed
        payload = base64.b64decode(result.value['body'])
        if mode.startswith('revoked'):
            assert json.loads(payload)['error_code'] == 'AI_PROCESSING_CONSENT_REQUIRED'
            quota = [key for key in redis.scan_iter() if f'user:{owner}' in key]
            assert len(quota) == 1 and redis.get(quota[0]) == '1'
        else:
            assert redis.dbsize() == 0
        assert runner._process.poll() == 0
        assert runner._process.stdin.closed and runner._process.stdout.closed
        with pytest.raises(TypeError):
            bool(result)
    finally:
        runner.close(deadline=monotonic() + 1)
    _assert_no_billing(registry, owner)


def test_owned_http_authentication_and_limiter_sql_wait_are_inside_owner_budget(registry, redis_server, record_property):
    _, _, url = redis_server
    owner, tokens = _identity(registry)
    runner = _runner(registry, url)
    app, _ = registry
    connection = transaction = None
    try:
        with app.app_context():
            connection = db.engine.connect()
            transaction = connection.begin()
            connection.execute(text('LOCK TABLE user_session IN ACCESS EXCLUSIVE MODE'))
            locker = connection.execute(text('SELECT pg_backend_pid()')).scalar_one()
            started = monotonic()
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(_request, runner, [['Authorization', 'Bearer ' + tokens[0]]], seconds=2)
                blocked = False
                try:
                    while monotonic() < started + 1:
                        # pg_stat_activity caches current-query information
                        # for the observing transaction. Refresh only that
                        # snapshot, never the separate table-lock transaction.
                        db.session.execute(text('SELECT pg_stat_clear_snapshot()'))
                        blocked = bool(db.session.execute(text('SELECT pid FROM pg_stat_activity '
                            'WHERE :locker = ANY(pg_blocking_pids(pid))'), {'locker': locker}).first())
                        if blocked:
                            break
                        sleep(0.02)
                    assert blocked, 'Real limiter/session SQL boundary was not observed'
                    result = future.result(timeout=2.5)
                    assert result.status == 'unconfirmed' and result.value is None
                    assert result.local_exit_confirmed and result.cleanup_confirmed
                    assert monotonic() < started + 2.5
                    record_property('owned_http_execution_seconds', round(monotonic() - started, 6))
                finally:
                    transaction.rollback()
                    transaction = None
                    connection.close()
                    connection = None
            db.session.rollback()
    finally:
        if transaction is not None:
            transaction.rollback()
        if connection is not None:
            connection.close()
        runner.close(deadline=monotonic() + 1)
    _assert_no_billing(registry, owner)


@pytest.mark.parametrize('mode', ['redis-reply-stall', 'teardown-stall'])
def test_owned_http_wire_and_post_acceptance_cleanup_stalls_discard_response(
        registry, redis_server, monkeypatch, record_property, mode):
    _, _, redis_url = redis_server
    owner, tokens = _identity(registry)
    server = socket.socket()
    server.bind(('127.0.0.1', 0))
    server.listen(2)
    server.settimeout(5)
    reached, release = Event(), Event()
    connections = []

    def observe():
        try:
            connection, _ = server.accept()
            connections.append(connection)
            connection.settimeout(5)
            if connection.recv(1024):
                reached.set()
            release.wait(5)
        except OSError:
            pass

    port = server.getsockname()[1]
    if mode == 'teardown-stall':
        command = runtime._worker_command()
        wrapper = Path(__file__).with_name('fixtures') / 'insights_owned_http_fault_worker.py'
        monkeypatch.setattr(runtime, '_worker_command',
            lambda: command[:4] + [str(wrapper), command[4], command[5], str(port)])
    else:
        redis_url = f'redis://127.0.0.1:{port}/0'
    runner, observer = None, Thread(target=observe)
    try:
        runner = _runner(registry, redis_url)
        observer.start()
        started = monotonic()
        result = _request(runner, [['Authorization', 'Bearer ' + tokens[0]]], seconds=2)
        assert reached.is_set(), 'Actual HTTP wire/teardown boundary was not observed'
        assert result.status == 'unconfirmed' and result.value is None
        assert result.local_exit_confirmed and result.cleanup_confirmed
        assert runner._process.poll() is not None
        assert monotonic() < started + 2.5
        record_property('owned_http_execution_seconds', round(monotonic() - started, 6))
    finally:
        release.set()
        server.close()
        if runner is not None:
            runner.close(deadline=monotonic() + 1)
        if observer.ident is not None:
            observer.join(6)
        for connection in connections:
            connection.close()
        assert not observer.is_alive()
    _assert_no_billing(registry, owner)


def test_owned_http_admission_never_cold_spawns_or_reuses_a_process(registry, redis_server, monkeypatch):
    _, _, url = redis_server
    runner = _runner(registry, url)
    monkeypatch.setattr(runtime, '_spawn_worker', lambda: pytest.fail('HTTP admission must not spawn'))
    try:
        first = _request(runner, [])
        assert first.status == 'response' and first.value['status_code'] == 401
        second = _request(runner, [])
        assert second.status == 'unconfirmed' and second.input_attempted is False and second.value is None
    finally:
        runner.close(deadline=monotonic() + 1)


@pytest.mark.parametrize('approved,refresh', [(False, False), (True, False), (True, True)])
def test_unintegrated_owned_http_cannot_prepare_bill_or_dispatch_even_with_consent(
        registry, redis_server, monkeypatch, approved, refresh):
    _, _, url = redis_server
    owner, tokens = _identity(registry)
    app, _ = registry
    with app.app_context():
        record_consent(owner, CATEGORY_AI_PROCESSING, True)
        db.session.commit()
    config = _configuration(registry, url)
    # Use the actual signature implementation with the worker's exact secret.
    # This is a signed synthetic payload, not preview/approval acceptance proof.
    signing = Flask('owned-http-synthetic-approval')
    signing.secret_key = config['secret_key']
    from src.routes.ai_routes import _insights_approval_serializer
    with signing.app_context():
        approval_token = _insights_approval_serializer().dumps({
            'version': 1, 'user_id': owner, 'refresh': refresh,
            'attempt_key': 'synthetic-internal-pending-approval'})
    command = runtime._worker_command()
    wrapper = Path(__file__).with_name('fixtures') / 'insights_owned_http_fault_worker.py'
    monkeypatch.setattr(runtime, '_worker_command',
        lambda: command[:4] + [str(wrapper), command[4], command[5], '0', 'deny-side-effects'])
    runner = runtime.InsightsHTTPRunner(config, startup_deadline=monotonic() + 10)
    try:
        result = runner.request(method='POST', headers=[['Authorization', 'Bearer ' + tokens[0]],
                ['Content-Type', 'application/json']],
            body=json.dumps({'approved': approved, 'refresh': refresh,
                'approval_token': approval_token}).encode(), peer='192.0.2.10', deadline=monotonic() + 3)
        assert result.status == 'response' and result.value['status_code'] == 503
        payload = json.loads(base64.b64decode(result.value['body']))
        assert payload['error_code'] == 'AI_EXECUTION_CONTROL_UNAVAILABLE'
        assert payload['credits_charged'] is False and payload['retryable'] is False
        assert runner._process.poll() == 0
        assert result.local_exit_confirmed and result.cleanup_confirmed
    finally:
        runner.close(deadline=monotonic() + 1)
    _assert_no_billing(registry, owner)
