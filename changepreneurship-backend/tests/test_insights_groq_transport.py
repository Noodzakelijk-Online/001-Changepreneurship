"""Exercise the metered provider boundary through the actual offline Groq SDK.

Only HTTP transport is substituted: SDK retries, exception conversion and JSON
parsing run normally. No request can reach a provider or use a real API key.
"""

import json
from fractions import Fraction

import httpx
import pytest
from groq import Groq as ActualGroq

from src.models.credits import CreditLedgerEntry
from src.routes import ai_routes
from src.services import insights_report_service as insights_module
from src.services.insights_report_service import InsightsPrompt, InsightsReportService
from tests.test_insights_provider_failure import (
    _FakeRedis,
    _register,
    _stub_consented_ai_context,
    _valid_report,
)


FAILURES = ['rate-limit', 'server-error', 'connect-timeout', 'read-timeout']


@pytest.fixture
def offline_groq(monkeypatch):
    """Inject only transport/base URL, retaining production constructor options."""
    requests = []
    clients = []
    outcome = {'value': 'rate-limit'}
    redis = _FakeRedis()
    monkeypatch.setenv('LLM_PROVIDER', 'groq')
    monkeypatch.setenv('LLM_MODEL', 'llama-3.3-70b-versatile')
    monkeypatch.setenv('GROQ_API_KEY', 'offline-transport-test-not-a-real-key')
    monkeypatch.delenv('OPERATOR_SAFETY_STOP', raising=False)
    monkeypatch.setenv('LLM_INPUT_EUR_PER_M_TOKEN', '1')
    monkeypatch.setenv('LLM_OUTPUT_EUR_PER_M_TOKEN', '2')
    monkeypatch.setattr(InsightsReportService, '_get_redis', lambda _self: redis)

    def transport(request):
        requests.append(request)
        assert request.method == 'POST'
        assert request.url.host == 'groq.invalid'
        assert request.url.path == '/openai/v1/chat/completions'
        failure = outcome['value']
        if failure == 'connect-timeout':
            raise httpx.ConnectTimeout('offline connect timeout', request=request)
        if failure == 'read-timeout':
            raise httpx.ReadTimeout('offline read timeout', request=request)
        if failure in {'rate-limit', 'server-error'}:
            return httpx.Response(
                429 if failure == 'rate-limit' else 500,
                json={'error': {'message': 'offline provider failure'}},
            )
        assert failure == 'success'
        return httpx.Response(200, json={
            'id': 'offline-completion',
            'object': 'chat.completion',
            'created': 1,
            'model': 'llama-3.3-70b-versatile',
            'choices': [{
                'index': 0,
                'finish_reason': 'stop',
                'message': {'role': 'assistant', 'content': json.dumps(_valid_report())},
            }],
            'usage': {'prompt_tokens': 40, 'completion_tokens': 30, 'total_tokens': 70},
        })

    def sdk_with_offline_transport(**kwargs):
        client = ActualGroq(
            **kwargs,
            base_url='https://groq.invalid',
            http_client=httpx.Client(transport=httpx.MockTransport(transport)),
        )
        clients.append(client)
        return client

    monkeypatch.setattr(insights_module, 'Groq', sdk_with_offline_transport)
    try:
        yield outcome, requests, redis
    finally:
        closed_by_service = [client.is_closed() for client in clients]
        for client in clients:
            client.close()
        assert all(closed_by_service), 'Service must close every SDK transport'


@pytest.mark.parametrize('failure', FAILURES)
def test_one_quoted_generation_dispatches_once_on_sdk_failure(offline_groq, failure):
    outcome, requests, _redis = offline_groq
    outcome['value'] = failure

    report = InsightsReportService()._call_groq(InsightsPrompt('system', 'founder context'))

    assert len(requests) == 1
    assert report['_fallback'] is True
    assert '_metering' not in report
    assert 'consensus' not in report


def test_offline_sdk_success_retains_exact_usage_and_request(offline_groq):
    outcome, requests, _redis = offline_groq
    outcome['value'] = 'success'
    service = InsightsReportService()
    prompt = InsightsPrompt('system', 'founder context')

    report = service._call_groq(prompt)

    assert len(requests) == 1
    payload = json.loads(requests[0].content)
    assert payload['messages'] == prompt.provider_messages()
    assert payload['max_tokens'] == service.MAX_OUTPUT_TOKENS
    assert payload['model'] == service.groq_model
    assert report['_metering'] == {
        'provider': 'groq', 'model': service.groq_model,
        'input_tokens': 40, 'output_tokens': 30,
    }
    assert '_fallback' not in report


@pytest.mark.parametrize('failure', FAILURES)
def test_sdk_failure_refunds_real_signed_quote_without_publishing(
    client, app, monkeypatch, offline_groq, failure,
):
    outcome, requests, redis = offline_groq
    outcome['value'] = failure
    registration = _register(client)
    _stub_consented_ai_context(monkeypatch)
    monkeypatch.setattr(ai_routes, 'collect_assessment_data', lambda _user_id: {
        'phases': [], 'responses': {},
    })
    headers = {'Authorization': f"Bearer {registration['session_token']}"}
    with app.app_context():
        account = ai_routes.credit_service.get_or_create_account(registration['user']['id'])
        before = (Fraction(account.balance), Fraction(account.monthly_spend))

    preview = client.post('/api/ai/insights-report', headers=headers, json={})
    assert preview.status_code == 428
    assert requests == []
    response = client.post('/api/ai/insights-report', headers=headers, json={
        'approved': True,
        'approval_token': preview.json['quote']['approval_token'],
    })

    assert len(requests) == 1
    assert response.status_code == 503
    assert response.json['error_code'] == 'PROVIDER_UNAVAILABLE'
    assert response.json['credits_charged'] is False
    assert response.json['retryable'] is True
    assert 'report' not in response.json
    assert 'usage_receipt' not in response.json
    with app.app_context():
        entry = CreditLedgerEntry.query.one()
        assert entry.status == 'REFUNDED'
        assert entry.billed_credits == Fraction(preview.json['quote']['max_billed_credits'])
        account = ai_routes.credit_service.get_or_create_account(registration['user']['id'])
        assert (Fraction(account.balance), Fraction(account.monthly_spend)) == before
    assert not any(key.startswith('insights:report:') for key in redis._values)


def test_real_sdk_success_settles_exact_cost_and_reuses_cache_without_dispatch(
    client, app, monkeypatch, offline_groq,
):
    outcome, requests, _redis = offline_groq
    outcome['value'] = 'success'
    registration = _register(client)
    _stub_consented_ai_context(monkeypatch)
    monkeypatch.setattr(ai_routes, 'collect_assessment_data', lambda _user_id: {
        'phases': [], 'responses': {},
    })
    headers = {'Authorization': f"Bearer {registration['session_token']}"}
    preview = client.post('/api/ai/insights-report', headers=headers, json={})
    assert preview.status_code == 428
    approved = client.post('/api/ai/insights-report', headers=headers, json={
        'approved': True, 'approval_token': preview.json['quote']['approval_token'],
    })
    assert approved.status_code == 200
    assert len(requests) == 1
    with app.app_context():
        entry = CreditLedgerEntry.query.one()
        assert entry.status == 'CHARGED'
        assert entry.actual_cost_eur_exact == Fraction(40 + 30 * 2, 1_000_000)
        assert entry.input_tokens == 40
        assert entry.output_tokens == 30
        charged = entry.billed_credits

    cached = client.post('/api/ai/insights-report', headers=headers, json={})
    assert cached.status_code == 200
    assert len(requests) == 1
    with app.app_context():
        assert CreditLedgerEntry.query.count() == 1
        assert CreditLedgerEntry.query.one().billed_credits == charged

    # The settled fractional debit becomes a public decimal string. A fresh
    # quote must still work without losing precision or making another call.
    refresh = client.post('/api/ai/insights-report', headers=headers, json={'refresh': True})
    assert refresh.status_code == 428
    assert len(requests) == 1
