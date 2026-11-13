from fractions import Fraction

import pytest

from src.models.assessment import User, db
from src.models.credits import CreditAccount, CreditLedgerEntry
from src.services import credit_service, token_pricing


def _user(name):
    user = User(username=name, email=f'{name}@example.com', password_hash='test-only')
    db.session.add(user)
    db.session.commit()
    return user.id


def _charge(user_id, cost, **kwargs):
    return credit_service.charge(user_id, 'exact_usage', 'AI_REASONING', cost, **kwargs)


def test_split_usage_equals_aggregate_after_every_database_reload(app):
    with app.app_context():
        split = _user('split-usage')
        aggregate = _user('aggregate-usage')
        for _ in range(100):
            allowed, info = _charge(split, '0.001')
            assert allowed is True
            assert info['entry']['billed_credits'] == '0.025'
            db.session.remove()
        allowed, info = _charge(aggregate, '0.1')
        assert allowed is True
        assert info['entry']['billed_credits'] == '2.5'
        assert credit_service.get_balance(split)['balance'] == '12.5'
        assert credit_service.get_balance(aggregate)['balance'] == '12.5'


def test_precise_tokens_settle_and_refund_without_float_round_trip(app, monkeypatch):
    monkeypatch.setenv(token_pricing.INPUT_RATE_ENV, '4.59999999999999999')
    monkeypatch.setenv(token_pricing.OUTPUT_RATE_ENV, '1')
    with app.app_context():
        user_id = _user('precise-tokens')
        account = credit_service.get_or_create_account(user_id)
        account.balance = 50
        db.session.commit()
        quoted = token_pricing.quote('x' * 200_000, 0)
        allowed, info = _charge(user_id, quoted['actual_cost_eur'], input_tokens=200_000)
        assert allowed is True
        entry_id = info['entry']['id']
        db.session.remove()
        for _ in range(2):
            receipt = credit_service.settle_quote(
                entry_id, user_id, token_pricing.cost_eur(100_000, 0), 100_000, 0,
            )
            assert receipt['actual_cost_eur_exact'] == '0.459999999999999999'
            assert receipt['billed_credits'] == '11.499999999999999975'
            assert receipt['balance_after'] == '38.500000000000000025'
            assert receipt['calculation_version'] == 'attributable_v2'
            db.session.remove()
        assert credit_service.refund(entry_id, user_id) is True
        assert credit_service.refund(entry_id, user_id) is False
        assert credit_service.get_balance(user_id)['balance'] == 50
        assert credit_service.get_balance(user_id)['monthly_spend'] == 0


def test_fractional_balance_and_cap_block_before_mutation(app):
    with app.app_context():
        user_id = _user('fractional-cap')
        account = credit_service.get_or_create_account(user_id)
        account.balance = Fraction(1, 40)
        account.monthly_cap = Fraction(1, 40)
        db.session.commit()
        allowed, info = _charge(user_id, '0.001000000000000001')
        assert allowed is False
        assert info['required'] == '0.025000000000000025'
        assert CreditLedgerEntry.query.filter_by(user_id=user_id).count() == 0
        account = db.session.get(CreditAccount, account.id)
        account.balance = 1
        db.session.commit()
        allowed, info = _charge(user_id, '0.001000000000000001')
        assert allowed is False
        assert info['error'] == 'MONTHLY_CAP_REACHED'
        assert info['monthly_cap'] == '0.025'


def test_exact_reserved_bound_cannot_be_exceeded_below_float_precision(app):
    with app.app_context():
        user_id = _user('exact-bound')
        allowed, info = _charge(user_id, '0.459999999999999999', input_tokens=10)
        assert allowed is True
        with pytest.raises(ValueError, match='exceeds the approved usage quote'):
            credit_service.settle_quote(info['entry']['id'], user_id, '0.46', 10, 0)
        db.session.rollback()
        assert credit_service.get_balance(user_id)['balance'] == '3.500000000000000025'


def test_fractional_receipts_are_returned_through_the_owner_billing_api(client, monkeypatch):
    user_id = _user('exact-receipt-api')
    user = db.session.get(User, user_id)
    monkeypatch.setattr('src.routes.billing.verify_session_token', lambda: (user, None, None, 200))
    _charge(user_id, '0.001')
    response = client.get('/api/v1/billing/usage')
    assert response.status_code == 200
    payload = response.get_json()
    assert payload['account']['balance'] == '14.975'
    assert payload['usage'][0]['billed_credits'] == '0.025'
    assert payload['usage'][0]['actual_cost_eur_exact'] == '0.001'


def test_privacy_export_preserves_fractional_amounts_as_json_decimals():
    import json
    from src.services.data_privacy_service import DataPrivacyService
    value = {'balance': Fraction(1999, 40), 'nested': [Fraction(1, 40)]}
    exported = DataPrivacyService._serialize_export_value(value)
    assert json.loads(json.dumps(exported)) == {'balance': '49.975', 'nested': ['0.025']}


def test_legacy_receipt_cannot_be_repriced_by_settlement_replay(app):
    with app.app_context():
        user_id = _user('legacy-settlement')
        account = credit_service.get_or_create_account(user_id)
        account.balance = 49
        account.monthly_spend = 1
        entry = CreditLedgerEntry(
            user_id=user_id, account_id=account.id, action_type='old_usage',
            category='AI_REASONING', actual_cost_eur=0.001, billed_credits=1,
            balance_after=49, input_tokens=1, output_tokens=1, status='CHARGED',
        )
        db.session.add(entry)
        db.session.commit()
        with pytest.raises(ValueError, match='Legacy usage'):
            credit_service.settle_quote(entry.id, user_id, '0.001', 1, 1)
        db.session.rollback()
        assert entry.calculation_version == 'legacy_whole_credit'
        assert entry.actual_cost_eur_exact is None
        assert entry.billed_credits == 1
        assert credit_service.get_balance(user_id)['balance'] == 49
