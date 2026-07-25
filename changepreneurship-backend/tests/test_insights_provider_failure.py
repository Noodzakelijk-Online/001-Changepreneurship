from src.models.credits import CreditLedgerEntry
from src.routes import ai_routes


def _register(client):
    response = client.post('/api/auth/register', json={
        'username': 'provider_failure_founder',
        'email': 'provider_failure_founder@example.test',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    })
    assert response.status_code == 201
    return response.json


def test_provider_failure_is_truthful_retryable_and_refunded(client, app, monkeypatch):
    registration = _register(client)

    class FailedProvider:
        groq_key = 'configured'
        groq_model = 'test-model'

        def invalidate_cache(self, _user_id):
            pass

        def will_hit_cache(self, _user_id, _assessment_data):
            return False

        def _build_user_prompt(self, _assessment_data):
            return 'assessment data'

        def generate_report(self, _user_id, _assessment_data):
            return {'_fallback': True}

    monkeypatch.setattr(ai_routes, 'InsightsReportService', FailedProvider)
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(ai_routes, 'token_pricing_configured', lambda: True)
    monkeypatch.setattr(ai_routes, 'quote', lambda *_args: {'actual_cost_eur': 0.40, 'input_tokens': 1, 'output_tokens': 1})
    monkeypatch.setattr(ai_routes, 'collect_assessment_data', lambda _user_id: {'phases': [], 'responses': {}})

    response = client.get('/api/ai/insights-report', headers={
        'Authorization': f"Bearer {registration['session_token']}",
    })

    assert response.status_code == 200
    assert response.json['generation'] == {
        'mode': 'fallback',
        'retryable': True,
        'credits_charged': False,
        'message': 'The AI provider did not return a usable result. No AI analysis was generated, and any reserved credits were refunded. Please retry later.',
    }
    assert response.json['governance'] == {'label': 'NO_AI_RESULT', 'reason': 'PROVIDER_UNAVAILABLE'}
    with app.app_context():
        entry = CreditLedgerEntry.query.one()
        assert entry.status == 'REFUNDED'
        assert entry.billed_credits == 10
