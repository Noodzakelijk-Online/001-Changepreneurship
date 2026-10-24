"""Shared real Flask policy and isolated HTTP-factory setup, not executor proof."""
import json
import logging
import os
from pathlib import Path
import subprocess
import sys

from flask import Flask, jsonify, request
import pytest

from src.utils import api_policy


def _app(origins):
    app = Flask('shared-policy-' + str(id(origins)))
    app.config['ENFORCE_ANONYMOUS_API_BOUNDARY_IN_TESTS'] = True
    api_policy.configure_api_policy(app, allowed_origins=origins)

    @app.route('/api/private', methods=['GET', 'POST'])
    def private():
        return jsonify({'success': True, 'cookie_present': bool(request.cookies.get('session_token'))})

    @app.get('/api/health', endpoint='health')
    def health():
        return jsonify({'success': True})

    @app.post('/api/users')
    def users():
        return jsonify({'success': True})

    @app.get('/api/fault')
    def fault():
        raise RuntimeError('synthetic-private-error-details')

    @app.get('/api/retry')
    def retry():
        response = jsonify({'detail': 'Slow down'})
        response.status_code = 429
        if 'retry' in request.args:
            response.headers['Retry-After'] = request.args['retry']
        return response

    @app.get('/api/strict-referrer')
    def strict_referrer():
        response = jsonify({'success': True})
        response.headers['Referrer-Policy'] = 'no-referrer'
        return response
    return app


@pytest.mark.parametrize('method', ['get', 'post'])
def test_missing_token_is_denied_before_view(method):
    response = getattr(_app(['https://app.example.test']).test_client(), method)('/api/private')
    assert response.status_code == 401
    assert response.json == {'error': 'No session token provided', 'success': False}


@pytest.mark.parametrize('headers,code', [
    ({}, 403), ({'Origin': 'https://app.example.test'}, 200),
    ({'Referer': 'https://app.example.test/page'}, 200),
    ({'Origin': 'https://app.example.test.attacker.invalid'}, 403),
    ({'Referer': 'https://app.example.test.attacker.invalid/page'}, 403),
    ({'Origin': 'null'}, 403),
    ({'Authorization': 'Bearer '}, 403),
    ({'Authorization': 'Bearer \t '}, 403),
    ({'Authorization': 'Bearer ', 'Origin': 'https://app.example.test'}, 200),
    ({'Authorization': 'Bearer synthetic-token'}, 200),
])
def test_production_cookie_origin_policy(headers, code, monkeypatch):
    monkeypatch.setenv('FLASK_ENV', 'production')
    client = _app(['https://app.example.test/']).test_client()
    client.set_cookie('session_token', 'synthetic-cookie')
    response = client.post('/api/private', headers=headers)
    assert response.status_code == code
    assert response.headers['Strict-Transport-Security'] == 'max-age=31536000; includeSubDomains'
    if code == 200:
        assert response.json['cookie_present'] is True


@pytest.mark.parametrize('header,cookie,token,source', [
    ('', '', '', None), ('', 'cookie-token', 'cookie-token', 'cookie'),
    ('Bearer ', 'cookie-token', 'cookie-token', 'cookie'),
    ('Bearer \t ', 'cookie-token', 'cookie-token', 'cookie'),
    ('Bearer ', '', '', None), ('Bearer header-token', '', 'header-token', 'header'),
    ('Bearer header-token', 'cookie-token', 'header-token', 'header'),
    ('legacy-raw-token', 'cookie-token', 'legacy-raw-token', 'header'),
])
def test_authentication_and_origin_policy_share_credential_selection(header, cookie, token, source):
    from src.utils.auth import get_session_credential, get_session_token
    app = Flask('credential-selection')
    with app.test_request_context(headers={'Authorization': header, 'Cookie': 'session_token=' + cookie}):
        assert get_session_credential() == (token, source)
        assert get_session_token() == token


def test_bearer_without_origin_and_allowed_preflight(monkeypatch):
    monkeypatch.setenv('FLASK_ENV', 'production')
    client = _app(['https://app.example.test']).test_client()
    assert client.post('/api/private', headers={'Authorization': 'Bearer synthetic-token'}).status_code == 200
    response = client.options('/api/private', headers={
        'Origin': 'https://app.example.test', 'Access-Control-Request-Method': 'POST',
        'Access-Control-Request-Headers': 'Authorization,Content-Type,Idempotency-Key',
    })
    assert response.status_code == 200
    assert response.headers['Access-Control-Allow-Origin'] == 'https://app.example.test'
    assert response.headers['Access-Control-Allow-Credentials'] == 'true'
    assert 'Idempotency-Key' in response.headers['Access-Control-Allow-Headers']


def test_origins_are_copied_and_isolated_between_apps(monkeypatch):
    monkeypatch.setenv('FLASK_ENV', 'production')
    source = ['https://first.example.test/']
    first = _app(source)
    second = _app(['https://second.example.test'])
    source[:] = ['https://mutated.example.test']
    for app, allowed, blocked in ((first, 'first', 'second'), (second, 'second', 'first')):
        client = app.test_client()
        client.set_cookie('session_token', 'synthetic-cookie')
        accepted = client.post('/api/private', headers={'Origin': f'https://{allowed}.example.test'})
        assert accepted.status_code == 200
        assert accepted.headers['Access-Control-Allow-Origin'] == f'https://{allowed}.example.test'
        denied = client.post('/api/private', headers={'Origin': f'https://{blocked}.example.test'})
        assert denied.status_code == 403 and 'Access-Control-Allow-Origin' not in denied.headers
    assert first.config['API_ALLOWED_ORIGINS'] == ('https://first.example.test',)


@pytest.mark.parametrize('raw,expected', [(None, 60), ('bad', 60), ('0', 1), ('-7', 1), ('86401', 86400), ('9', 9)])
def test_rate_error_envelope_and_headers(raw, expected):
    url = '/api/retry' + ('' if raw is None else '?retry=' + raw)
    response = _app(['https://app.example.test']).test_client().get(url, headers={'Authorization': 'Bearer synthetic'})
    assert response.status_code == 429
    assert response.json == {'success': False, 'error': 'Slow down', 'detail': 'Slow down',
        'code': 'RATE_LIMITED', 'retry_after_seconds': expected}
    assert response.headers['Retry-After'] == str(expected)
    assert response.headers['X-Content-Type-Options'] == 'nosniff'


def test_safe_errors_public_exception_and_strict_headers(caplog):
    client = _app(['https://app.example.test']).test_client()
    assert client.get('/api/health').status_code == 200
    assert client.get('/api/unknown').status_code == 404
    with caplog.at_level(logging.INFO):
        fault = client.get('/api/fault', headers={'Authorization': 'Bearer synthetic-secret-token'})
        client.post('/api/users', headers={'Authorization': 'Bearer synthetic-secret-token'})
    assert fault.status_code == 500 and fault.json == {'error': 'Internal server error', 'success': False}
    assert 'synthetic-private-error-details' not in caplog.text
    assert 'synthetic-secret-token' not in caplog.text and 'token=present' in caplog.text
    response = client.get('/api/strict-referrer', headers={'Authorization': 'Bearer synthetic'})
    assert response.headers['Referrer-Policy'] == 'no-referrer'
    assert response.headers['X-Frame-Options'] == 'DENY'


def test_duplicate_setup_is_rejected_without_doubling_hooks():
    app = _app(['https://app.example.test'])
    before = len(app.before_request_funcs[None]), len(app.after_request_funcs[None])
    with pytest.raises(RuntimeError, match='already configured'):
        api_policy.configure_api_policy(app, allowed_origins=['https://other.example.test'])
    assert (len(app.before_request_funcs[None]), len(app.after_request_funcs[None])) == before


def test_main_uses_the_shared_hook_implementations():
    from src.main import app
    assert app.before_request_funcs[None][:3] == [api_policy.enforce_anonymous_api_boundary,
        api_policy.audit_log, api_policy.csrf_origin_check]
    assert app.after_request_funcs[None][1:3] == [api_policy.set_security_headers, api_policy.normalize_api_error_envelope]


@pytest.mark.parametrize('mode', ['valid', 'contaminated', 'contaminated-helper', 'failed-startup',
    'invalid-memory', 'invalid-blank', 'invalid-origin', 'invalid-key', 'invalid-extra'])
def test_http_factory_isolated_process_configuration(mode):
    config = {'database_url': 'postgresql+psycopg://synthetic@127.0.0.1:9/synthetic',
        'redis_url': 'redis://127.0.0.1:9/0', 'secret_key': 'synthetic-quote-secret-for-isolated-tests',
        'provider': 'groq', 'model': 'llama-3.3-70b-versatile', 'api_key': 'synthetic-unused-provider-key',
        'input_rate': '1', 'output_rate': '2', 'operator_stop': '',
        'allowed_origins': ['https://app.example.test/'],
        'invitation_lookup_key': 'synthetic-stable-invitation-lookup-key'}
    if mode == 'invalid-memory':
        config['redis_url'] = 'memory://'
    elif mode == 'invalid-blank':
        config['redis_url'] = ''
    elif mode == 'invalid-origin':
        config['allowed_origins'] = ['https://*.example.test']
    elif mode == 'invalid-key':
        config['invitation_lookup_key'] = 'short'
    elif mode == 'invalid-extra':
        config['RATELIMIT_ENABLED'] = False
    worker = Path(__file__).with_name('fixtures') / 'insights_http_policy_worker.py'
    env = {key: os.environ[key] for key in ('SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP') if key in os.environ}
    result = subprocess.run([sys.executable, '-I', '-B', str(worker)],
        input=json.dumps({'mode': mode, 'configuration': config}), env=env,
        text=True, capture_output=True, timeout=20)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {'mode': mode, 'passed': True}
