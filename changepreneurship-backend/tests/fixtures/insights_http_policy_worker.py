"""Fresh process configuration probe: synthetic input, no storage/provider I/O."""
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
case = json.loads(sys.stdin.readline())
config = case['configuration']
mode = case['mode']
from src.services.insights_http_app import create_insights_http_app

if mode.startswith('contaminated'):
    if mode == 'contaminated-helper':
        os.environ['ENABLE_TEST_HELPERS'] = 'true'
    from src.utils.limiter import limiter
    before = dict(os.environ)
    enabled = limiter.enabled
    try:
        create_insights_http_app(config)
        raise AssertionError('Contaminated process accepted')
    except RuntimeError as error:
        assert str(error) == 'Fresh HTTP worker process required'
    assert dict(os.environ) == before and limiter.enabled is enabled
elif mode.startswith('invalid'):
    before = dict(os.environ)
    try:
        create_insights_http_app(config)
        raise AssertionError('Invalid configuration accepted')
    except ValueError:
        pass
    assert dict(os.environ) == before
elif mode == 'failed-startup':
    broken = dict(config, database_url=config['database_url'] + '?unsupported=yes')
    try:
        create_insights_http_app(broken)
        raise AssertionError('Unsupported DB configuration accepted')
    except ValueError:
        pass
    before = dict(os.environ)
    try:
        create_insights_http_app(config)
        raise AssertionError('Failed startup process reused')
    except RuntimeError:
        pass
    assert dict(os.environ) == before
elif mode == 'valid':
    from sqlalchemy.engine import Engine
    from redis import Redis
    attempts = []

    def reject_io(*_args, **_kwargs):
        attempts.append('unexpected-storage-io')
        raise AssertionError('Policy/setup must not touch storage')

    Engine.connect = reject_io
    Redis.execute_command = reject_io
    app = create_insights_http_app(config)
    from src.routes.ai_routes import get_insights_report
    from src.utils.limiter import limiter
    assert app.view_functions['ai.get_insights_report'] is get_insights_report
    assert app.secret_key == config['secret_key']
    assert app.config['INVITATION_LOOKUP_KEY'] == config['invitation_lookup_key']
    assert app.config['API_ALLOWED_ORIGINS'] == ('https://app.example.test',)
    assert app.config['RATELIMIT_ENABLED'] is True and limiter.enabled is True
    assert app.config['RATELIMIT_STORAGE_URI'] == config['redis_url']
    assert app.config['RATELIMIT_SWALLOW_ERRORS'] is False
    assert app.config['RATELIMIT_IN_MEMORY_FALLBACK_ENABLED'] is False
    assert type(limiter.storage).__name__ == 'RedisStorage'
    assert os.environ['ENABLE_TEST_HELPERS'] == 'false'
    assert os.environ['FLASK_ENV'] == 'production'
    assert 'src.main' not in sys.modules
    assert not any(rule.endpoint.startswith('test_helpers.') for rule in app.url_map.iter_rules())
    client = app.test_client()
    missing = client.post('/api/ai/insights-report', json={})
    assert missing.status_code == 401 and missing.json['success'] is False
    assert missing.headers['Strict-Transport-Security'].startswith('max-age=')
    client.set_cookie('session_token', 'synthetic-cookie')
    denied = client.post('/api/ai/insights-report', json={})
    assert denied.status_code == 403 and denied.json == {'error': 'Forbidden', 'success': False}
    assert attempts == []
    before = dict(os.environ)
    try:
        create_insights_http_app(config)
        raise AssertionError('Second HTTP app accepted in the same process')
    except RuntimeError:
        pass
    assert dict(os.environ) == before
else:
    raise AssertionError('Unknown fixed probe mode')
print(json.dumps({'mode': mode, 'passed': True}))
