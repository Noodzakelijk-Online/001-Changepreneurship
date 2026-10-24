"""Fresh HTTP factories, real PostgreSQL auth and disposable Redis quotas.

These are full Flask dispatch tests, not an owned HTTP transport/deadline proof.
Every provider-preparation attempt is rejected; no provider network is used.
"""
from datetime import UTC, datetime, timedelta
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
from time import monotonic, sleep
from uuid import uuid4

import pytest
from redis import Redis

from src.models.ai_execution import AIExecution
from src.models.assessment import UserSession, db
from src.models.credits import CreditLedgerEntry
from src.models.data_consent_log import CATEGORY_AI_PROCESSING, record_consent
from tests.postgres_runtime import require_disposable_postgres_runtime_url
from tests.test_postgres_ai_boundaries import _seed_user
from tests.test_postgres_ai_execution_registry import registry


@pytest.fixture
def redis_server(tmp_path):
    # Refuse native host/service data: this probe must explicitly opt in and
    # point at the existing confirmed-disposable PostgreSQL runtime fixture.
    require_disposable_postgres_runtime_url()
    if os.environ.get('CP_INSIGHTS_HTTP_REDIS_PROBE') != 'disposable-loopback-only':
        pytest.skip('Disposable Redis runtime probe is not enabled')
    binary = shutil.which('redis-server')
    if binary is None:
        pytest.fail('Opted-in real Redis proof requires redis-server')
    with socket.socket() as reserved:
        reserved.bind(('127.0.0.1', 0))
        port = reserved.getsockname()[1]
    log = (tmp_path / 'redis.log').open('wb')
    process = subprocess.Popen([binary, '--bind', '127.0.0.1', '--port', str(port),
        '--protected-mode', 'yes', '--save', '', '--appendonly', 'no',
        '--maxmemory', '24mb', '--maxmemory-policy', 'noeviction',
        '--dir', str(tmp_path), '--daemonize', 'no'], stdout=log, stderr=subprocess.STDOUT)
    client = Redis(host='127.0.0.1', port=port, socket_timeout=0.2,
        socket_connect_timeout=0.2, decode_responses=True)
    try:
        deadline = monotonic() + 5
        while True:
            try:
                if client.ping():
                    break
            except Exception:
                pass
            if process.poll() is not None or monotonic() >= deadline:
                pytest.fail('Disposable Redis did not become ready')
            sleep(0.02)
        assert client.info('server')['redis_version'] == '8.10.2'
        yield process, client, f'redis://127.0.0.1:{port}/0'
    finally:
        client.close()
        if process.poll() is None:
            process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
        log.close()
        assert process.poll() is not None


def _identity(registry, *, expired=False):
    app, _ = registry
    owner = _seed_user(app, [])
    tokens = ['synthetic-http-session-' + uuid4().hex for _ in range(2)]
    with app.app_context():
        record_consent(owner, CATEGORY_AI_PROCESSING, False)
        for token in tokens:
            db.session.add(UserSession(user_id=owner, session_token=token,
                expires_at=(datetime(2020, 1, 1) if expired else
                    datetime.now(UTC).replace(tzinfo=None) + timedelta(hours=1)), is_active=True))
        db.session.commit()
    return owner, tokens


def _configuration(registry, redis_url):
    app, _ = registry
    with app.app_context():
        return {'database_url': db.engine.url.render_as_string(hide_password=False),
            'redis_url': redis_url, 'secret_key': 'synthetic-http-secret-at-least-32-characters',
            'provider': 'groq', 'model': 'synthetic-http-model',
            'api_key': 'synthetic-unused-http-key', 'input_rate': '1', 'output_rate': '1',
            'operator_stop': '', 'allowed_origins': ['https://app.example.test'],
            'invitation_lookup_key': 'synthetic-http-invitation-at-least-32-characters'}


def _requests(config, specifications):
    worker = Path(__file__).with_name('fixtures') / 'insights_http_request_worker.py'
    # Do not inherit test-helper mode, dotenv, credentials or unrelated paths.
    environment = {key: os.environ[key] for key in ('SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP')
        if key in os.environ}
    completed = subprocess.run([sys.executable, '-I', '-B', str(worker)],
        input=json.dumps({'configuration': config, 'requests': specifications}),
        text=True, capture_output=True, env=environment, timeout=20)
    assert completed.returncode == 0, completed.stderr
    value = json.loads(completed.stdout)
    assert value['provider_attempts'] == 0
    for response in value['responses']:
        assert response['headers']['Strict-Transport-Security'].startswith('max-age=')
        if response['status'] >= 400:
            assert response['body']['success'] is False
    return value['responses']


def _bearer(token, *, peer='192.0.2.1'):
    return {'headers': {'Authorization': 'Bearer ' + token}, 'peer': peer}


def _assert_no_billing(registry, *owners):
    app, _ = registry
    with app.app_context():
        assert CreditLedgerEntry.query.filter(CreditLedgerEntry.user_id.in_(owners)).count() == 0
        assert AIExecution.query.filter(AIExecution.user_id.in_(owners)).count() == 0


def test_real_redis_quota_is_exactly_once_and_shared_across_fresh_http_processes(registry, redis_server):
    _, redis, url = redis_server
    owner, tokens = _identity(registry)
    other_owner, other_tokens = _identity(registry)
    config = _configuration(registry, url)
    first = _requests(config, [_bearer(tokens[0])] * 5)
    second = _requests(config, [
        {'cookie': tokens[1], 'headers': {'Origin': 'https://app.example.test'}, 'peer': '198.51.100.2'},
        {'cookie': tokens[0], 'headers': {'Referer': 'https://app.example.test/dashboard'}, 'peer': '198.51.100.3'},
        _bearer(tokens[1], peer='198.51.100.4'),
        {'cookie': tokens[1], 'headers': {'Origin': 'https://app.example.test'}, 'peer': '198.51.100.5'},
        _bearer(tokens[1], peer='198.51.100.6')])
    assert [r['status'] for r in first + second] == [403] * 10
    assert all(r['body']['error_code'] == 'AI_PROCESSING_CONSENT_REQUIRED' for r in first + second)
    limited = _requests(config, [_bearer(tokens[0], peer='203.0.113.3')])[0]
    assert limited['status'] == 429 and limited['body']['code'] == 'RATE_LIMITED'
    assert 1 <= limited['body']['retry_after_seconds'] <= 3600
    assert limited['headers']['Retry-After'] == str(limited['body']['retry_after_seconds'])
    independent = _requests(config, [_bearer(other_tokens[0], peer='192.0.2.1')])[0]
    assert independent['status'] == 403
    assert independent['body']['error_code'] == 'AI_PROCESSING_CONSENT_REQUIRED'
    keys = list(redis.scan_iter())
    assert any(f'user:{owner}' in key for key in keys)
    assert any(f'user:{other_owner}' in key for key in keys)
    assert all(token not in key for key in keys for token in tokens + other_tokens)
    assert all(0 < redis.ttl(key) <= 3600 for key in keys)
    _assert_no_billing(registry, owner, other_owner)


def test_real_http_cookie_origin_and_bearer_policy_precede_shared_redis(registry, redis_server):
    _, redis, url = redis_server
    owner, tokens = _identity(registry)
    config = _configuration(registry, url)
    # All rejected before limiter; even the explicit supplied Bearer must not
    # bypass a disallowed Origin. Preflight does not consume a request quota.
    denied = _requests(config, [{'cookie': tokens[0]},
        {'cookie': tokens[0], 'headers': {'Origin': 'https://evil.example.test'}},
        {'headers': {'Authorization': 'Bearer ' + tokens[0], 'Origin': 'https://evil.example.test'}},
        {'cookie': tokens[0], 'headers': {'Authorization': 'Bearer '}},
        {'headers': {'Origin': 'https://app.example.test',
            'Access-Control-Request-Method': 'POST',
            'Access-Control-Request-Headers': 'Authorization,Idempotency-Key'}, 'method': 'OPTIONS'}])
    assert [response['status'] for response in denied] == [403, 403, 403, 403, 200]
    assert all(response['body']['error'] == 'Forbidden' for response in denied[:4])
    assert denied[-1]['headers']['Access-Control-Allow-Origin'] == 'https://app.example.test'
    assert denied[-1]['headers']['Access-Control-Allow-Credentials'] == 'true'
    assert redis.dbsize() == 0
    accepted = _requests(config, [
        {'cookie': tokens[0], 'headers': {'Origin': 'https://app.example.test'}},
        {'cookie': tokens[1], 'headers': {'Referer': 'https://app.example.test/dashboard'}},
        _bearer(tokens[0])])
    assert [response['status'] for response in accepted] == [403] * 3
    assert all(response['body']['error_code'] == 'AI_PROCESSING_CONSENT_REQUIRED' for response in accepted)
    assert accepted[0]['headers']['Access-Control-Allow-Origin'] == 'https://app.example.test'
    assert accepted[0]['headers']['Access-Control-Allow-Credentials'] == 'true'
    assert redis.dbsize() > 0
    _assert_no_billing(registry, owner)


def test_fresh_http_factory_uses_real_postgres_session_authentication(registry, redis_server):
    _, _, url = redis_server
    owner, tokens = _identity(registry, expired=True)
    responses = _requests(_configuration(registry, url), [
        _bearer(tokens[0]), _bearer('synthetic-http-missing-session')])
    assert [response['status'] for response in responses] == [401, 401]
    other_owner, valid_tokens = _identity(registry)
    precedence = _requests(_configuration(registry, url), [
        {'cookie': valid_tokens[0], 'headers': {'Authorization': 'Bearer synthetic-http-invalid'}},
        {'cookie': tokens[0], 'headers': {'Authorization': 'Bearer ' + valid_tokens[1]}}])
    assert [response['status'] for response in precedence] == [401, 403]
    assert precedence[1]['body']['error_code'] == 'AI_PROCESSING_CONSENT_REQUIRED'
    _assert_no_billing(registry, owner, other_owner)


def test_real_redis_disconnect_is_fail_closed_without_memory_fallback(registry, redis_server):
    process, redis, url = redis_server
    owner, tokens = _identity(registry)
    config = _configuration(registry, url)
    healthy = _requests(config, [_bearer(tokens[0])])[0]
    assert healthy['status'] == 403
    assert redis.dbsize() > 0
    process.terminate()
    process.wait(timeout=5)
    failed = _requests(config, [_bearer(tokens[1])])[0]
    assert failed['status'] == 500
    assert failed['body'] == {'error': 'Internal server error', 'success': False}
    assert not any(secret in json.dumps(failed) for secret in (tokens[0], tokens[1], url, config['database_url']))
    _assert_no_billing(registry, owner)
