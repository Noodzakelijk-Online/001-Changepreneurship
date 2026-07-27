import json
from types import SimpleNamespace

import pytest

from src.models.credits import CreditLedgerEntry
from src.routes import ai_routes
from src.services import insights_report_service as insights_report_module
from src.services.insights_report_service import InsightsReportService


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
    assert 'consensus' not in response.json['report']
    with app.app_context():
        entry = CreditLedgerEntry.query.one()
        assert entry.status == 'REFUNDED'
        assert entry.billed_credits == 10


def test_fallback_report_omits_groq_consensus_provenance(monkeypatch):
    service = InsightsReportService()
    monkeypatch.setattr(service, '_call_groq', lambda _prompt: {
        **service._fallback_report(),
        'consensus': {
            'models': [{'provider': 'groq', 'model': service.groq_model}],
            'confidence': 1.0,
        },
    })

    report = service.generate_report(0, {'phases': [], 'responses': {}})

    assert report['_fallback'] is True
    assert 'consensus' not in report


@pytest.mark.parametrize('failure_stage', ['generation', 'settlement'])
def test_post_charge_exception_refunds_reserved_charge(
    client, app, monkeypatch, failure_stage,
):
    registration = _register(client)
    failure_message = f'{failure_stage} failed'

    class ExceptionalProvider:
        groq_key = 'configured'
        groq_model = 'test-model'

        def invalidate_cache(self, _user_id):
            pass

        def will_hit_cache(self, _user_id, _assessment_data):
            return False

        def _build_user_prompt(self, _assessment_data):
            return 'assessment data'

        def generate_report(self, _user_id, _assessment_data):
            if failure_stage == 'generation':
                raise RuntimeError(failure_message)
            return {
                'entrepreneur': {},
                '_metering': {
                    'provider': 'groq',
                    'model': self.groq_model,
                    'input_tokens': 2,
                    'output_tokens': 3,
                },
            }

    monkeypatch.setattr(ai_routes, 'InsightsReportService', ExceptionalProvider)
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(ai_routes, 'token_pricing_configured', lambda: True)
    monkeypatch.setattr(
        ai_routes,
        'quote',
        lambda *_args: {'actual_cost_eur': 0.40, 'input_tokens': 1, 'output_tokens': 1},
    )
    monkeypatch.setattr(ai_routes, 'cost_eur', lambda *_args: 0.10)
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: {'phases': [], 'responses': {}},
    )
    if failure_stage == 'settlement':
        monkeypatch.setattr(
            ai_routes.credit_service,
            'settle_quote',
            lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError(failure_message)),
        )

    response = client.get('/api/ai/insights-report', headers={
        'Authorization': f"Bearer {registration['session_token']}",
    })

    assert response.status_code == 500
    assert response.json['error'] == failure_message
    with app.app_context():
        assert CreditLedgerEntry.query.one().status == 'REFUNDED'


def test_refund_failure_does_not_mask_the_original_exception(client, monkeypatch):
    registration = _register(client)

    class ExceptionalProvider:
        groq_key = 'configured'
        groq_model = 'test-model'

        def invalidate_cache(self, _user_id):
            pass

        def will_hit_cache(self, _user_id, _assessment_data):
            return False

        def _build_user_prompt(self, _assessment_data):
            return 'assessment data'

        def generate_report(self, _user_id, _assessment_data):
            raise RuntimeError('original generation failure')

    monkeypatch.setattr(ai_routes, 'InsightsReportService', ExceptionalProvider)
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(ai_routes, 'token_pricing_configured', lambda: True)
    monkeypatch.setattr(
        ai_routes,
        'quote',
        lambda *_args: {'actual_cost_eur': 0.40, 'input_tokens': 1, 'output_tokens': 1},
    )
    monkeypatch.setattr(
        ai_routes,
        'collect_assessment_data',
        lambda _user_id: {'phases': [], 'responses': {}},
    )
    monkeypatch.setattr(
        ai_routes.credit_service,
        'refund',
        lambda *_args: (_ for _ in ()).throw(RuntimeError('refund failure')),
    )

    response = client.get('/api/ai/insights-report', headers={
        'Authorization': f"Bearer {registration['session_token']}",
    })

    assert response.status_code == 500
    assert response.json['error'] == 'original generation failure'


def test_successful_provider_cannot_set_internal_report_metadata(monkeypatch):
    provider_report = {
        'entrepreneur': {'score': 70},
        '_fallback': True,
        '_metering': {'provider': 'attacker', 'input_tokens': 999999},
        '_from_cache': True,
        'generated_at': 'attacker-controlled',
        'consensus': {
            'models': [{'provider': 'attacker', 'model': 'attacker-model'}],
            'confidence': 1.0,
        },
    }
    completion = SimpleNamespace(
        choices=[SimpleNamespace(
            message=SimpleNamespace(content=json.dumps(provider_report)),
        )],
        usage=SimpleNamespace(prompt_tokens=12, completion_tokens=8),
    )

    class FakeGroq:
        def __init__(self, **_kwargs):
            self.chat = SimpleNamespace(completions=SimpleNamespace(
                create=lambda **_call_kwargs: completion,
            ))

    monkeypatch.setattr(insights_report_module, 'Groq', FakeGroq)
    service = InsightsReportService()
    service.groq_key = 'configured'
    service.groq_model = 'trusted-model'

    report = service.generate_report(0, {'phases': [], 'responses': {}})

    assert '_fallback' not in report
    assert '_from_cache' not in report
    assert report['_metering'] == {
        'provider': 'groq',
        'model': 'trusted-model',
        'input_tokens': 12,
        'output_tokens': 8,
    }
    assert report['generated_at'] != 'attacker-controlled'
    assert report['consensus'] == {
        'models': [{'model': 'trusted-model', 'provider': 'groq'}],
        'confidence': 0.0,
        'phases_analyzed': 0,
        'responses_analyzed': 0,
    }
