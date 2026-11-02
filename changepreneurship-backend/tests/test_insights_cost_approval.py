from contextlib import contextmanager
from fractions import Fraction
from types import SimpleNamespace

import pytest

from src.models.credits import CreditLedgerEntry
from src.models.mvp_logic import SpendingCap
from src.models.assessment import db
from src.routes import ai_routes
from src.services.insights_report_service import InsightsPrompt, InsightsReportService
from src.services.personal_cache_service import PersonalCacheState
from src.utils.exact_amount import public_amount
from tests.test_insights_groq_transport import offline_groq
from tests.test_insights_provider_failure import _stub_consented_ai_context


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


def test_real_fraction_quote_is_exact_signed_and_rejects_tamper_or_changed_rates(
    client, app, monkeypatch, offline_groq,
):
    _outcome, requests, _redis = offline_groq
    token = _approved_founder(client)
    headers = {'Authorization': f'Bearer {token}'}
    _stub_consented_ai_context(monkeypatch)
    monkeypatch.setattr(ai_routes, 'collect_assessment_data', lambda _user_id: {
        'phases': [], 'responses': {},
    })
    rate = '0.123456789123456789123456789'
    changed_rate = '0.123456789123456789123456790'
    # These are indistinguishable as binary floats, but approval must bind
    # the exact configured decimal, including changes below float precision.
    assert float(rate) == float(changed_rate)
    monkeypatch.setenv('LLM_INPUT_EUR_PER_M_TOKEN', rate)
    monkeypatch.setenv('LLM_OUTPUT_EUR_PER_M_TOKEN', '0.987654321987654321')

    preview = client.post('/api/ai/insights-report', headers=headers, json={})
    assert preview.status_code == 428
    cost_quote = preview.json['quote']
    exact_cost = (
        cost_quote['input_token_bound'] * Fraction(rate)
        + cost_quote['output_token_bound'] * Fraction('0.987654321987654321')
    ) / 1_000_000
    assert cost_quote['max_actual_cost_eur'] == public_amount(exact_cost)
    assert Fraction(cost_quote['max_actual_cost_eur']) == exact_cost
    with app.app_context():
        signed = ai_routes._insights_approval_serializer().loads(cost_quote['approval_token'])
        assert signed['actual_cost_eur'] == public_amount(exact_cost)

    tampered = client.post('/api/ai/insights-report', headers=headers, json={
        'approved': True, 'approval_token': cost_quote['approval_token'] + '.tampered',
    })
    assert tampered.status_code == 428
    assert tampered.json['error_code'] == 'AI_USAGE_APPROVAL_REQUIRED'

    monkeypatch.setenv('LLM_INPUT_EUR_PER_M_TOKEN', changed_rate)
    stale = client.post('/api/ai/insights-report', headers=headers, json={
        'approved': True, 'approval_token': cost_quote['approval_token'],
    })
    assert stale.status_code == 428
    assert stale.json['error_code'] == 'AI_USAGE_APPROVAL_REQUIRED'
    assert stale.json['quote']['max_actual_cost_eur'] != cost_quote['max_actual_cost_eur']
    assert requests == []
    with app.app_context():
        assert CreditLedgerEntry.query.count() == 0


@pytest.mark.parametrize('monthly_cap,within_cap', [('1.0001', True), ('0.2', False), (None, True)])
def test_real_fractional_balance_and_monthly_remaining_stay_exact(
    client, app, monkeypatch, offline_groq, monthly_cap, within_cap,
):
    _outcome, requests, _redis = offline_groq
    token = _approved_founder(client)
    headers = {'Authorization': f'Bearer {token}'}
    _stub_consented_ai_context(monkeypatch)
    monkeypatch.setattr(ai_routes, 'collect_assessment_data', lambda _user_id: {
        'phases': [], 'responses': {},
    })
    spent = Fraction('0.12345')
    with app.app_context():
        from src.models.assessment import User
        user = User.query.filter_by(username='cost_approval_founder').one()
        account = ai_routes.credit_service.get_or_create_account(user.id)
        account.balance = Fraction('49.9975')
        account.monthly_spend = spent
        account.monthly_cap = Fraction(monthly_cap) if monthly_cap is not None else None
        account.monthly_cap_user_set = True
        db.session.commit()

    preview = client.post('/api/ai/insights-report', headers=headers, json={})

    assert preview.status_code == 428
    cost_quote = preview.json['quote']
    assert cost_quote['credit_balance'] == '49.9975'
    assert cost_quote['monthly_spend'] == public_amount(spent)
    assert cost_quote['sufficient_credits'] is True
    assert cost_quote['within_monthly_cap'] is within_cap
    if monthly_cap is None:
        assert cost_quote['monthly_cap_remaining'] is None
    else:
        assert Fraction(cost_quote['monthly_cap_remaining']) == Fraction(monthly_cap) - spent
    assert requests == []
    with app.app_context():
        assert CreditLedgerEntry.query.count() == 0


@pytest.mark.parametrize('cap_amount,expected_status', [(0, 403), (0.00005, 403), (0.0001, 428)])
def test_real_subcent_quote_is_not_rounded_away_before_spending_cap(
    client, app, monkeypatch, offline_groq, cap_amount, expected_status,
):
    _outcome, requests, _redis = offline_groq
    token = _approved_founder(client)
    headers = {'Authorization': f'Bearer {token}'}
    _stub_consented_ai_context(monkeypatch)
    monkeypatch.setattr(ai_routes, 'collect_assessment_data', lambda _user_id: {
        'phases': [], 'responses': {},
    })
    monkeypatch.setenv('LLM_INPUT_EUR_PER_M_TOKEN', '0.001')
    monkeypatch.setenv('LLM_OUTPUT_EUR_PER_M_TOKEN', '0.002')
    with app.app_context():
        from src.models.assessment import User
        user = User.query.filter_by(username='cost_approval_founder').one()
        db.session.add(SpendingCap(
            user_id=user.id, amount=cap_amount, cap_type='per_action',
            requires_approval_above_amount=False,
        ))
        db.session.commit()

    preview = client.post('/api/ai/insights-report', headers=headers, json={})

    assert preview.status_code == expected_status
    cost_quote = preview.json['quote']
    billed_price = Fraction(cost_quote['max_billed_price_eur'])
    assert 0 < billed_price < Fraction('0.005')
    assert billed_price == Fraction(cost_quote['max_billed_credits']) * Fraction('0.1')
    assert cost_quote['blocked_by_per_action_cap'] is (expected_status == 403)
    assert requests == []
    with app.app_context():
        assert CreditLedgerEntry.query.count() == 0


@pytest.mark.parametrize('field,invalid', [
    ('balance', True), ('balance', None), ('balance', 'NaN'),
    ('monthly_spend', 'Infinity'), ('monthly_cap', True),
])
def test_malformed_public_balance_fails_closed_before_dispatch(
    client, app, monkeypatch, offline_groq, field, invalid,
):
    _outcome, requests, _redis = offline_groq
    token = _approved_founder(client)
    _stub_consented_ai_context(monkeypatch)
    monkeypatch.setattr(ai_routes, 'collect_assessment_data', lambda _user_id: {
        'phases': [], 'responses': {},
    })
    malformed = {'balance': 50, 'monthly_spend': 0, 'monthly_cap': None}
    malformed[field] = invalid
    monkeypatch.setattr(ai_routes.credit_service, 'get_balance', lambda _user_id: malformed)

    response = client.post('/api/ai/insights-report', headers={
        'Authorization': f'Bearer {token}',
    }, json={})

    assert response.status_code == 500
    assert response.json['success'] is False
    assert requests == []
    with app.app_context():
        assert CreditLedgerEntry.query.count() == 0


@pytest.mark.parametrize('approval_policy,expected_status', [(False, 403), (True, 428)])
def test_real_exact_quote_above_float_cap_cannot_bypass_approval(
    client, app, monkeypatch, offline_groq, approval_policy, expected_status,
):
    _outcome, requests, _redis = offline_groq
    token = _approved_founder(client)
    _stub_consented_ai_context(monkeypatch)
    monkeypatch.setattr(ai_routes, 'collect_assessment_data', lambda _user_id: {
        'phases': [], 'responses': {},
    })
    # The output bound alone costs exactly EUR0.10 after markup. Positive
    # input cost puts the real quote just above that cap, below float precision.
    monkeypatch.setenv('LLM_INPUT_EUR_PER_M_TOKEN', '1e-20')
    monkeypatch.setenv('LLM_OUTPUT_EUR_PER_M_TOKEN', '4.8828125')
    with app.app_context():
        from src.models.assessment import User
        user = User.query.filter_by(username='cost_approval_founder').one()
        db.session.add(SpendingCap(
            user_id=user.id, amount=0.1, cap_type='per_action',
            requires_approval_above_amount=approval_policy,
        ))
        db.session.commit()

    response = client.post('/api/ai/insights-report', headers={
        'Authorization': f'Bearer {token}',
    }, json={})

    assert response.status_code == expected_status
    cost_quote = response.json['quote']
    assert Fraction(cost_quote['max_billed_price_eur']) > Fraction('0.1')
    assert float(cost_quote['max_billed_price_eur']) == 0.1
    assert cost_quote['per_action_cap_exceeded'] is True
    assert cost_quote['requires_per_action_cap_approval'] is approval_policy
    assert cost_quote['blocked_by_per_action_cap'] is (not approval_policy)
    assert requests == []
    with app.app_context():
        assert CreditLedgerEntry.query.count() == 0
