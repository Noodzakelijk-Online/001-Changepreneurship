"""Real legacy HTTP method contract; no provider/network or billing permitted."""
import pytest

from src.models.assessment import db
from src.models.credits import CreditLedgerEntry
from src.models.data_consent_log import CATEGORY_AI_PROCESSING, CATEGORY_SENSITIVE, record_consent
from tests.test_ai_rate_limit import _register


@pytest.mark.parametrize('method', ['GET', 'HEAD'])
@pytest.mark.parametrize('consented', [False, True])
@pytest.mark.parametrize('approved', [False, True])
@pytest.mark.parametrize('authentication', ['bearer', 'cookie'])
def test_safe_insights_methods_cannot_enter_generation_or_billing(
        app, client, monkeypatch, record_property, method, consented, approved, authentication):
    registration = _register(client)
    owner = registration['user']['id']
    with app.app_context():
        for category in (CATEGORY_AI_PROCESSING, CATEGORY_SENSITIVE):
            record_consent(owner, category, consented)
        db.session.commit()
    attempts = []

    def forbidden(*_args, **_kwargs):
        attempts.append('legacy-work')
        raise AssertionError('Safe HTTP method reached legacy AI work')

    monkeypatch.setattr('src.routes.ai_routes.InsightsReportService', forbidden)
    monkeypatch.setattr('src.routes.ai_routes.collect_assessment_data', forbidden)
    headers = {}
    if authentication == 'bearer':
        client.delete_cookie('session_token')
        headers['Authorization'] = 'Bearer ' + registration['session_token']
    response = client.open('/api/ai/insights-report', method=method, headers=headers,
        json={'approved': approved, 'refresh': True, 'approval_token': 'synthetic-method-only-token'})
    record_property('downstream_attempts', len(attempts))
    assert response.status_code == 405
    assert response.headers['Allow'] == 'POST'
    assert attempts == []
    if method == 'HEAD':
        assert response.data == b''
    else:
        assert response.json['success'] is False
    with app.app_context():
        assert CreditLedgerEntry.query.filter_by(user_id=owner).count() == 0


@pytest.mark.parametrize('method', ['GET', 'HEAD'])
@pytest.mark.parametrize('authorization', ['', 'Bearer synthetic-nonexistent-session'])
def test_safe_insights_methods_preserve_real_authentication(client, monkeypatch, method, authorization):
    monkeypatch.setattr('src.routes.ai_routes.InsightsReportService',
        lambda: pytest.fail('Unauthenticated safe method reached provider preparation'))
    response = client.open('/api/ai/insights-report', method=method,
        headers={'Authorization': authorization})
    assert response.status_code == 401
    if method == 'HEAD':
        assert response.data == b''


def test_insights_automatic_preflight_cannot_enter_generation(client, monkeypatch):
    monkeypatch.setattr('src.routes.ai_routes.InsightsReportService',
        lambda: pytest.fail('Automatic preflight reached provider preparation'))
    response = client.options('/api/ai/insights-report')
    assert response.status_code == 200
    assert response.data == b''
