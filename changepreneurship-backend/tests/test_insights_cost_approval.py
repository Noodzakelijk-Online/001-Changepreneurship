from contextlib import contextmanager
from types import SimpleNamespace

from src.routes import ai_routes
from src.services.insights_report_service import InsightsPrompt, InsightsReportService
from src.services.personal_cache_service import PersonalCacheState


def _approved_founder(client):
    registration = client.post('/api/auth/register', json={
        'username': 'cost_approval_founder',
        'email': 'cost_approval_founder@example.test',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    })
    assert registration.status_code == 201
    session_token = registration.json['session_token']
    consent = client.post('/api/v1/consent/grant', headers={
        'Authorization': f'Bearer {session_token}',
    }, json={'categories': ['AI_PROCESSING', 'SENSITIVE_DATA']})
    assert consent.status_code == 201
    return session_token


def test_insights_cache_miss_returns_signed_quote_without_charging(
    app,
    client,
    monkeypatch,
):
    session_token = _approved_founder(client)
    charges = []

    class Provider(InsightsReportService):
        generation_lock = None

        def __init__(self):
            self.groq_key = 'configured-test-key'
            self.groq_model = 'test-model'

        def build_prompt(self, _user_id, _assessment_data):
            return InsightsPrompt('system instructions', 'founder context')

        def probe_cached_report(self, _user_id, _prompt):
            return True, None

        def probe_personal_cache_state(self, _user_id):
            return PersonalCacheState.AVAILABLE

        def generate_report(self, *_args, **_kwargs):
            raise AssertionError('quote preview must not dispatch the provider')

    @contextmanager
    def generation_boundary(*_args, **_kwargs):
        yield lambda: True

    monkeypatch.setattr(ai_routes, 'InsightsReportService', Provider)
    monkeypatch.setattr(ai_routes, 'collect_assessment_data', lambda _user_id: {
        'phases': [],
        'responses': {},
    })
    monkeypatch.setattr(ai_routes, 'token_pricing_configured', lambda: True)
    monkeypatch.setattr(ai_routes, 'quote', lambda *_args, **_kwargs: {
        'actual_cost_eur': 0.40,
        'input_tokens': 100,
        'output_tokens': 100,
    })
    monkeypatch.setattr(ai_routes, '_reconcile_insights_attempts_before_reuse', lambda *_args: None)
    monkeypatch.setattr(ai_routes.credit_service, 'get_reconciliation_attempt', lambda *_args: None)
    monkeypatch.setattr(ai_routes, '_insights_generation_boundary', generation_boundary)
    monkeypatch.setattr(ai_routes.credit_service, 'charge', lambda **kwargs: charges.append(kwargs))

    response = client.post('/api/ai/insights-report', headers={
        'Authorization': f'Bearer {session_token}',
    }, json={})

    assert response.status_code == 428
    assert response.json['approval_required'] is True
    assert response.json['quote']['max_billed_credits'] == 10
    assert response.json['quote']['max_billed_price_eur'] == 1.0
    assert response.json['quote']['credit_balance'] == 50
    assert response.json['credits_charged'] is False
    assert response.json['quote']['approval_token']
    assert charges == []

    invalid = client.post('/api/ai/insights-report', headers={
        'Authorization': f'Bearer {session_token}',
    }, json={
        'approved': True,
        'approval_token': response.json['quote']['approval_token'] + 'tamper',
    })
    assert invalid.status_code == 428
    assert invalid.json['error_code'] == 'AI_USAGE_APPROVAL_REQUIRED'
    assert charges == []


def test_insights_approval_signature_is_bound_to_user_prompt_and_model(
    app,
    monkeypatch,
):
    monkeypatch.setattr(
        ai_routes.SpendingCapService,
        'check_per_action_cap',
        lambda _self, **_kwargs: {
            'allowed': True,
            'requires_approval': False,
            'reason': 'No per-action cap set.',
        },
    )
    monkeypatch.setattr(ai_routes.credit_service, 'get_balance', lambda _user_id: {
        'balance': 50,
        'monthly_cap': None,
        'monthly_spend': 0,
    })
    service = SimpleNamespace(groq_model='test-model')
    usage_quote = {
        'actual_cost_eur': 0.40,
        'input_tokens': 100,
        'output_tokens': 100,
    }

    with app.app_context():
        cost_quote = ai_routes._insights_cost_quote(
            17,
            'prompt-fingerprint',
            False,
            service,
            usage_quote,
        )
        assert ai_routes._insights_approval_is_valid(
            cost_quote['approval_token'],
            user_id=17,
            attempt_key='prompt-fingerprint',
            force_refresh=False,
            service=service,
            usage_quote=usage_quote,
            cost_quote=cost_quote,
        )
        assert not ai_routes._insights_approval_is_valid(
            cost_quote['approval_token'],
            user_id=18,
            attempt_key='prompt-fingerprint',
            force_refresh=False,
            service=service,
            usage_quote=usage_quote,
            cost_quote=cost_quote,
        )
        assert not ai_routes._insights_approval_is_valid(
            cost_quote['approval_token'],
            user_id=17,
            attempt_key='changed-prompt-fingerprint',
            force_refresh=False,
            service=service,
            usage_quote=usage_quote,
            cost_quote=cost_quote,
        )
        service.groq_model = 'changed-model'
        assert not ai_routes._insights_approval_is_valid(
            cost_quote['approval_token'],
            user_id=17,
            attempt_key='prompt-fingerprint',
            force_refresh=False,
            service=service,
            usage_quote=usage_quote,
            cost_quote=cost_quote,
        )
        monkeypatch.setattr(ai_routes, 'INSIGHTS_QUOTE_MAX_AGE_SECONDS', -1)
        assert not ai_routes._insights_approval_is_valid(
            cost_quote['approval_token'],
            user_id=17,
            attempt_key='prompt-fingerprint',
            force_refresh=False,
            service=SimpleNamespace(groq_model='test-model'),
            usage_quote=usage_quote,
            cost_quote=cost_quote,
        )
