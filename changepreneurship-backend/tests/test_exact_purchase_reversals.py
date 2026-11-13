"""Real webhook/ledger transactions; only the external Stripe boundary is fake."""
from fractions import Fraction

import pytest

from src.models.assessment import db
from src.models.credits import (
    CreditAccount, CreditCheckoutIntent, CreditLedgerEntry, CreditPurchaseAdjustment, StripeWebhookEvent,
)
from src.services import credit_service
from tests.test_stripe_checkout import (
    USER_ID, _add_user, _create_checkout, _dispute_event, _paid_event,
    _post_delete, _post_event, _refund_event,
)


def _paid_purchase(app, client, monkeypatch, *, legacy=False):
    _add_user(app)
    _, intent, _ = _create_checkout(app, monkeypatch, credits=100)
    if legacy:
        with app.app_context():
            CreditCheckoutIntent.query.one().reversal_calculation_version = 'legacy_whole_credit'
            db.session.commit()
    assert _post_event(client, monkeypatch, _paid_event(intent)).status_code == 200
    return intent


@pytest.mark.parametrize(('amount', 'reversed_value', 'net_value'), [
    (1, '0.1', '99.9'), (9, '0.9', '99.1'), (11, '1.1', '98.9'),
    (999, '99.9', '0.1'), (1000, 100, 0),
])
def test_new_purchase_refunds_preserve_every_paid_cent_and_replay_once(
    app, client, monkeypatch, amount, reversed_value, net_value,
):
    intent = _paid_purchase(app, client, monkeypatch)
    event = _refund_event(intent, event_id='evt_exact_refund', status='succeeded', amount=amount)
    response = _post_event(client, monkeypatch, event)
    assert response.status_code == 200
    assert response.json['reversed_credits'] == reversed_value
    assert response.json['net_credited_credits'] == net_value
    assert _post_event(client, monkeypatch, event).json == {'received': True, 'duplicate': True}
    with app.app_context():
        purchase = CreditLedgerEntry.query.one()
        checkout = CreditCheckoutIntent.query.one()
        assert CreditAccount.query.one().balance == 115 - Fraction(amount, 10)
        assert purchase.reversed_credits == Fraction(amount, 10)
        assert checkout.reversed_credits == Fraction(amount, 10)
        assert purchase.to_dict()['reversed_credits'] == reversed_value
        assert purchase.reversal_calculation_version == 'cent_exact_v2'
        assert checkout.reversal_calculation_version == 'cent_exact_v2'
        assert StripeWebhookEvent.query.filter_by(event_id=event['id']).one().result == response.json


def test_cumulative_cent_refunds_do_not_wait_for_a_whole_credit(app, client, monkeypatch):
    intent = _paid_purchase(app, client, monkeypatch)
    for index, (amount, expected) in enumerate([(9, '0.9'), (1, 1), (9, '1.9'), (1, 2)]):
        response = _post_event(client, monkeypatch, _refund_event(
            intent, event_id=f'evt_cent_{index}', refund_id=f're_cent_{index}',
            status='succeeded', amount=amount, created=1_700_000_100 + index,
        ))
        assert response.status_code == 200
        assert response.json['reversed_credits'] == expected
    with app.app_context():
        assert CreditAccount.query.one().balance == 113
        assert CreditCheckoutIntent.query.one().reversed_amount_cents == 20


@pytest.mark.parametrize('terminal_status', ['failed', 'canceled'])
def test_failed_or_canceled_cent_hold_restores_exact_available_value(
    app, client, monkeypatch, terminal_status,
):
    intent = _paid_purchase(app, client, monkeypatch)
    held = _post_event(client, monkeypatch, _refund_event(
        intent, event_id='evt_hold', amount=1,
    ))
    assert held.json['reversed_credits'] == '0.1'
    with app.app_context():
        assert CreditAccount.query.one().balance == Fraction('114.9')
    released = _post_event(client, monkeypatch, _refund_event(
        intent, event_id='evt_release', amount=1, status=terminal_status, created=1_700_000_200,
    ))
    assert released.status_code == 200
    assert released.json['reversed_credits'] == 0
    with app.app_context():
        assert CreditAccount.query.one().balance == 115
        assert CreditCheckoutIntent.query.one().reconciliation_required is False


def test_spent_purchase_cent_refund_records_exact_debt_without_affecting_usage(app, client, monkeypatch):
    intent = _paid_purchase(app, client, monkeypatch)
    with app.app_context():
        allowed, _ = credit_service.charge(USER_ID, 'spent', 'AI_REASONING', actual_cost_eur='4.6')
        assert allowed
    response = _post_event(client, monkeypatch, _refund_event(
        intent, event_id='evt_spent', amount=1, status='succeeded',
    ))
    assert response.json['reversed_credits'] == '0.1'
    with app.app_context():
        account = CreditAccount.query.one()
        assert account.balance == Fraction('-0.1')
        assert account.monthly_spend == 115
        allowed, _ = credit_service.charge(USER_ID, 'must_block', 'AI_REASONING', actual_cost_eur='0.001')
        assert not allowed
        assert CreditLedgerEntry.query.count() == 2


def test_cent_dispute_and_refund_overlap_are_capped_then_reinstated_exactly(app, client, monkeypatch):
    intent = _paid_purchase(app, client, monkeypatch)
    refund = _post_event(client, monkeypatch, _refund_event(
        intent, event_id='evt_refund_overlap', amount=999, status='succeeded',
    ))
    assert refund.json['reversed_credits'] == '99.9'
    dispute = _post_event(client, monkeypatch, _dispute_event(
        intent, event_id='evt_withdrawn', event_type='charge.dispute.funds_withdrawn',
        amount=9, status='needs_response', created=1_700_000_200,
        balance_transactions=[{'amount': -9}],
    ))
    assert dispute.status_code == 200
    assert dispute.json['reversed_credits'] == 100
    release = _post_event(client, monkeypatch, _dispute_event(
        intent, event_id='evt_reinstated', event_type='charge.dispute.funds_reinstated',
        amount=9, status='won', created=1_700_000_300,
        balance_transactions=[{'amount': -9}, {'amount': 9}],
    ))
    assert release.status_code == 200
    assert release.json['reversed_credits'] == '99.9'
    with app.app_context():
        assert CreditAccount.query.one().balance == Fraction('15.1')


def test_erased_owner_cent_hold_release_retains_obligation_without_recreating_account(app, client, monkeypatch):
    intent = _paid_purchase(app, client, monkeypatch)
    hold = _post_event(client, monkeypatch, _refund_event(intent, event_id='evt_erasure_hold', amount=1))
    assert hold.json['reversed_credits'] == '0.1'
    assert _post_delete(client, monkeypatch).status_code == 200
    release = _post_event(client, monkeypatch, _refund_event(
        intent, event_id='evt_erasure_release', amount=1, status='failed', created=1_700_000_200,
    ))
    assert release.status_code == 200
    with app.app_context():
        checkout = CreditCheckoutIntent.query.one()
        assert checkout.user_id is None
        assert checkout.reconciliation_required is True
        assert checkout.status == 'RECONCILIATION_REQUIRED'
        assert CreditAccount.query.count() == 0
        assert CreditLedgerEntry.query.count() == 0


def test_legacy_purchase_keeps_original_rounding_after_new_events(app, client, monkeypatch):
    intent = _paid_purchase(app, client, monkeypatch, legacy=True)
    for index, (amount, expected) in enumerate([(9, 0), (1, 1)]):
        response = _post_event(client, monkeypatch, _refund_event(
            intent, event_id=f'evt_legacy_{index}', refund_id=f're_legacy_{index}',
            amount=amount, status='succeeded', created=1_700_000_100 + index,
        ))
        assert response.json['reversed_credits'] == expected
    with app.app_context():
        assert CreditAccount.query.one().balance == 114
        assert CreditLedgerEntry.query.one().reversal_calculation_version == 'legacy_whole_credit'


def test_early_cent_refund_is_deducted_once_when_payment_confirmation_arrives(app, client, monkeypatch):
    _add_user(app)
    _, intent, _ = _create_checkout(app, monkeypatch, credits=100)
    early = _post_event(client, monkeypatch, _refund_event(
        intent, event_id='evt_early_cent', amount=1, status='succeeded',
    ))
    assert early.status_code == 200
    assert early.json['reversed_credits'] == '0.1'
    with app.app_context():
        assert CreditAccount.query.count() == 0
        assert CreditCheckoutIntent.query.one().reconciliation_required is True
    completed = _post_event(client, monkeypatch, _paid_event(intent))
    assert completed.json == {
        'received': True, 'credited': True, 'reversed_credits': '0.1', 'net_credited_credits': '99.9',
    }
    duplicate = _paid_event(intent)
    duplicate['id'] = 'evt_paid_again'
    assert _post_event(client, monkeypatch, duplicate).json['credited'] is False
    with app.app_context():
        assert CreditAccount.query.one().balance == Fraction('114.9')
        assert CreditLedgerEntry.query.count() == 1
        assert CreditCheckoutIntent.query.one().reconciliation_required is False


@pytest.mark.parametrize('version', ['unknown_policy', 'legacy_whole_credit'])
def test_unknown_or_mismatched_purchase_policy_rolls_back_event_and_balance(app, client, monkeypatch, version):
    intent = _paid_purchase(app, client, monkeypatch)
    with app.app_context():
        CreditCheckoutIntent.query.one().reversal_calculation_version = version
        db.session.commit()
    rejected = _post_event(client, monkeypatch, _refund_event(
        intent, event_id='evt_bad_policy', amount=1,
    ))
    assert rejected.status_code == 500
    with app.app_context():
        assert CreditAccount.query.one().balance == 115
        assert CreditLedgerEntry.query.one().reversed_credits == 0
        assert CreditPurchaseAdjustment.query.count() == 0
        assert StripeWebhookEvent.query.filter_by(event_id='evt_bad_policy').count() == 0


def test_cent_refund_after_erasure_does_not_invent_preexisting_credit_obligation(app, client, monkeypatch):
    intent = _paid_purchase(app, client, monkeypatch)
    assert _post_delete(client, monkeypatch).status_code == 200
    refunded = _post_event(client, monkeypatch, _refund_event(
        intent, event_id='evt_detached_cent', amount=1, status='succeeded',
    ))
    assert refunded.status_code == 200
    assert refunded.json['reversed_credits'] == '0.1'
    with app.app_context():
        checkout = CreditCheckoutIntent.query.one()
        assert checkout.reversal_calculation_version == 'cent_exact_v2'
        assert checkout.reconciliation_required is False
        assert checkout.status == 'PARTIALLY_REVERSED'
        assert CreditAccount.query.count() == 0
        assert CreditLedgerEntry.query.count() == 0
