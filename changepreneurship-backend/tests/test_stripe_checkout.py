from datetime import datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest

from src.models.assessment import User, db
from src.models.credits import (
    CHECKOUT_STATUS_CREDITED,
    CHECKOUT_STATUS_CREATING,
    CHECKOUT_STATUS_EXPIRED,
    CHECKOUT_STATUS_FAILED,
    CHECKOUT_STATUS_OPEN,
    CHECKOUT_STATUS_PARTIALLY_REVERSED,
    CHECKOUT_STATUS_RECONCILIATION_REQUIRED,
    CHECKOUT_STATUS_REVERSED,
    CreditAccount,
    CreditCheckoutIntent,
    CreditLedgerEntry,
    CreditPurchaseAdjustment,
    StripeWebhookEvent,
)
from src.models.owner_audit_event import OwnerAuditEvent
from src.services import credit_service
from src.services.data_privacy_service import DataPrivacyService
from src.services.stripe_checkout_service import (
    StripeCheckoutConflictError,
    StripeCheckoutError,
    StripeCheckoutService,
)


USER_ID = 71
USER_EMAIL = "founder@example.test"
NONCANONICAL_PUBLIC_BASE_URLS = (
    "",
    " https://changepreneurship.example",
    "https://user:password@changepreneurship.example",
    "https://changepreneurship.example?next=https://evil.example",
    "https://changepreneurship.example#fragment",
    "https://changepreneurship.example/billing",
    "https://changepreneurship.example:not-a-port",
    r"https://changepreneurship.example\@evil.example",
    "https://0x7f000001",
    "https://0x0a000001",
    "https://0xa9fea9fe",
    "https://0x7f.0.0.1",
    "https://2130706433",
    "https://0177.0.0.1",
    "https://127.1",
    "https://example.123",
    "https://example.0x7f",
    "https://example.0177",
    "https://foo.1",
    "https://foo.0x0",
    "https://0x1.0.0.0.1",
    "https://10.0.0.0x",
    "https://127.0.0.0x",
    "https://169.254.169.0x",
    "https://127.0.0.1",
    "https://10.0.0.1",
    "https://169.254.169.254",
    "https://0.0.0.0",
    "https://224.0.0.1",
    "https://8.8.8.8",
    "https://[::1]",
    "https://[ff02::1]",
    "https://[2606:4700:4700::1111]",
    "https://localhost",
    "https://intranet",
    "https://billing.internal",
    "https://billing.local",
    "https://xn--a.example",
    "https://xn--0.example.com",
    "https://xn--abc.example.com",
    "https://changepreneurship.xn--a",
    "https://changepreneurship.example:443",
)


def _add_user(app, *, user_id=USER_ID, email=USER_EMAIL):
    with app.app_context():
        db.session.add(User(
            id=user_id,
            username=f"founder_{user_id}",
            email=email,
            password_hash="hashed",
        ))
        db.session.commit()


def _verified_user():
    return (
        SimpleNamespace(id=USER_ID, email=USER_EMAIL),
        None,
        None,
        200,
    )


def _configure_checkout(monkeypatch):
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_valid")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "whsec_valid")
    monkeypatch.setenv(
        "PUBLIC_BASE_URL",
        "https://changepreneurship.example",
    )
    monkeypatch.delenv("OPERATOR_SAFETY_STOP", raising=False)


@pytest.mark.parametrize(
    ("stripe_key", "webhook_secret", "public_base_url"),
    (
        ("sk_test_valid", "   ", "https://changepreneurship.example"),
        (
            "sk_test_valid",
            "not-a-signing-secret",
            "https://changepreneurship.example",
        ),
        ("sk_test_valid", "whsec_valid", "   "),
        (" sk_test_valid", "whsec_valid", "https://changepreneurship.example"),
        ("sk_test_valid ", "whsec_valid", "https://changepreneurship.example"),
        ("sk_test_valid", " whsec_valid", "https://changepreneurship.example"),
        ("sk_test_valid", "whsec_valid ", "https://changepreneurship.example"),
        ("sk_test_valid", "whsec_valid", " https://changepreneurship.example"),
        ("sk_test_valid", "whsec_valid", "https://changepreneurship.example "),
    ),
)
def test_checkout_configuration_rejects_blank_or_malformed_required_values(
    monkeypatch,
    stripe_key,
    webhook_secret,
    public_base_url,
):
    monkeypatch.setenv("STRIPE_SECRET_KEY", stripe_key)
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", webhook_secret)
    monkeypatch.setenv("PUBLIC_BASE_URL", public_base_url)

    assert StripeCheckoutService.configured() is False


@pytest.mark.parametrize("public_base_url", NONCANONICAL_PUBLIC_BASE_URLS)
def test_checkout_rejects_noncanonical_origin_before_provider_contact(
    app,
    monkeypatch,
    public_base_url,
):
    _add_user(app)
    _configure_checkout(monkeypatch)
    monkeypatch.setenv("PUBLIC_BASE_URL", public_base_url)
    provider_calls = []

    def unexpected_provider_contact():
        provider_calls.append(True)
        raise AssertionError("Stripe SDK must not be loaded for an invalid origin")

    monkeypatch.setattr(
        StripeCheckoutService,
        "_stripe",
        staticmethod(unexpected_provider_contact),
    )

    assert StripeCheckoutService.configured() is False
    with app.app_context():
        with pytest.raises(StripeCheckoutError, match="not configured"):
            StripeCheckoutService.create_session(USER_ID, 50)
        assert CreditCheckoutIntent.query.count() == 0
    assert provider_calls == []


@pytest.mark.parametrize(
    "public_base_url",
    (
        "https://changepreneurship.com",
        "https://xn--p1ai.example",
        "https://changepreneurship.xn--p1ai",
        "https://example.xn--fa-hia",
        "https://example.xn--strae-oqa",
    ),
)
def test_checkout_accepts_canonical_public_dns_origin(
    monkeypatch,
    public_base_url,
):
    _configure_checkout(monkeypatch)
    monkeypatch.setenv("PUBLIC_BASE_URL", public_base_url)

    assert StripeCheckoutService.configured() is True


@pytest.mark.parametrize(
    "webhook_secret",
    (" whsec_valid", "whsec_valid "),
)
def test_webhook_verification_rejects_padded_secret_before_sdk_contact(
    monkeypatch,
    webhook_secret,
):
    sdk_calls = []
    fake_stripe = SimpleNamespace(
        Webhook=SimpleNamespace(
            construct_event=lambda *_args: sdk_calls.append(True),
        ),
    )
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", webhook_secret)
    monkeypatch.setattr(
        StripeCheckoutService,
        "_stripe",
        staticmethod(lambda: fake_stripe),
    )

    with pytest.raises(
        StripeCheckoutError,
        match="verification is not configured",
    ):
        StripeCheckoutService.construct_event(b"{}", "signature")

    assert sdk_calls == []


def _install_fake_stripe(monkeypatch, create):
    clients = []

    class FakeStripeClient:
        def __init__(self, api_key, *, stripe_version):
            assert stripe_version == "2026-02-25.clover"
            self.api_key = api_key
            clients.append(self)

            def create_session(params=None, options=None):
                kwargs = dict(params or {})
                kwargs["idempotency_key"] = (options or {}).get(
                    "idempotency_key"
                )
                return create(**kwargs)

            self.v1 = SimpleNamespace(
                checkout=SimpleNamespace(
                    sessions=SimpleNamespace(create=create_session),
                ),
            )

    fake_stripe = SimpleNamespace(StripeClient=FakeStripeClient)
    monkeypatch.setattr(
        StripeCheckoutService,
        "_stripe",
        staticmethod(lambda: fake_stripe),
    )
    fake_stripe.clients = clients
    return fake_stripe


def _create_checkout(app, monkeypatch, *, credits=100, session_id="cs_1", legacy=False):
    captured = {}

    def create(**kwargs):
        captured.update(kwargs)
        return {
            "id": session_id,
            "url": f"https://checkout.stripe.test/{session_id}",
        }

    _configure_checkout(monkeypatch)
    _install_fake_stripe(monkeypatch, create)
    with app.app_context():
        checkout = StripeCheckoutService.create_session(
            USER_ID,
            credits,
        )
        intent = CreditCheckoutIntent.query.one()
        if legacy:
            # Explicit fixture for a checkout created before cent-exact billing.
            # Do not change the service's default for any other test.
            intent.reversal_calculation_version = 'legacy_whole_credit'
            db.session.commit()
        intent_data = {
            "checkout_key": intent.checkout_key,
            "user_id": intent.user_id,
            "credits": intent.credits,
            "amount_cents": intent.amount_cents,
            "currency": intent.currency,
            "provider_session_id": intent.provider_session_id,
            "provider_livemode": intent.provider_livemode,
            "status": intent.status,
        }
    return checkout, intent_data, captured


def test_checkout_uses_per_client_stripe_secret_without_global_sdk_mutation(
    app,
    monkeypatch,
):
    _add_user(app)
    _configure_checkout(monkeypatch)

    def create(**_kwargs):
        return {
            "id": "cs_per_client",
            "url": "https://checkout.stripe.test/cs_per_client",
        }

    fake_stripe = _install_fake_stripe(monkeypatch, create)
    with app.app_context():
        StripeCheckoutService.create_session(USER_ID, 100)

    assert not hasattr(fake_stripe, "api_key")
    assert len(fake_stripe.clients) == 1
    assert fake_stripe.clients[0].api_key == "sk_test_valid"


def _paid_event(intent, *, session_id=None):
    payment_intent_id = intent.get("provider_payment_intent_id") or (
        f"pi_{intent['checkout_key'][:24]}"
    )
    charge_id = intent.get("provider_charge_id") or (
        f"ch_{intent['checkout_key'][:24]}"
    )
    metadata = {
        "kind": "venture_credit_replenishment",
        "checkout_intent_id": intent["checkout_key"],
        "credits": str(intent["credits"]),
    }
    return {
        "id": "evt_paid_1",
        "type": "checkout.session.completed",
        "created": 1_700_000_000,
        "livemode": False,
        "data": {"object": {
            "id": session_id or intent["provider_session_id"],
            "client_reference_id": intent["checkout_key"],
            "payment_status": "paid",
            "mode": "payment",
            "currency": intent["currency"],
            "amount_total": intent["amount_cents"],
            "payment_intent": {
                "id": payment_intent_id,
                "metadata": metadata,
                "latest_charge": charge_id,
            },
            "metadata": metadata,
        }},
    }


def _expired_event(intent):
    event = _paid_event(intent)
    event["id"] = "evt_expired_1"
    event["type"] = "checkout.session.expired"
    event["data"]["object"]["payment_status"] = "unpaid"
    return event


def _async_failed_event(intent):
    event = _paid_event(intent)
    event["id"] = "evt_async_failed_1"
    event["type"] = "checkout.session.async_payment_failed"
    event["data"]["object"]["payment_status"] = "unpaid"
    return event


def _purchase_identity(intent):
    return {
        "payment_intent": (
            intent.get("provider_payment_intent_id")
            or f"pi_{intent['checkout_key'][:24]}"
        ),
        "charge": (
            intent.get("provider_charge_id")
            or f"ch_{intent['checkout_key'][:24]}"
        ),
        "metadata": {
            "kind": "venture_credit_replenishment",
            "checkout_intent_id": intent["checkout_key"],
            "credits": str(intent["credits"]),
        },
    }


def _refund_event(
    intent,
    *,
    event_id,
    refund_id="re_1",
    status="pending",
    amount=250,
    created=1_700_000_100,
    include_metadata=True,
):
    identity = _purchase_identity(intent)
    return {
        "id": event_id,
        "type": "refund.updated",
        "created": created,
        "livemode": False,
        "data": {"object": {
            "id": refund_id,
            "status": status,
            "amount": amount,
            "currency": intent["currency"],
            "payment_intent": identity["payment_intent"],
            "charge": identity["charge"],
            "metadata": identity["metadata"] if include_metadata else {},
        }},
    }


def _dispute_event(
    intent,
    *,
    event_id,
    event_type,
    dispute_id="du_1",
    status="warning_needs_response",
    amount=1000,
    created=1_700_000_100,
    balance_transactions=None,
):
    identity = _purchase_identity(intent)
    dispute = {
        "id": dispute_id,
        "status": status,
        "amount": amount,
        "currency": intent["currency"],
        "payment_intent": identity["payment_intent"],
        "charge": identity["charge"],
        "metadata": identity["metadata"],
    }
    if balance_transactions is not None:
        dispute["balance_transactions"] = balance_transactions
    return {
        "id": event_id,
        "type": event_type,
        "created": created,
        "livemode": False,
        "data": {"object": dispute},
    }


def _post_event(client, monkeypatch, event):
    monkeypatch.setattr(
        StripeCheckoutService,
        "construct_event",
        lambda *_args: event,
    )
    return client.post(
        "/api/v1/billing/stripe/webhook",
        data=b"{}",
        headers={"Stripe-Signature": "test"},
    )


def _post_delete(client, monkeypatch):
    monkeypatch.setattr(
        "src.routes.privacy.verify_session_token",
        _verified_user,
    )
    return client.post(
        "/api/v1/privacy/delete-account",
        json={
            "confirm": "DELETE MY ACCOUNT",
            "deletion_operation_id": str(uuid4()),
        },
    )


def test_checkout_persists_before_hosted_one_time_session(app, monkeypatch):
    _add_user(app)

    checkout, intent, captured = _create_checkout(
        app,
        monkeypatch,
        credits=100,
        session_id="cs_test_123",
    )

    assert checkout["amount_eur"] == 10.0
    assert captured["mode"] == "payment"
    assert captured["customer_email"] == USER_EMAIL
    assert "payment_method_types" not in captured
    assert captured["metadata"]["kind"] == "venture_credit_replenishment"
    assert (
        captured["metadata"]["checkout_intent_id"]
        == intent["checkout_key"]
    )
    assert captured["client_reference_id"] == intent["checkout_key"]
    assert captured["payment_intent_data"]["metadata"] == (
        captured["metadata"]
    )
    assert "user_id" not in captured["metadata"]
    assert captured["idempotency_key"] == (
        f"venture-credit-checkout:{intent['checkout_key']}"
    )
    assert captured["success_url"] == (
        "https://changepreneurship.example/billing?checkout=success"
        "&session_id={CHECKOUT_SESSION_ID}"
    )
    assert captured["cancel_url"] == (
        "https://changepreneurship.example/billing?checkout=cancelled"
    )
    assert isinstance(captured["expires_at"], int)
    assert intent["status"] == CHECKOUT_STATUS_OPEN
    assert intent["provider_session_id"] == "cs_test_123"


def test_checkout_urls_preserve_valid_explicit_origin_port(app, monkeypatch):
    _add_user(app)
    _configure_checkout(monkeypatch)
    monkeypatch.setenv(
        "PUBLIC_BASE_URL",
        "https://changepreneurship.example:8443",
    )
    captured = {}

    def create(**kwargs):
        captured.update(kwargs)
        return {
            "id": "cs_explicit_port",
            "url": "https://checkout.stripe.test/cs_explicit_port",
        }

    _install_fake_stripe(monkeypatch, create)
    assert StripeCheckoutService.configured() is True
    with app.app_context():
        StripeCheckoutService.create_session(USER_ID, 100)

    assert captured["success_url"] == (
        "https://changepreneurship.example:8443/billing?checkout=success"
        "&session_id={CHECKOUT_SESSION_ID}"
    )
    assert captured["cancel_url"] == (
        "https://changepreneurship.example:8443/billing?checkout=cancelled"
    )


def test_deleted_owner_is_rejected_before_reservation_or_provider_contact(
    app,
    monkeypatch,
):
    _add_user(app)
    _configure_checkout(monkeypatch)
    provider_calls = []
    _install_fake_stripe(
        monkeypatch,
        lambda **_kwargs: provider_calls.append(True),
    )

    with app.app_context():
        user = db.session.get(User, USER_ID)
        user.password_hash = "DELETED"
        db.session.commit()

        with pytest.raises(
            StripeCheckoutError,
            match="owner is no longer active",
        ):
            StripeCheckoutService.create_session(USER_ID, 100)

        assert CreditCheckoutIntent.query.count() == 0
    assert provider_calls == []


def test_verified_payment_credits_once_even_when_a_webhook_retries(app):
    _add_user(app)
    with app.app_context():
        entry, created = credit_service.grant_paid_credits(
            USER_ID,
            100,
            10.0,
            "stripe",
            "cs_paid_123",
        )
        duplicate, duplicate_created = credit_service.grant_paid_credits(
            USER_ID,
            100,
            10.0,
            "stripe",
            "cs_paid_123",
        )

        assert created is True
        assert duplicate_created is False
        assert duplicate["id"] == entry["id"]
        assert entry["billed_credits"] == -100
        assert CreditLedgerEntry.query.filter_by(
            provider_reference="cs_paid_123"
        ).count() == 1


def test_provider_reference_duplicate_must_match_original_purchase(app):
    _add_user(app)
    _add_user(
        app,
        user_id=72,
        email="different-founder@example.test",
    )
    with app.app_context():
        credit_service.grant_paid_credits(
            USER_ID,
            100,
            10.0,
            "stripe",
            "cs_bound_purchase",
        )
        with pytest.raises(
            ValueError,
            match="does not match this credit purchase",
        ):
            credit_service.grant_paid_credits(
                72,
                100,
                10.0,
                "stripe",
                "cs_bound_purchase",
            )
        assert CreditAccount.query.filter_by(user_id=72).count() == 0


def test_paid_but_delayed_webhook_blocks_delete_then_credits_once(
    app,
    client,
    monkeypatch,
):
    _add_user(app)
    _checkout, intent, _captured = _create_checkout(app, monkeypatch)

    blocked = _post_delete(client, monkeypatch)
    assert blocked.status_code == 409
    assert blocked.json["code"] == "pending_credit_checkout"

    completed = _post_event(client, monkeypatch, _paid_event(intent))
    assert completed.status_code == 200
    assert completed.json == {"received": True, "credited": True}
    with app.app_context():
        account = CreditAccount.query.filter_by(user_id=USER_ID).one()
        assert account.balance == 115
        assert CreditCheckoutIntent.query.one().status == (
            CHECKOUT_STATUS_CREDITED
        )
        assert CreditLedgerEntry.query.count() == 1

    deleted = _post_delete(client, monkeypatch)
    assert deleted.status_code == 200
    assert deleted.json["is_complete"] is True
    assert deleted.json["counts"]["credit_checkout_intents_retained"] == 1
    with app.app_context():
        assert db.session.get(User, USER_ID).password_hash == "DELETED"
        assert CreditAccount.query.count() == 0
        assert CreditLedgerEntry.query.count() == 0
        retained_intent = CreditCheckoutIntent.query.one()
        assert retained_intent.status == CHECKOUT_STATUS_CREDITED
        assert retained_intent.user_id is None

    duplicate = _post_event(client, monkeypatch, _paid_event(intent))
    assert duplicate.status_code == 200
    assert duplicate.json == {"received": True, "duplicate": True}

    reversed_after_erasure = _post_event(
        client,
        monkeypatch,
        _refund_event(
            intent,
            event_id="evt_refund_after_erasure",
            refund_id="re_after_erasure",
            status="succeeded",
            amount=intent["amount_cents"],
        ),
    )
    assert reversed_after_erasure.status_code == 200
    assert reversed_after_erasure.json["reversed_credits"] == 100
    with app.app_context():
        retained_intent = CreditCheckoutIntent.query.one()
        retained_adjustment = CreditPurchaseAdjustment.query.one()
        assert retained_intent.status == CHECKOUT_STATUS_REVERSED
        assert retained_intent.reconciliation_required is False
        assert retained_adjustment.user_id is None
        assert CreditAccount.query.count() == 0
        assert CreditLedgerEntry.query.count() == 0


def test_unpaid_completion_cannot_downgrade_async_payment_success(
    app,
    client,
    monkeypatch,
):
    _add_user(app)
    _checkout, intent, _captured = _create_checkout(app, monkeypatch)
    async_paid = _paid_event(intent)
    async_paid["type"] = "checkout.session.async_payment_succeeded"

    credited = _post_event(client, monkeypatch, async_paid)
    assert credited.status_code == 200
    assert credited.json == {"received": True, "credited": True}

    older_unpaid = _paid_event(intent)
    older_unpaid["id"] = "evt_older_unpaid_after_credit"
    older_unpaid["data"]["object"]["payment_status"] = "unpaid"
    duplicate = _post_event(client, monkeypatch, older_unpaid)
    assert duplicate.status_code == 200
    assert duplicate.json == {"received": True, "credited": False}
    with app.app_context():
        assert CreditCheckoutIntent.query.one().status == (
            CHECKOUT_STATUS_CREDITED
        )
        assert CreditLedgerEntry.query.count() == 1


def test_async_payment_failure_is_idempotent_and_later_success_wins(
    app,
    client,
    monkeypatch,
):
    _add_user(app)
    _checkout, intent, _captured = _create_checkout(app, monkeypatch)

    failed = _post_event(
        client,
        monkeypatch,
        _async_failed_event(intent),
    )
    duplicate_failed = _post_event(
        client,
        monkeypatch,
        _async_failed_event(intent),
    )
    assert failed.status_code == 200
    assert failed.json == {"received": True, "failed": True}
    assert duplicate_failed.status_code == 200
    assert duplicate_failed.json == {"received": True, "duplicate": True}
    stale_expiration = _post_event(
        client,
        monkeypatch,
        _expired_event(intent),
    )
    assert stale_expiration.status_code == 200
    assert stale_expiration.json == {
        "received": True,
        "expired": False,
    }
    with app.app_context():
        assert CreditCheckoutIntent.query.one().status == (
            CHECKOUT_STATUS_FAILED
        )
        assert CreditLedgerEntry.query.count() == 0

    async_paid = _paid_event(intent)
    async_paid["type"] = "checkout.session.async_payment_succeeded"
    credited = _post_event(client, monkeypatch, async_paid)
    stale_failure = _post_event(
        client,
        monkeypatch,
        {
            **_async_failed_event(intent),
            "id": "evt_async_failed_after_credit",
        },
    )

    assert credited.status_code == 200
    assert credited.json == {"received": True, "credited": True}
    assert stale_failure.status_code == 200
    assert stale_failure.json == {"received": True, "failed": False}
    with app.app_context():
        assert CreditCheckoutIntent.query.one().status == (
            CHECKOUT_STATUS_CREDITED
        )
        assert CreditLedgerEntry.query.count() == 1


def test_expired_then_deleted_then_late_paid_event_records_liability(
    app,
    client,
    monkeypatch,
):
    _add_user(app)
    _checkout, intent, _captured = _create_checkout(app, monkeypatch)

    expired = _post_event(client, monkeypatch, _expired_event(intent))
    duplicate_expired = _post_event(
        client,
        monkeypatch,
        _expired_event(intent),
    )
    assert expired.status_code == 200
    assert expired.json == {"received": True, "expired": True}
    assert duplicate_expired.status_code == 200
    assert duplicate_expired.json == {"received": True, "duplicate": True}
    with app.app_context():
        assert CreditCheckoutIntent.query.one().status == (
            CHECKOUT_STATUS_EXPIRED
        )

    deleted = _post_delete(client, monkeypatch)
    assert deleted.status_code == 200

    late_paid = _post_event(client, monkeypatch, _paid_event(intent))
    assert late_paid.status_code == 200
    assert late_paid.json == {
        "received": True,
        "credited": False,
        "reconciliation_required": True,
    }
    duplicate_paid = _post_event(client, monkeypatch, _paid_event(intent))
    assert duplicate_paid.status_code == 200
    assert duplicate_paid.json == {"received": True, "duplicate": True}
    older_unpaid = _paid_event(intent)
    older_unpaid["id"] = "evt_unpaid_after_liability"
    older_unpaid["data"]["object"]["payment_status"] = "unpaid"
    unpaid_after_liability = _post_event(
        client,
        monkeypatch,
        older_unpaid,
    )
    assert unpaid_after_liability.status_code == 200
    assert unpaid_after_liability.json == late_paid.json
    with app.app_context():
        user = db.session.get(User, USER_ID)
        checkout = CreditCheckoutIntent.query.one()
        assert user.password_hash == "DELETED"
        assert checkout.status == CHECKOUT_STATUS_RECONCILIATION_REQUIRED
        assert CreditAccount.query.count() == 0
        assert CreditLedgerEntry.query.count() == 0

        checkout.credits += 1
        with pytest.raises(
            ValueError,
            match="deleted accounts cannot receive new data",
        ):
            db.session.commit()
        db.session.rollback()


def test_provider_failure_keeps_blocking_intent_for_signed_recovery(
    app,
    client,
    monkeypatch,
):
    _add_user(app)
    _configure_checkout(monkeypatch)

    def fail_after_possible_acceptance(**_kwargs):
        raise TimeoutError("response was lost")

    _install_fake_stripe(monkeypatch, fail_after_possible_acceptance)
    with app.app_context():
        with pytest.raises(
            StripeCheckoutError,
            match="outcome is not yet known",
        ):
            StripeCheckoutService.create_session(
                USER_ID,
                100,
            )
        intent = CreditCheckoutIntent.query.one()
        assert intent.status == CHECKOUT_STATUS_CREATING
        assert intent.provider_session_id is None
        intent_data = {
            "checkout_key": intent.checkout_key,
            "user_id": intent.user_id,
            "credits": intent.credits,
            "amount_cents": intent.amount_cents,
            "currency": intent.currency,
            "provider_session_id": "cs_outcome_was_lost",
        }

    blocked = _post_delete(client, monkeypatch)
    assert blocked.status_code == 409
    assert blocked.json["code"] == "pending_credit_checkout"

    with app.app_context():
        intent = CreditCheckoutIntent.query.one()
        intent.expires_at = datetime.utcnow() - timedelta(seconds=1)
        db.session.commit()
    deleted = _post_delete(client, monkeypatch)
    assert deleted.status_code == 200

    late_paid = _post_event(
        client,
        monkeypatch,
        _paid_event(
            intent_data,
            session_id="cs_outcome_was_lost",
        ),
    )
    assert late_paid.status_code == 200
    assert late_paid.json["reconciliation_required"] is True


def test_ambiguous_provider_failure_same_amount_retry_recovers_same_session(
    app,
    monkeypatch,
):
    _add_user(app)
    _configure_checkout(monkeypatch)
    provider_calls = []

    def create_after_ambiguous_failure(**kwargs):
        provider_calls.append(kwargs)
        if len(provider_calls) == 1:
            raise TimeoutError("response was lost")
        return {
            "id": "cs_recovered_with_same_key",
            "url": "https://checkout.test/recovered-with-same-key",
        }

    _install_fake_stripe(monkeypatch, create_after_ambiguous_failure)
    with app.app_context():
        with pytest.raises(
            StripeCheckoutError,
            match="outcome is not yet known",
        ):
            StripeCheckoutService.create_session(USER_ID, 100)

        original = CreditCheckoutIntent.query.one()
        original_key = original.checkout_key
        assert original.status == CHECKOUT_STATUS_CREATING

        recovered = StripeCheckoutService.create_session(USER_ID, 100)

        retained = CreditCheckoutIntent.query.one()
        assert recovered["id"] == "cs_recovered_with_same_key"
        assert retained.checkout_key == original_key
        assert retained.provider_session_id == "cs_recovered_with_same_key"
        assert retained.status == CHECKOUT_STATUS_OPEN
    assert len(provider_calls) == 2
    assert provider_calls[0] == provider_calls[1]
    assert provider_calls[0]["idempotency_key"] == (
        f"venture-credit-checkout:{original_key}"
    )


def test_ambiguous_provider_failure_different_amount_retry_is_conflict(
    app,
    monkeypatch,
):
    _add_user(app)
    _configure_checkout(monkeypatch)
    provider_calls = []

    def fail_after_possible_acceptance(**kwargs):
        provider_calls.append(kwargs)
        raise TimeoutError("response was lost")

    _install_fake_stripe(monkeypatch, fail_after_possible_acceptance)
    with app.app_context():
        with pytest.raises(
            StripeCheckoutError,
            match="outcome is not yet known",
        ):
            StripeCheckoutService.create_session(USER_ID, 100)
        original_key = CreditCheckoutIntent.query.one().checkout_key

        with pytest.raises(
            StripeCheckoutConflictError,
            match="already in progress",
        ):
            StripeCheckoutService.create_session(USER_ID, 150)

        retained = CreditCheckoutIntent.query.one()
        assert retained.checkout_key == original_key
        assert retained.status == CHECKOUT_STATUS_CREATING
    assert len(provider_calls) == 1


def test_retry_rejection_does_not_erase_prior_ambiguous_obligation(
    app,
    monkeypatch,
):
    _add_user(app)
    _configure_checkout(monkeypatch)
    provider_calls = []

    class AuthenticationError(Exception):
        pass

    def fail_each_attempt(**kwargs):
        provider_calls.append(kwargs)
        if len(provider_calls) == 1:
            raise TimeoutError("response was lost")
        raise AuthenticationError("retry was rejected")

    _install_fake_stripe(monkeypatch, fail_each_attempt)
    with app.app_context():
        with pytest.raises(StripeCheckoutError):
            StripeCheckoutService.create_session(USER_ID, 100)
        original_key = CreditCheckoutIntent.query.one().checkout_key

        with pytest.raises(StripeCheckoutError):
            StripeCheckoutService.create_session(USER_ID, 100)

        retained = CreditCheckoutIntent.query.one()
        assert retained.checkout_key == original_key
        assert retained.status == CHECKOUT_STATUS_CREATING
        assert retained.resolved_at is None
    assert len(provider_calls) == 2
    assert provider_calls[0] == provider_calls[1]


def test_retry_revalidates_intent_after_reservation_lock_is_released(
    app,
    monkeypatch,
):
    _add_user(app)
    _configure_checkout(monkeypatch)
    provider_calls = []
    _install_fake_stripe(
        monkeypatch,
        lambda **kwargs: provider_calls.append(kwargs),
    )

    with app.app_context():
        intent = CreditCheckoutIntent(
            checkout_key=uuid4().hex,
            user_id=USER_ID,
            credits=100,
            amount_cents=StripeCheckoutService.price_cents(100),
            currency=StripeCheckoutService.CURRENCY,
            provider_livemode=False,
            expires_at=datetime.utcnow() + timedelta(minutes=30),
        )
        db.session.add(intent)
        db.session.commit()
        checkout_key = intent.checkout_key
        original_commit = db.session.commit
        reservation_commits = 0

        def resolve_between_owner_lock_transactions():
            nonlocal reservation_commits
            original_commit()
            reservation_commits += 1
            if reservation_commits == 1:
                transitioned = CreditCheckoutIntent.query.filter_by(
                    checkout_key=checkout_key
                ).one()
                transitioned.status = CHECKOUT_STATUS_OPEN
                transitioned.provider_session_id = "cs_resolved_in_lock_gap"
                original_commit()

        monkeypatch.setattr(
            db.session,
            "commit",
            resolve_between_owner_lock_transactions,
        )

        with pytest.raises(
            StripeCheckoutConflictError,
            match="already in progress",
        ):
            StripeCheckoutService.create_session(USER_ID, 100)

        retained = CreditCheckoutIntent.query.one()
        assert retained.checkout_key == checkout_key
        assert retained.status == CHECKOUT_STATUS_OPEN
        assert retained.provider_session_id == "cs_resolved_in_lock_gap"
    assert provider_calls == []


@pytest.mark.parametrize("retry_credits", (100, 150))
def test_open_checkout_retry_conflicts_without_second_session(
    app,
    monkeypatch,
    retry_credits,
):
    _add_user(app)
    _configure_checkout(monkeypatch)
    provider_calls = []

    def create(**kwargs):
        provider_calls.append(kwargs)
        return {
            "id": "cs_only_active_session",
            "url": "https://checkout.test/only-active-session",
        }

    _install_fake_stripe(monkeypatch, create)
    with app.app_context():
        first = StripeCheckoutService.create_session(USER_ID, 100)
        original = CreditCheckoutIntent.query.one()
        original_key = original.checkout_key
        assert first["id"] == "cs_only_active_session"
        assert original.status == CHECKOUT_STATUS_OPEN

        with pytest.raises(
            StripeCheckoutConflictError,
            match="already in progress",
        ):
            StripeCheckoutService.create_session(USER_ID, retry_credits)

        retained = CreditCheckoutIntent.query.one()
        assert retained.checkout_key == original_key
        assert retained.status == CHECKOUT_STATUS_OPEN
    assert len(provider_calls) == 1


def test_multiple_preexisting_active_checkouts_fail_closed_without_provider(
    app,
    monkeypatch,
):
    _add_user(app)
    _configure_checkout(monkeypatch)
    provider_calls = []
    _install_fake_stripe(
        monkeypatch,
        lambda **kwargs: provider_calls.append(kwargs),
    )

    with app.app_context():
        for status, credits in (
            (CHECKOUT_STATUS_CREATING, 50),
            (CHECKOUT_STATUS_OPEN, 75),
        ):
            db.session.add(CreditCheckoutIntent(
                checkout_key=uuid4().hex,
                user_id=USER_ID,
                credits=credits,
                amount_cents=StripeCheckoutService.price_cents(credits),
                currency=StripeCheckoutService.CURRENCY,
                status=status,
                provider_livemode=False,
                expires_at=datetime.utcnow() + timedelta(minutes=30),
            ))
        db.session.commit()

        with pytest.raises(
            StripeCheckoutConflictError,
            match="already in progress",
        ):
            StripeCheckoutService.create_session(USER_ID, 100)

        assert CreditCheckoutIntent.query.count() == 2
        assert {
            intent.status for intent in CreditCheckoutIntent.query.all()
        } == {CHECKOUT_STATUS_CREATING, CHECKOUT_STATUS_OPEN}
    assert provider_calls == []


def test_reconciliation_required_checkout_blocks_new_provider_session(
    app,
    monkeypatch,
):
    _add_user(app)
    _configure_checkout(monkeypatch)
    provider_calls = []
    _install_fake_stripe(
        monkeypatch,
        lambda **kwargs: provider_calls.append(kwargs),
    )

    with app.app_context():
        db.session.add(CreditCheckoutIntent(
            checkout_key=uuid4().hex,
            user_id=USER_ID,
            credits=100,
            amount_cents=StripeCheckoutService.price_cents(100),
            currency=StripeCheckoutService.CURRENCY,
            status=CHECKOUT_STATUS_RECONCILIATION_REQUIRED,
            provider_livemode=False,
            reconciliation_required=True,
            expires_at=datetime.utcnow() - timedelta(minutes=30),
        ))
        db.session.commit()

        with pytest.raises(
            StripeCheckoutConflictError,
            match="already in progress",
        ):
            StripeCheckoutService.create_session(USER_ID, 100)

        retained = CreditCheckoutIntent.query.one()
        assert retained.status == CHECKOUT_STATUS_RECONCILIATION_REQUIRED
        assert retained.reconciliation_required is True
    assert provider_calls == []


def test_stale_ambiguous_checkout_expires_before_new_session_and_recovers_late(
    app,
    monkeypatch,
):
    _add_user(app)
    _configure_checkout(monkeypatch)
    provider_calls = []

    def create(**kwargs):
        provider_calls.append(kwargs)
        return {
            "id": "cs_new_after_expiry",
            "url": "https://checkout.test/new-after-expiry",
        }

    _install_fake_stripe(monkeypatch, create)
    with app.app_context():
        stale = CreditCheckoutIntent(
            checkout_key=uuid4().hex,
            user_id=USER_ID,
            credits=100,
            amount_cents=StripeCheckoutService.price_cents(100),
            currency=StripeCheckoutService.CURRENCY,
            provider_livemode=False,
            expires_at=datetime.utcnow() - timedelta(seconds=1),
        )
        db.session.add(stale)
        db.session.commit()
        stale_key = stale.checkout_key

        created = StripeCheckoutService.create_session(USER_ID, 150)
        assert created["id"] == "cs_new_after_expiry"
        stale = CreditCheckoutIntent.query.filter_by(
            checkout_key=stale_key
        ).one()
        current = CreditCheckoutIntent.query.filter_by(
            provider_session_id="cs_new_after_expiry"
        ).one()
        assert stale.status == CHECKOUT_STATUS_EXPIRED
        assert current.status == CHECKOUT_STATUS_OPEN

        late_result = StripeCheckoutService.reconcile_event(_paid_event({
            "checkout_key": stale.checkout_key,
            "user_id": stale.user_id,
            "credits": stale.credits,
            "amount_cents": stale.amount_cents,
            "currency": stale.currency,
            "provider_session_id": "cs_old_arrived_late",
        }, session_id="cs_old_arrived_late"))
        assert late_result == {"received": True, "credited": True}
        assert stale.status == CHECKOUT_STATUS_CREDITED
        assert current.status == CHECKOUT_STATUS_OPEN
        assert CreditLedgerEntry.query.count() == 1
    assert len(provider_calls) == 1


def test_checkout_route_returns_stable_conflict_without_internal_detail(
    client,
    monkeypatch,
):
    monkeypatch.setattr(
        "src.routes.billing.verify_session_token",
        _verified_user,
    )

    def conflict(_cls, _user_id, _credits):
        raise StripeCheckoutConflictError("private active intent detail")

    monkeypatch.setattr(
        StripeCheckoutService,
        "create_session",
        classmethod(conflict),
    )
    response = client.post(
        "/api/v1/billing/credit-checkout",
        json={"credits": 100},
    )

    assert response.status_code == 409
    assert response.get_json() == {
        "error": "A credit checkout is already in progress",
        "error_code": "CREDIT_CHECKOUT_CONFLICT",
        "success": False,
    }
    assert "private active intent detail" not in response.get_data(as_text=True)


def test_definitive_provider_rejection_fails_intent_and_allows_delete(
    app,
    client,
    monkeypatch,
):
    _add_user(app)
    _configure_checkout(monkeypatch)

    class AuthenticationError(Exception):
        pass

    def reject_before_creation(**_kwargs):
        raise AuthenticationError("request was not accepted")

    _install_fake_stripe(monkeypatch, reject_before_creation)
    with app.app_context():
        with pytest.raises(StripeCheckoutError):
            StripeCheckoutService.create_session(
                USER_ID,
                100,
            )
        assert CreditCheckoutIntent.query.one().status == (
            CHECKOUT_STATUS_FAILED
        )

    deleted = _post_delete(client, monkeypatch)
    assert deleted.status_code == 200


def test_checkout_expiring_before_provider_contact_never_calls_stripe(
    app,
    monkeypatch,
):
    _add_user(app)
    _configure_checkout(monkeypatch)
    monkeypatch.setattr(
        StripeCheckoutService,
        "SESSION_LIFETIME",
        timedelta(seconds=-1),
    )

    provider_calls = []

    def create(**kwargs):
        provider_calls.append(kwargs)
        return {
            "id": "cs_must_not_be_created",
            "url": "https://checkout.test/must-not-be-created",
        }

    _install_fake_stripe(monkeypatch, create)
    with app.app_context():
        with pytest.raises(
            StripeCheckoutConflictError,
            match="already in progress",
        ):
            StripeCheckoutService.create_session(
                USER_ID,
                100,
            )
        assert db.session.get(User, USER_ID).password_hash == "hashed"
        intent = CreditCheckoutIntent.query.one()
        assert intent.provider_session_id is None
        assert intent.status == CHECKOUT_STATUS_CREATING
        assert CreditAccount.query.count() == 0
        assert CreditLedgerEntry.query.count() == 0
    assert provider_calls == []


def test_local_reservation_failure_never_calls_stripe(
    app,
    monkeypatch,
):
    _add_user(app)
    _configure_checkout(monkeypatch)
    provider_calls = []

    def create(**_kwargs):
        provider_calls.append(True)
        return {"id": "cs_never", "url": "https://checkout.test/never"}

    _install_fake_stripe(monkeypatch, create)
    with app.app_context():
        original_commit = db.session.commit

        def fail_reservation():
            raise RuntimeError("database unavailable")

        monkeypatch.setattr(db.session, "commit", fail_reservation)
        with pytest.raises(
            StripeCheckoutError,
            match="durable checkout",
        ):
            StripeCheckoutService.create_session(
                USER_ID,
                100,
            )
        monkeypatch.setattr(db.session, "commit", original_commit)
        assert CreditCheckoutIntent.query.count() == 0
    assert provider_calls == []


def test_provider_created_before_binding_failure_reconciles_from_metadata(
    app,
    monkeypatch,
):
    _add_user(app)
    _configure_checkout(monkeypatch)
    captured = {}

    def create(**kwargs):
        captured.update(kwargs)
        return {
            "id": "cs_binding_lost",
            "url": "https://checkout.test/binding-lost",
        }

    _install_fake_stripe(monkeypatch, create)
    with app.app_context():
        original_commit = db.session.commit
        commits = 0

        def fail_second_commit():
            nonlocal commits
            commits += 1
            if commits == 2:
                raise RuntimeError("binding commit failed")
            return original_commit()

        monkeypatch.setattr(db.session, "commit", fail_second_commit)
        with pytest.raises(
            StripeCheckoutError,
            match="awaiting reconciliation",
        ):
            StripeCheckoutService.create_session(
                USER_ID,
                100,
            )
        monkeypatch.setattr(db.session, "commit", original_commit)
        intent = CreditCheckoutIntent.query.one()
        assert intent.status == CHECKOUT_STATUS_CREATING
        assert intent.provider_session_id is None
        event_intent = {
            "checkout_key": intent.checkout_key,
            "user_id": intent.user_id,
            "credits": intent.credits,
            "amount_cents": intent.amount_cents,
            "currency": intent.currency,
            "provider_session_id": "cs_binding_lost",
        }

        result = StripeCheckoutService.reconcile_event(
            _paid_event(
                event_intent,
                session_id="cs_binding_lost",
            )
        )
        assert result == {"received": True, "credited": True}
        assert CreditCheckoutIntent.query.one().status == (
            CHECKOUT_STATUS_CREDITED
        )
        assert CreditLedgerEntry.query.count() == 1
    assert captured["metadata"]["checkout_intent_id"] == (
        event_intent["checkout_key"]
    )


def test_reconciliation_commit_failure_is_retryable_and_atomic(
    app,
    client,
    monkeypatch,
):
    _add_user(app)
    _checkout, intent, _captured = _create_checkout(app, monkeypatch)
    event = _paid_event(intent)
    monkeypatch.setattr(
        StripeCheckoutService,
        "construct_event",
        lambda *_args: event,
    )

    with app.app_context():
        original_commit = db.session.commit
        attempts = 0

        def fail_once():
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise RuntimeError("commit unavailable")
            return original_commit()

        monkeypatch.setattr(db.session, "commit", fail_once)
        failed = client.post(
            "/api/v1/billing/stripe/webhook",
            data=b"{}",
            headers={"Stripe-Signature": "test"},
        )
        assert failed.status_code == 500
        assert failed.json["error_code"] == (
            "STRIPE_RECONCILIATION_PENDING"
        )
        assert CreditLedgerEntry.query.count() == 0
        assert CreditCheckoutIntent.query.one().status == (
            CHECKOUT_STATUS_OPEN
        )

        retried = client.post(
            "/api/v1/billing/stripe/webhook",
            data=b"{}",
            headers={"Stripe-Signature": "test"},
        )
        assert retried.status_code == 200
        assert retried.json == {"received": True, "credited": True}
        assert CreditLedgerEntry.query.count() == 1


def test_signed_mismatched_completion_is_retryable_not_terminal(
    app,
    client,
    monkeypatch,
):
    _add_user(app)
    _checkout, intent, _captured = _create_checkout(app, monkeypatch)
    mismatched = _paid_event(intent)
    mismatched["data"]["object"]["amount_total"] += 1

    response = _post_event(client, monkeypatch, mismatched)

    assert response.status_code == 500
    assert response.json["error_code"] == "STRIPE_RECONCILIATION_PENDING"
    with app.app_context():
        assert CreditLedgerEntry.query.count() == 0
        assert CreditCheckoutIntent.query.one().status == (
            CHECKOUT_STATUS_OPEN
        )


@pytest.mark.parametrize("bad_livemode", [None, True, 0])
def test_webhook_requires_a_strict_matching_boolean_livemode_before_mutation(
    app,
    client,
    monkeypatch,
    bad_livemode,
):
    _add_user(app)
    _checkout, intent, _captured = _create_checkout(app, monkeypatch)
    event = _paid_event(intent)
    if bad_livemode is None:
        event.pop("livemode")
    else:
        event["livemode"] = bad_livemode

    response = _post_event(client, monkeypatch, event)

    assert response.status_code == 500
    with app.app_context():
        assert StripeWebhookEvent.query.count() == 0
        assert CreditLedgerEntry.query.count() == 0
        checkout = CreditCheckoutIntent.query.one()
        assert checkout.status == CHECKOUT_STATUS_OPEN
        assert checkout.provider_payment_intent_id is None


def test_partial_refund_lifecycle_is_idempotent_and_success_is_permanent(
    app,
    client,
    monkeypatch,
):
    _add_user(app)
    _checkout, intent, _captured = _create_checkout(
        app,
        monkeypatch,
        credits=100,
    )
    assert _post_event(client, monkeypatch, _paid_event(intent)).status_code == 200

    pending = _refund_event(
        intent,
        event_id="evt_refund_pending",
        refund_id="re_partial",
        status="pending",
        amount=250,
        created=1_700_000_100,
    )
    pending_response = _post_event(client, monkeypatch, pending)
    duplicate_response = _post_event(client, monkeypatch, pending)
    succeeded_response = _post_event(
        client,
        monkeypatch,
        _refund_event(
            intent,
            event_id="evt_refund_succeeded",
            refund_id="re_partial",
            status="succeeded",
            amount=250,
            created=1_700_000_101,
        ),
    )
    stale_failure = _post_event(
        client,
        monkeypatch,
        _refund_event(
            intent,
            event_id="evt_refund_stale_failure",
            refund_id="re_partial",
            status="failed",
            amount=250,
            created=1_700_000_102,
        ),
    )

    assert pending_response.json["reversed_credits"] == 25
    assert duplicate_response.json == {"received": True, "duplicate": True}
    assert succeeded_response.json["reversed_credits"] == 25
    assert stale_failure.json["adjusted"] is False

    held_then_failed = _post_event(
        client,
        monkeypatch,
        _refund_event(
            intent,
            event_id="evt_second_refund_pending",
            refund_id="re_released",
            status="requires_action",
            amount=100,
            created=1_700_000_103,
        ),
    )
    released = _post_event(
        client,
        monkeypatch,
        _refund_event(
            intent,
            event_id="evt_second_refund_failed",
            refund_id="re_released",
            status="failed",
            amount=100,
            created=1_700_000_104,
        ),
    )
    assert held_then_failed.json["reversed_credits"] == 35
    assert released.json["reversed_credits"] == 25

    with app.app_context():
        account = CreditAccount.query.filter_by(user_id=USER_ID).one()
        entry = CreditLedgerEntry.query.one()
        checkout = CreditCheckoutIntent.query.one()
        assert account.balance == 90
        assert entry.reversed_credits == 25
        assert entry.to_dict()["net_credited_credits"] == 75
        assert checkout.status == CHECKOUT_STATUS_PARTIALLY_REVERSED
        assert StripeWebhookEvent.query.count() == 6
        assert OwnerAuditEvent.query.filter(
            OwnerAuditEvent.event_type.in_((
                "credit.purchase_credited",
                "credit.purchase_adjusted",
            ))
        ).count() >= 4


@pytest.mark.parametrize("refund_amount", range(1, 10))
def test_legacy_sub_credit_refund_never_over_revokes_or_deepens_liability(
    app,
    client,
    monkeypatch,
    refund_amount,
):
    _add_user(app)
    _checkout, intent, _captured = _create_checkout(
        app,
        monkeypatch,
        credits=100,
        legacy=True,
    )
    assert _post_event(client, monkeypatch, _paid_event(intent)).status_code == 200
    with app.app_context():
        allowed, _info = credit_service.charge(
            user_id=USER_ID,
            action_type="spent_all_available_credits",
            category="AI_REASONING",
            actual_cost_eur=4.6,
        )
        assert allowed is True
        assert CreditAccount.query.one().balance == 0

    response = _post_event(
        client,
        monkeypatch,
        _refund_event(
            intent,
            event_id=f"evt_sub_credit_refund_{refund_amount}",
            refund_id=f"re_sub_credit_{refund_amount}",
            status="succeeded",
            amount=refund_amount,
        ),
    )

    assert response.status_code == 200
    assert response.json["reversed_credits"] == 0
    assert response.json["net_credited_credits"] == 100
    with app.app_context():
        account = CreditAccount.query.one()
        purchase = CreditLedgerEntry.query.filter_by(
            action_type="credit_replenishment"
        ).one()
        checkout = CreditCheckoutIntent.query.one()
        assert account.balance == 0
        assert purchase.reversed_credits == 0
        assert purchase.reversed_amount_cents == refund_amount
        assert checkout.reversed_credits == 0
        assert checkout.reversed_amount_cents == refund_amount
        assert checkout.status == CHECKOUT_STATUS_PARTIALLY_REVERSED
        assert checkout.reconciliation_required is False


def test_legacy_cumulative_partial_refunds_revoke_only_at_full_credit_boundaries(
    app,
    client,
    monkeypatch,
):
    _add_user(app)
    _checkout, intent, _captured = _create_checkout(
        app,
        monkeypatch,
        credits=100,
        legacy=True,
    )
    assert _post_event(client, monkeypatch, _paid_event(intent)).status_code == 200

    checkpoints = (
        (9, 0, False, CHECKOUT_STATUS_PARTIALLY_REVERSED),
        (1, 1, False, CHECKOUT_STATUS_PARTIALLY_REVERSED),
        (9, 1, False, CHECKOUT_STATUS_PARTIALLY_REVERSED),
        (1, 2, False, CHECKOUT_STATUS_PARTIALLY_REVERSED),
    )
    cumulative_amount = 0
    for index, (
        refund_amount,
        expected_reversed,
        expected_reconciliation,
        expected_status,
    ) in enumerate(checkpoints, start=1):
        event = _refund_event(
            intent,
            event_id=f"evt_cumulative_refund_{index}",
            refund_id=f"re_cumulative_{index}",
            status="succeeded",
            amount=refund_amount,
            created=1_700_000_200 + index,
        )
        response = _post_event(client, monkeypatch, event)
        assert response.status_code == 200
        assert response.json["reversed_credits"] == expected_reversed
        assert response.json["net_credited_credits"] == 100 - expected_reversed
        cumulative_amount += refund_amount

        with app.app_context():
            account = CreditAccount.query.one()
            purchase = CreditLedgerEntry.query.filter_by(
                action_type="credit_replenishment"
            ).one()
            checkout = CreditCheckoutIntent.query.one()
            assert account.balance == 115 - expected_reversed
            assert purchase.reversed_credits == expected_reversed
            assert purchase.reversed_amount_cents == cumulative_amount
            assert checkout.reversed_credits == expected_reversed
            assert checkout.reversed_amount_cents == cumulative_amount
            assert checkout.reconciliation_required is expected_reconciliation
            assert checkout.status == expected_status

        duplicate = _post_event(client, monkeypatch, event)
        assert duplicate.json == {"received": True, "duplicate": True}
        with app.app_context():
            assert CreditAccount.query.one().balance == 115 - expected_reversed


def test_legacy_fractional_refund_hold_release_remains_nonblocking(
    app,
    client,
    monkeypatch,
):
    _add_user(app)
    _checkout, intent, _captured = _create_checkout(
        app,
        monkeypatch,
        credits=100,
        legacy=True,
    )
    assert _post_event(client, monkeypatch, _paid_event(intent)).status_code == 200
    pending = _post_event(
        client,
        monkeypatch,
        _refund_event(
            intent,
            event_id="evt_fractional_pending",
            refund_id="re_fractional_release",
            status="pending",
            amount=1,
            created=1_700_000_300,
        ),
    )
    assert pending.json["reversed_credits"] == 0
    with app.app_context():
        checkout = CreditCheckoutIntent.query.one()
        assert checkout.status == CHECKOUT_STATUS_PARTIALLY_REVERSED
        assert checkout.reconciliation_required is False

    failed = _post_event(
        client,
        monkeypatch,
        _refund_event(
            intent,
            event_id="evt_fractional_failed",
            refund_id="re_fractional_release",
            status="failed",
            amount=1,
            created=1_700_000_301,
        ),
    )
    assert failed.json["reversed_credits"] == 0
    assert failed.json["net_credited_credits"] == 100
    with app.app_context():
        checkout = CreditCheckoutIntent.query.one()
        purchase = CreditLedgerEntry.query.filter_by(
            action_type="credit_replenishment"
        ).one()
        assert CreditAccount.query.one().balance == 115
        assert purchase.reversed_amount_cents == 0
        assert checkout.reversed_amount_cents == 0
        assert checkout.status == CHECKOUT_STATUS_CREDITED
        assert checkout.reconciliation_required is False


def test_legacy_terminal_fractional_refund_does_not_block_new_checkout(
    app,
    client,
    monkeypatch,
):
    _add_user(app)
    _checkout, intent, _captured = _create_checkout(
        app,
        monkeypatch,
        credits=100,
        legacy=True,
    )
    assert _post_event(client, monkeypatch, _paid_event(intent)).status_code == 200
    fractional = _post_event(
        client,
        monkeypatch,
        _refund_event(
            intent,
            event_id="evt_fractional_before_next_checkout",
            refund_id="re_fractional_before_next_checkout",
            status="succeeded",
            amount=1,
        ),
    )
    assert fractional.json["reversed_credits"] == 0

    def create_next(**_kwargs):
        return {
            "id": "cs_after_fractional_refund",
            "url": "https://checkout.stripe.test/cs_after_fractional_refund",
        }

    _install_fake_stripe(monkeypatch, create_next)
    with app.app_context():
        next_checkout = StripeCheckoutService.create_session(USER_ID, 100)
        original, current = CreditCheckoutIntent.query.order_by(
            CreditCheckoutIntent.id
        ).all()
        assert next_checkout["id"] == "cs_after_fractional_refund"
        assert original.status == CHECKOUT_STATUS_PARTIALLY_REVERSED
        assert original.reconciliation_required is False
        assert original.reversed_amount_cents == 1
        assert original.reversed_credits == 0
        assert current.status == CHECKOUT_STATUS_OPEN


def test_legacy_terminal_fractional_refund_does_not_block_privacy_deletion(
    app,
    client,
    monkeypatch,
):
    _add_user(app)
    _checkout, intent, _captured = _create_checkout(
        app,
        monkeypatch,
        credits=100,
        legacy=True,
    )
    assert _post_event(client, monkeypatch, _paid_event(intent)).status_code == 200
    fractional = _post_event(
        client,
        monkeypatch,
        _refund_event(
            intent,
            event_id="evt_fractional_before_deletion",
            refund_id="re_fractional_before_deletion",
            status="succeeded",
            amount=1,
        ),
    )
    assert fractional.json["reversed_credits"] == 0

    deleted = _post_delete(client, monkeypatch)
    assert deleted.status_code == 200
    assert deleted.json["is_complete"] is True
    with app.app_context():
        checkout = CreditCheckoutIntent.query.one()
        assert checkout.user_id is None
        assert checkout.status == CHECKOUT_STATUS_PARTIALLY_REVERSED
        assert checkout.reconciliation_required is False
        assert checkout.reversed_amount_cents == 1
        assert checkout.reversed_credits == 0
        assert CreditAccount.query.count() == 0
        assert CreditLedgerEntry.query.count() == 0


def test_legacy_fractional_hold_released_after_erasure_restores_settled_status(
    app,
    client,
    monkeypatch,
):
    _add_user(app)
    _checkout, intent, _captured = _create_checkout(
        app,
        monkeypatch,
        credits=100,
        legacy=True,
    )
    assert _post_event(client, monkeypatch, _paid_event(intent)).status_code == 200
    pending = _post_event(
        client,
        monkeypatch,
        _refund_event(
            intent,
            event_id="evt_fractional_hold_before_erasure",
            refund_id="re_fractional_hold_before_erasure",
            status="pending",
            amount=1,
            created=1_700_000_350,
        ),
    )
    assert pending.json["reversed_credits"] == 0
    deleted = _post_delete(client, monkeypatch)
    assert deleted.status_code == 200
    assert deleted.json["is_complete"] is True
    with app.app_context():
        checkout = CreditCheckoutIntent.query.one()
        assert checkout.user_id is None
        assert checkout.status == CHECKOUT_STATUS_PARTIALLY_REVERSED
        assert checkout.reconciliation_required is False

    failed = _post_event(
        client,
        monkeypatch,
        _refund_event(
            intent,
            event_id="evt_fractional_hold_failed_after_erasure",
            refund_id="re_fractional_hold_before_erasure",
            status="failed",
            amount=1,
            created=1_700_000_351,
        ),
    )
    assert failed.json["reversed_credits"] == 0
    with app.app_context():
        checkout = CreditCheckoutIntent.query.one()
        assert checkout.status == CHECKOUT_STATUS_CREDITED
        assert checkout.reconciliation_required is False
        assert checkout.reversed_amount_cents == 0
        assert checkout.reversed_credits == 0
        assert CreditAccount.query.count() == 0
        assert CreditLedgerEntry.query.count() == 0


def test_legacy_fractional_refunds_after_erasure_do_not_create_false_liability(
    app,
    client,
    monkeypatch,
):
    _add_user(app)
    _checkout, intent, _captured = _create_checkout(
        app,
        monkeypatch,
        credits=100,
        legacy=True,
    )
    assert _post_event(client, monkeypatch, _paid_event(intent)).status_code == 200
    deleted = _post_delete(client, monkeypatch)
    assert deleted.status_code == 200
    assert deleted.json["is_complete"] is True

    pending = _post_event(
        client,
        monkeypatch,
        _refund_event(
            intent,
            event_id="evt_detached_fractional_pending",
            refund_id="re_detached_fractional_release",
            status="pending",
            amount=1,
            created=1_700_000_400,
        ),
    )
    assert pending.json["reversed_credits"] == 0
    with app.app_context():
        checkout = CreditCheckoutIntent.query.one()
        assert checkout.status == CHECKOUT_STATUS_CREDITED
        assert checkout.reconciliation_required is False
        assert checkout.reversed_amount_cents == 1

    failed = _post_event(
        client,
        monkeypatch,
        _refund_event(
            intent,
            event_id="evt_detached_fractional_failed",
            refund_id="re_detached_fractional_release",
            status="failed",
            amount=1,
            created=1_700_000_401,
        ),
    )
    assert failed.json["reversed_credits"] == 0
    with app.app_context():
        checkout = CreditCheckoutIntent.query.one()
        assert checkout.status == CHECKOUT_STATUS_CREDITED
        assert checkout.reconciliation_required is False
        assert checkout.reversed_amount_cents == 0

    succeeded = _post_event(
        client,
        monkeypatch,
        _refund_event(
            intent,
            event_id="evt_detached_fractional_succeeded",
            refund_id="re_detached_fractional_succeeded",
            status="succeeded",
            amount=1,
            created=1_700_000_402,
        ),
    )
    assert succeeded.json["reversed_credits"] == 0
    with app.app_context():
        checkout = CreditCheckoutIntent.query.one()
        assert checkout.status == CHECKOUT_STATUS_PARTIALLY_REVERSED
        assert checkout.reconciliation_required is False
        assert checkout.reversed_credits == 0
        assert checkout.reversed_amount_cents == 1
        assert CreditAccount.query.count() == 0
        assert CreditLedgerEntry.query.count() == 0


def test_full_refund_creates_negative_liability_when_credits_were_spent(
    app,
    client,
    monkeypatch,
):
    _add_user(app)
    _checkout, intent, _captured = _create_checkout(
        app,
        monkeypatch,
        credits=100,
    )
    _post_event(client, monkeypatch, _paid_event(intent))
    with app.app_context():
        allowed, _info = credit_service.charge(
            user_id=USER_ID,
            action_type="spent_purchase",
            category="AI_REASONING",
            actual_cost_eur=3.20,
        )
        assert allowed is True

    refunded = _post_event(
        client,
        monkeypatch,
        _refund_event(
            intent,
            event_id="evt_full_refund",
            refund_id="re_full",
            status="succeeded",
            amount=intent["amount_cents"],
        ),
    )
    assert refunded.json["reversed_credits"] == 100

    with app.app_context():
        account = CreditAccount.query.filter_by(user_id=USER_ID).one()
        purchase = CreditLedgerEntry.query.filter_by(
            action_type="credit_replenishment"
        ).one()
        assert account.balance == -65
        assert purchase.reversed_credits == 100
        assert purchase.to_dict()["net_credited_credits"] == 0
        assert CreditCheckoutIntent.query.one().status == (
            CHECKOUT_STATUS_REVERSED
        )
        allowed, info = credit_service.charge(
            user_id=USER_ID,
            action_type="blocked_after_refund",
            category="AI_REASONING",
            actual_cost_eur=0.001,
        )
        assert allowed is False
        assert info == {
            "error": "INSUFFICIENT_CREDITS",
            "balance": -65,
        "required": "0.025",
        }


def test_dispute_financial_events_keep_refund_overlap_separate(
    app,
    client,
    monkeypatch,
):
    _add_user(app)
    _checkout, intent, _captured = _create_checkout(
        app,
        monkeypatch,
        credits=100,
    )
    _post_event(client, monkeypatch, _paid_event(intent))
    _post_event(
        client,
        monkeypatch,
        _refund_event(
            intent,
            event_id="evt_overlap_refund",
            refund_id="re_overlap",
            status="succeeded",
            amount=200,
        ),
    )

    workflow_only = _post_event(
        client,
        monkeypatch,
        _dispute_event(
            intent,
            event_id="evt_dispute_created",
            event_type="charge.dispute.created",
            status="warning_needs_response",
            created=1_700_000_110,
        ),
    )
    assert workflow_only.json["reversed_credits"] == 20

    withdrawn = _post_event(
        client,
        monkeypatch,
        _dispute_event(
            intent,
            event_id="evt_dispute_withdrawn",
            event_type="charge.dispute.funds_withdrawn",
            status="under_review",
            created=1_700_000_111,
        ),
    )
    reinstated_overlap = _post_event(
        client,
        monkeypatch,
        _dispute_event(
            intent,
            event_id="evt_dispute_overlap_reinstated",
            event_type="charge.dispute.funds_reinstated",
            status="lost",
            created=1_700_000_112,
        ),
    )
    fully_reinstated = _post_event(
        client,
        monkeypatch,
        _dispute_event(
            intent,
            event_id="evt_dispute_fully_reinstated",
            event_type="charge.dispute.funds_reinstated",
            status="won",
            created=1_700_000_113,
            balance_transactions=[
                {"amount": -1000},
                {"amount": 1000},
            ],
        ),
    )
    tied_late_withdrawal = _post_event(
        client,
        monkeypatch,
        _dispute_event(
            intent,
            event_id="evt_dispute_tied_late_withdrawal",
            event_type="charge.dispute.funds_withdrawn",
            status="under_review",
            created=1_700_000_113,
        ),
    )

    assert withdrawn.json["reversed_credits"] == 100
    assert reinstated_overlap.json["reversed_credits"] == 100
    assert fully_reinstated.json["reversed_credits"] == 20
    assert tied_late_withdrawal.json["reversed_credits"] == 20
    with app.app_context():
        adjustments = {
            row.kind: row
            for row in CreditPurchaseAdjustment.query.all()
        }
        assert adjustments["REFUND"].effective_amount_cents == 200
        assert adjustments["DISPUTE"].effective_amount_cents == 0
        assert CreditAccount.query.one().balance == 95


def test_charge_refunded_without_semantic_refunds_is_only_a_signal(
    app,
    client,
    monkeypatch,
):
    _add_user(app)
    _checkout, intent, _captured = _create_checkout(app, monkeypatch)
    _post_event(client, monkeypatch, _paid_event(intent))
    identity = _purchase_identity(intent)
    event = {
        "id": "evt_charge_refunded_signal",
        "type": "charge.refunded",
        "created": 1_700_000_200,
        "livemode": False,
        "data": {"object": {
            "id": identity["charge"],
            "payment_intent": identity["payment_intent"],
            "metadata": identity["metadata"],
            "amount_refunded": 500,
            "refunds": {"data": []},
        }},
    }

    response = _post_event(client, monkeypatch, event)

    assert response.json == {
        "received": True,
        "reconciliation_signal": True,
        "adjusted": False,
    }
    with app.app_context():
        assert CreditPurchaseAdjustment.query.count() == 0
        assert CreditAccount.query.one().balance == 115


def test_unmapped_refund_is_retryable_then_reconciles_after_completion(
    app,
    client,
    monkeypatch,
):
    _add_user(app)
    _checkout, intent, _captured = _create_checkout(app, monkeypatch)
    refund = _refund_event(
        intent,
        event_id="evt_refund_before_mapping",
        refund_id="re_before_mapping",
        status="succeeded",
        amount=100,
        include_metadata=False,
    )

    before_mapping = _post_event(client, monkeypatch, refund)
    assert before_mapping.status_code == 500
    with app.app_context():
        assert StripeWebhookEvent.query.count() == 0
        assert CreditPurchaseAdjustment.query.count() == 0

    assert _post_event(client, monkeypatch, _paid_event(intent)).status_code == 200
    after_mapping = _post_event(client, monkeypatch, refund)
    assert after_mapping.status_code == 200
    assert after_mapping.json["reversed_credits"] == 10


def test_legacy_refund_with_purchase_metadata_can_arrive_before_completion(
    app,
    client,
    monkeypatch,
):
    _add_user(app)
    _checkout, intent, _captured = _create_checkout(
        app,
        monkeypatch,
        credits=100,
        legacy=True,
    )
    with app.app_context():
        durable_intent = CreditCheckoutIntent.query.one()
        durable_intent.status = CHECKOUT_STATUS_CREATING
        durable_intent.provider_session_id = None
        db.session.commit()

    early_refund = _post_event(
        client,
        monkeypatch,
        _refund_event(
            intent,
            event_id="evt_early_semantic_refund",
            refund_id="re_early_semantic",
            status="succeeded",
            amount=1,
        ),
    )
    assert early_refund.status_code == 200
    assert early_refund.json["reversed_credits"] == 0
    with app.app_context():
        assert CreditAccount.query.count() == 0
        assert CreditLedgerEntry.query.count() == 0
        assert CreditPurchaseAdjustment.query.count() == 1
        assert StripeWebhookEvent.query.count() == 1
        durable_intent = CreditCheckoutIntent.query.one()
        assert durable_intent.status == CHECKOUT_STATUS_CREATING
        assert durable_intent.reconciliation_required is True
        adjustment_audit = OwnerAuditEvent.query.filter_by(
            event_type="credit.purchase_adjusted",
        ).one()
        assert adjustment_audit.event_metadata == {
            "status": CHECKOUT_STATUS_CREATING,
        }

    completion = _post_event(client, monkeypatch, _paid_event(intent))
    assert completion.status_code == 200
    assert completion.json == {"received": True, "credited": True}
    with app.app_context():
        assert CreditAccount.query.one().balance == 115
        purchase = CreditLedgerEntry.query.one()
        assert purchase.reversed_credits == 0
        assert purchase.reversed_amount_cents == 1
        assert CreditCheckoutIntent.query.one().status == (
            CHECKOUT_STATUS_PARTIALLY_REVERSED
        )
        assert CreditCheckoutIntent.query.one().reconciliation_required is False


@pytest.mark.parametrize(
    ("refund_amount", "expected_reversed", "settled_status"),
    [
        (1_000, 100, CHECKOUT_STATUS_REVERSED),
        (250, 25, CHECKOUT_STATUS_PARTIALLY_REVERSED),
    ],
    ids=("full-hold", "partial-hold"),
)
def test_early_refund_hold_blocks_delete_and_failed_hold_records_liability(
    app,
    client,
    monkeypatch,
    refund_amount,
    expected_reversed,
    settled_status,
):
    _add_user(app)
    _checkout, intent, _captured = _create_checkout(
        app,
        monkeypatch,
        credits=100,
    )
    pending_event = _refund_event(
        intent,
        event_id=f"evt_early_pending_{refund_amount}",
        refund_id=f"re_early_pending_{refund_amount}",
        status="pending",
        amount=refund_amount,
        created=1_700_001_000,
    )

    pending = _post_event(client, monkeypatch, pending_event)

    assert pending.status_code == 200
    assert pending.json["reversed_credits"] == expected_reversed
    with app.app_context():
        checkout = CreditCheckoutIntent.query.one()
        assert checkout.status == CHECKOUT_STATUS_OPEN
        assert checkout.reconciliation_required is True
        assert CreditLedgerEntry.query.count() == 0

    blocked_delete = _post_delete(client, monkeypatch)
    assert blocked_delete.status_code == 409
    assert blocked_delete.json["code"] == "pending_credit_checkout"

    completion = _post_event(client, monkeypatch, _paid_event(intent))
    assert completion.status_code == 200
    assert completion.json["reversed_credits"] == expected_reversed
    assert completion.json["net_credited_credits"] == 100 - expected_reversed
    with app.app_context():
        checkout = CreditCheckoutIntent.query.one()
        assert checkout.status == settled_status
        assert checkout.reconciliation_required is False

    deleted = _post_delete(client, monkeypatch)
    assert deleted.status_code == 200
    assert deleted.json["is_complete"] is True

    failed = _post_event(
        client,
        monkeypatch,
        _refund_event(
            intent,
            event_id=f"evt_early_failed_{refund_amount}",
            refund_id=f"re_early_pending_{refund_amount}",
            status="failed",
            amount=refund_amount,
            created=1_700_001_001,
        ),
    )

    assert failed.status_code == 200
    assert failed.json["reversed_credits"] == 0
    assert failed.json["net_credited_credits"] == 100
    with app.app_context():
        checkout = CreditCheckoutIntent.query.one()
        assert checkout.user_id is None
        assert checkout.status == CHECKOUT_STATUS_RECONCILIATION_REQUIRED
        assert checkout.reconciliation_required is True
        assert CreditAccount.query.count() == 0
        assert CreditLedgerEntry.query.count() == 0
