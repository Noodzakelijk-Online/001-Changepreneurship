"""Synthetic real-storage HTTP probe; never a production executor entrypoint."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
case = json.loads(sys.stdin.readline())
from src.services.insights_http_app import create_insights_http_app

app = create_insights_http_app(case['configuration'])
from src.routes import ai_routes
from src.models.assessment import db
from src.utils.limiter import limiter

provider_attempts = []


def reject_provider(*args, **kwargs):
    provider_attempts.append(True)
    raise AssertionError('A denied request reached provider preparation')


ai_routes.InsightsReportService = reject_provider
assert app.testing is False and limiter.enabled is True
assert type(limiter.storage).__name__ == 'RedisStorage'
assert app.config['RATELIMIT_SWALLOW_ERRORS'] is False
assert app.config['RATELIMIT_IN_MEMORY_FALLBACK_ENABLED'] is False
client = app.test_client()
responses = []
try:
    for specification in case['requests']:
        if specification.get('cookie'):
            client.set_cookie('session_token', specification['cookie'])
        else:
            client.delete_cookie('session_token')
        response = client.open('/api/ai/insights-report',
            method=specification.get('method', 'POST'),
            headers=specification.get('headers', {}), json={},
            environ_overrides={'REMOTE_ADDR': specification.get('peer', '192.0.2.1')})
        responses.append({'status': response.status_code, 'body': response.get_json(),
            'headers': {key: value for key, value in response.headers.items()
                if key in ('Retry-After', 'Strict-Transport-Security',
                    'Access-Control-Allow-Origin', 'Access-Control-Allow-Credentials', 'Allow')}})
    assert not provider_attempts
    print(json.dumps({'responses': responses, 'provider_attempts': len(provider_attempts)}))
finally:
    with app.app_context():
        db.session.remove()
        db.engine.dispose()
