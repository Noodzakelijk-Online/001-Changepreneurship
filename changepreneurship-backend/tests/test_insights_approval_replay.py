"""Real signed quotes, real ledger, real offline SDK; never a paid provider."""
from fractions import Fraction
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from src.models.assessment import db
from src.models.credits import CreditLedgerEntry
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from src.services import credit_service, insights_approval
from src.services.data_privacy_service import DataPrivacyService
from src.routes import ai_routes
from tests.test_insights_groq_transport import offline_groq
from tests.test_insights_provider_failure import _register, _stub_consented_ai_context


@pytest.mark.parametrize('outcome_name', ['success', 'rate-limit'])
def test_same_signed_refresh_approval_never_creates_another_reservation_or_sdk_call(
    client, app, monkeypatch, offline_groq, outcome_name,
):
    outcome, requests, _redis = offline_groq
    outcome['value'] = outcome_name
    registration = _register(client)
    _stub_consented_ai_context(monkeypatch)
    monkeypatch.setattr(ai_routes, 'collect_assessment_data', lambda _owner: {
        'phases': [], 'responses': {},
    })
    headers = {'Authorization': f"Bearer {registration['session_token']}"}
    preview = client.post('/api/ai/insights-report', headers=headers, json={'refresh': True})
    assert preview.status_code == 428
    approved = {'refresh': True, 'approved': True,
        'approval_token': preview.json['quote']['approval_token']}
    first = client.post('/api/ai/insights-report', headers=headers, json=approved)
    assert first.status_code == (200 if outcome_name == 'success' else 503)
    assert len(requests) == 1
    with app.app_context():
        assert CreditLedgerEntry.query.count() == 1
        account = ai_routes.credit_service.get_or_create_account(registration['user']['id'])
        balance = Fraction(account.balance)
        spent = Fraction(account.monthly_spend)
    replay = client.post('/api/ai/insights-report', headers=headers, json=approved)
    assert replay.status_code == 409
    assert replay.json['error_code'] == 'AI_APPROVAL_ALREADY_USED'
    assert replay.json['retryable'] is False
    assert 'report' not in replay.json
    assert 'credits_charged' not in replay.json, 'do not claim no previous charge'
    assert len(requests) == 1
    with app.app_context():
        assert CreditLedgerEntry.query.count() == 1
        account = ai_routes.credit_service.get_or_create_account(registration['user']['id'])
        assert (Fraction(account.balance), Fraction(account.monthly_spend)) == (balance, spent)

    # A consumed authorization is a denial-only lookup even after expiry, and
    # must not enter legacy compensation/reconciliation to authorize a refund.
    def forbidden_recovery(*_args, **_kwargs):
        raise AssertionError('Consumed approval must not trigger recovery')
    monkeypatch.setattr(ai_routes, '_reconcile_insights_attempts_before_reuse', forbidden_recovery)
    monkeypatch.setattr(ai_routes, '_compensate_settled_attempt', forbidden_recovery)
    monkeypatch.setattr(ai_routes, 'INSIGHTS_QUOTE_MAX_AGE_SECONDS', -1)
    replay = client.post('/api/ai/insights-report', headers=headers, json=approved)
    assert replay.status_code == 409
    assert replay.json['error_code'] == 'AI_APPROVAL_ALREADY_USED'
    assert len(requests) == 1


def _reservation(client, app):
    owner = _register(client)['user']['id']
    attempt = 'ai-insights-attempt:v1:' + 'a' * 64
    usage = {'actual_cost_eur': Fraction('0.4'), 'input_tokens': 100, 'output_tokens': 100}
    service = SimpleNamespace(groq_model='synthetic-model')
    quote = ai_routes._insights_cost_quote(owner, attempt, True, service, usage)
    binding = ai_routes._insights_approval_binding(quote['approval_token'], user_id=owner,
        attempt_key=attempt, force_refresh=True, service=service, usage_quote=usage, cost_quote=quote)
    assert binding is not None
    return binding, dict(user_id=owner, action_type='ai_insights_report', category='AI_REASONING',
        actual_cost_eur=usage['actual_cost_eur'], input_tokens=100, output_tokens=100,
        provider='groq', model=service.groq_model, attempt_key=attempt, insights_approval=binding)


@pytest.mark.parametrize('field,value', [('user_id', 999), ('attempt_key', 'other-attempt'),
    ('actual_cost_eur', Fraction('0.41')), ('input_tokens', 101), ('output_tokens', 99),
    ('provider', 'other-provider'), ('model', 'other-model')])
def test_locked_reservation_rejects_a_changed_private_binding(client, app, field, value):
    with app.app_context():
        binding, kwargs = _reservation(client, app)
        kwargs['insights_approval'] = replace(binding, **{field: value})
        allowed, result = credit_service.charge(**kwargs)
        assert not allowed and result['error'] == 'AI_APPROVAL_INVALID'
        assert CreditLedgerEntry.query.count() == 0
        assert credit_service.get_or_create_account(binding.user_id).balance == 50


@pytest.mark.parametrize('phase', ['account-lock', 'before-debit'])
def test_expiry_is_rechecked_after_waits_without_consumption(client, app, monkeypatch, phase):
    with app.app_context():
        binding, kwargs = _reservation(client, app)
        class ExpiredClock:
            @staticmethod
            def now(_zone): return binding.expires_at + timedelta(seconds=1)
        if phase == 'account-lock':
            original = credit_service.get_or_create_account
            def lock_then_expire(*args, **options):
                account = original(*args, **options)
                monkeypatch.setattr(insights_approval, 'datetime', ExpiredClock)
                return account
            monkeypatch.setattr(credit_service, 'get_or_create_account', lock_then_expire)
        else:
            original = credit_service._execution_reconciliation_block
            def check_then_expire(*args, **options):
                result = original(*args, **options)
                monkeypatch.setattr(insights_approval, 'datetime', ExpiredClock)
                return result
            monkeypatch.setattr(credit_service, '_execution_reconciliation_block', check_then_expire)
        allowed, result = credit_service.charge(**kwargs)
        assert not allowed and result['error'] == 'AI_APPROVAL_INVALID'
        assert CreditLedgerEntry.query.count() == 0


@pytest.mark.parametrize('committed', [False, True])
def test_consumption_and_debit_share_commit_even_when_ack_is_lost(client, app, monkeypatch, committed):
    with app.app_context():
        binding, kwargs = _reservation(client, app)
        db.session.rollback()
        original = db.session.commit
        def failed_commit():
            if committed: original()
            raise RuntimeError('synthetic lost reservation acknowledgement')
        monkeypatch.setattr(db.session, 'commit', failed_commit)
        with pytest.raises(RuntimeError): credit_service.charge(**kwargs)
        db.session.rollback()
        monkeypatch.setattr(db.session, 'commit', original)
        assert CreditLedgerEntry.query.count() == int(committed)
        allowed, result = credit_service.charge(**kwargs)
        if committed:
            assert not allowed and result['error'] == 'AI_APPROVAL_ALREADY_USED'
        else:
            assert allowed
        assert CreditLedgerEntry.query.count() == 1
        assert credit_service.get_or_create_account(binding.user_id).balance == 40


@pytest.mark.parametrize('value', [None, 'b' * 64])
def test_consumed_fingerprint_cannot_be_cleared_or_replaced_by_sql(client, app, value):
    with app.app_context():
        binding, kwargs = _reservation(client, app)
        assert credit_service.charge(**kwargs)[0]
        with pytest.raises(IntegrityError):
            db.session.execute(text('UPDATE credit_ledger_entry SET approval_fingerprint=:value'), {'value': value})
            db.session.commit()
        db.session.rollback()
        assert CreditLedgerEntry.query.one().approval_fingerprint == binding.fingerprint


def test_consumed_fingerprint_is_never_public_receipt_or_export_content(client, app):
    with app.app_context():
        binding, kwargs = _reservation(client, app)
        assert credit_service.charge(**kwargs)[0]
        entry = CreditLedgerEntry.query.one()
        assert 'approval_fingerprint' not in entry.to_dict()
        exported = DataPrivacyService().export_user_data(binding.user_id)
        import json
        assert binding.fingerprint not in json.dumps(exported)
        assert DataPrivacyService._is_sensitive_export_column('approval_fingerprint')


def test_quote_identities_are_random_while_revalidation_issues_no_authority(client, app):
    with app.app_context():
        binding, _kwargs = _reservation(client, app)
        usage = {'actual_cost_eur': Fraction('0.4'), 'input_tokens': 100, 'output_tokens': 100}
        service = SimpleNamespace(groq_model='synthetic-model')
        first = ai_routes._insights_cost_quote(binding.user_id, binding.attempt_key, True, service, usage)
        second = ai_routes._insights_cost_quote(binding.user_id, binding.attempt_key, True, service, usage)
        loads = ai_routes._insights_approval_serializer().loads
        assert loads(first['approval_token'])['approval_id'] != loads(second['approval_token'])['approval_id']
        assert ai_routes._insights_cost_quote(binding.user_id, binding.attempt_key, True,
            service, usage, issue_approval=False)['approval_token'] is None
        old = loads(first['approval_token'])
        old['version'] = 1
        assert not ai_routes._insights_approval_is_valid(ai_routes._insights_approval_serializer().dumps(old),
            user_id=binding.user_id, attempt_key=binding.attempt_key, force_refresh=True,
            service=service, usage_quote=usage, cost_quote=first)


@pytest.mark.parametrize('same_attempt', [False, True])
def test_another_request_cannot_reconcile_or_refund_a_v2_pending_marker(client, app, same_attempt):
    with app.app_context():
        binding, kwargs = _reservation(client, app)
        assert credit_service.charge(**kwargs)[0]
        entry = CreditLedgerEntry.query.one()
        entry.description = credit_service._attempt_reconciliation_description(binding.attempt_key, 'c' * 64)
        db.session.commit()
        attempt = binding.attempt_key if same_attempt else 'ai-insights-attempt:v1:' + 'd' * 64
        blocked = credit_service.reconcile_attempts_before_reuse(binding.user_id, 'ai_insights_report', attempt)
        assert blocked['error'] == 'ACTION_MANUAL_RECONCILIATION_REQUIRED'
        assert CreditLedgerEntry.query.one().status == 'CHARGED'
        assert credit_service.get_or_create_account(binding.user_id).balance == 40
        with pytest.raises(credit_service.UnresolvedAIExecution):
            credit_service.get_reconciliation_attempt(binding.user_id, 'ai_insights_report', binding.attempt_key)
        with pytest.raises(credit_service.UnresolvedAIExecution):
            credit_service._refund_unresolved_attempt_locked(CreditLedgerEntry.query.one(),
                credit_service.get_or_create_account(binding.user_id))
