from datetime import datetime, timedelta
from types import SimpleNamespace

from src.models.assessment import User, db
from src.models.credits import (
    CHECKOUT_STATUS_CREDITED,
    CreditAccount,
    CreditCheckoutIntent,
    CreditLedgerEntry,
    CreditPurchaseAdjustment,
)
from src.services import credit_service
from src.services.stripe_checkout_service import StripeCheckoutService


USER_ID = 811
CHECKOUT_KEY = "legacy-checkout-key"
SESSION_ID = "cs_test_legacy"
PAYMENT_INTENT_ID = "pi_test_legacy"
CHARGE_ID = "ch_test_legacy"


def _create_legacy_purchase(app, *, with_receipt=True):
    with app.app_context():
        db.session.add(User(
            id=USER_ID,
            username="legacy_billing_founder",
            email="legacy-billing-founder@example.test",
            password_hash="hashed",
        ))
        intent = CreditCheckoutIntent(
            checkout_key=CHECKOUT_KEY,
            user_id=USER_ID,
            credits=100,
            amount_cents=1_000,
            currency="eur",
            status=CHECKOUT_STATUS_CREDITED,
            provider_session_id=SESSION_ID,
            provider_payment_intent_id=None,
            provider_charge_id=None,
            provider_livemode=None,
            expires_at=datetime.utcnow() + timedelta(hours=1),
            resolved_at=datetime.utcnow(),
        )
        db.session.add(intent)
        db.session.commit()
        if with_receipt:
            credit_service.grant_paid_credits(
                USER_ID,
                100,
                10.0,
                "stripe",
                SESSION_ID,
            )
        return intent.id


def _expanded_legacy_session(*, amount_cents=1_000):
    return {
        "id": SESSION_ID,
        "mode": "payment",
        "payment_status": "paid",
        "livemode": False,
        "currency": "eur",
        "amount_total": amount_cents,
        "client_reference_id": str(USER_ID),
        "metadata": {
            "checkout_intent_id": CHECKOUT_KEY,
            "user_id": str(USER_ID),
            "credits": "100",
            "kind": "venture_credit_replenishment",
        },
        "payment_intent": {
            "id": PAYMENT_INTENT_ID,
            "amount_received": amount_cents,
            "currency": "eur",
            "status": "succeeded",
            "latest_charge": {
                "id": CHARGE_ID,
                "payment_intent": PAYMENT_INTENT_ID,
                "amount": amount_cents,
                "currency": "eur",
                "paid": True,
            },
        },
    }


def _install_retrieval_client(monkeypatch, session):
    calls = []

    class FakeStripeClient:
        def __init__(self, api_key, *, stripe_version):
            assert stripe_version == "2026-02-25.clover"
            assert api_key == "sk_test_backfill"

            def retrieve(session_id, params=None, options=None):
                calls.append((session_id, params, options))
                return session

            self.v1 = SimpleNamespace(
                checkout=SimpleNamespace(
                    sessions=SimpleNamespace(retrieve=retrieve),
                ),
            )

    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_backfill")
    monkeypatch.setattr(
        StripeCheckoutService,
        "_stripe",
        staticmethod(lambda: SimpleNamespace(StripeClient=FakeStripeClient)),
    )
    return calls


def test_release_gate_passes_without_settled_purchases_or_provider_access(
    app,
    monkeypatch,
):
    def forbidden_provider_access():
        raise AssertionError("empty release gate must not contact Stripe")

    monkeypatch.setattr(
        StripeCheckoutService,
        "_stripe",
        staticmethod(forbidden_provider_access),
    )
    result = app.test_cli_runner().invoke(
        args=["backfill-stripe-purchase-identities"],
    )

    assert result.exit_code == 0
    assert "stripe_identity_required_purchases: 0" in result.output
    assert "stripe_identity_missing_after: 0" in result.output
    assert "status: ok" in result.output


def test_release_gate_is_provider_free_and_fails_for_unmapped_legacy_purchase(
    app,
    monkeypatch,
):
    _create_legacy_purchase(app, with_receipt=False)

    def forbidden_provider_access():
        raise AssertionError("dry-run release gate must not contact Stripe")

    monkeypatch.setattr(
        StripeCheckoutService,
        "_stripe",
        staticmethod(forbidden_provider_access),
    )
    runner = app.test_cli_runner()
    result = runner.invoke(args=["backfill-stripe-purchase-identities"])

    assert result.exit_code == 1
    assert "stripe_identity_missing_before: 1" in result.output
    assert "stripe_identity_missing_after: 1" in result.output
    assert "identity reconciliation required" in result.output


def test_confirmed_backfill_enables_metadata_free_refund_reconciliation(
    app,
    monkeypatch,
):
    intent_id = _create_legacy_purchase(app)
    calls = _install_retrieval_client(
        monkeypatch,
        _expanded_legacy_session(),
    )
    runner = app.test_cli_runner()

    result = runner.invoke(args=[
        "backfill-stripe-purchase-identities",
        "--apply",
        "--confirm",
        "BACKFILL_STRIPE_PURCHASE_IDENTITIES",
    ])

    assert result.exit_code == 0, result.output
    assert "stripe_identity_backfilled: 1" in result.output
    assert "stripe_identity_missing_after: 0" in result.output
    assert calls == [(
        SESSION_ID,
        {"expand": ["payment_intent.latest_charge"]},
        None,
    )]

    with app.app_context():
        intent = db.session.get(CreditCheckoutIntent, intent_id)
        assert intent.provider_payment_intent_id == PAYMENT_INTENT_ID
        assert intent.provider_charge_id == CHARGE_ID
        assert intent.provider_livemode is False

        result = StripeCheckoutService.reconcile_event({
            "id": "evt_legacy_refund",
            "type": "refund.updated",
            "livemode": False,
            "created": 1_700_100_000,
            "data": {
                "object": {
                    "id": "re_legacy",
                    "status": "succeeded",
                    "amount": 100,
                    "currency": "eur",
                    "payment_intent": PAYMENT_INTENT_ID,
                    "charge": CHARGE_ID,
                    "metadata": {},
                },
            },
        })

        assert result["reversed_credits"] == 10
        assert CreditPurchaseAdjustment.query.one().checkout_intent_id == intent_id
        assert CreditLedgerEntry.query.one().reversed_credits == 10
        assert CreditAccount.query.one().balance == 140


def test_backfill_rejects_mismatched_provider_amount_without_partial_mutation(
    app,
    monkeypatch,
):
    intent_id = _create_legacy_purchase(app, with_receipt=False)
    _install_retrieval_client(
        monkeypatch,
        _expanded_legacy_session(amount_cents=999),
    )
    runner = app.test_cli_runner()

    result = runner.invoke(args=[
        "backfill-stripe-purchase-identities",
        "--apply",
        "--confirm",
        "BACKFILL_STRIPE_PURCHASE_IDENTITIES",
    ])

    assert result.exit_code == 1
    assert "stripe_identity_backfill_failed: 1" in result.output
    assert "stripe_identity_missing_after: 1" in result.output
    with app.app_context():
        intent = db.session.get(CreditCheckoutIntent, intent_id)
        assert intent.provider_payment_intent_id is None
        assert intent.provider_charge_id is None
        assert intent.provider_livemode is None


def test_apply_requires_exact_confirmation(app):
    runner = app.test_cli_runner()

    result = runner.invoke(args=[
        "backfill-stripe-purchase-identities",
        "--apply",
        "--confirm",
        "WRONG",
    ])

    assert result.exit_code == 2
    assert "BACKFILL_STRIPE_PURCHASE_IDENTITIES" in result.output
