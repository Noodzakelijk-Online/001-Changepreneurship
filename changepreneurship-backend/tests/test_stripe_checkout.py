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
    CHECKOUT_STATUS_RECONCILIATION_REQUIRED,
    CreditAccount,
    CreditCheckoutIntent,
    CreditLedgerEntry,
)
from src.services import credit_service
from src.services.data_privacy_service import DataPrivacyService
from src.services.stripe_checkout_service import (
    StripeCheckoutError,
    StripeCheckoutService,
)


USER_ID = 71
USER_EMAIL = "founder@example.test"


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


def _install_fake_stripe(monkeypatch, create):
    fake_stripe = SimpleNamespace(
        api_key=None,
        checkout=SimpleNamespace(
            Session=SimpleNamespace(create=staticmethod(create)),
        ),
    )
    monkeypatch.setattr(
        StripeCheckoutService,
        "_stripe",
        staticmethod(lambda: fake_stripe),
    )
    return fake_stripe


def _create_checkout(app, monkeypatch, *, credits=50, session_id="cs_1"):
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
        intent_data = {
            "checkout_key": intent.checkout_key,
            "user_id": intent.user_id,
            "credits": intent.credits,
            "amount_cents": intent.amount_cents,
            "currency": intent.currency,
            "provider_session_id": intent.provider_session_id,
            "status": intent.status,
        }
    return checkout, intent_data, captured


def _paid_event(intent, *, session_id=None):
    return {
        "id": "evt_paid_1",
        "type": "checkout.session.completed",
        "data": {"object": {
            "id": session_id or intent["provider_session_id"],
            "client_reference_id": str(intent["user_id"]),
            "payment_status": "paid",
            "mode": "payment",
            "currency": intent["currency"],
            "amount_total": intent["amount_cents"],
            "metadata": {
                "kind": "venture_credit_replenishment",
                "checkout_intent_id": intent["checkout_key"],
                "user_id": str(intent["user_id"]),
                "credits": str(intent["credits"]),
            },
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
    assert captured["idempotency_key"] == (
        f"venture-credit-checkout:{intent['checkout_key']}"
    )
    assert "{CHECKOUT_SESSION_ID}" in captured["success_url"]
    assert isinstance(captured["expires_at"], int)
    assert intent["status"] == CHECKOUT_STATUS_OPEN
    assert intent["provider_session_id"] == "cs_test_123"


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
            StripeCheckoutService.create_session(USER_ID, 50)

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
        assert account.balance == 100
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
        assert CreditCheckoutIntent.query.one().status == (
            CHECKOUT_STATUS_CREDITED
        )

    duplicate = _post_event(client, monkeypatch, _paid_event(intent))
    assert duplicate.status_code == 200
    assert duplicate.json == {"received": True, "credited": False}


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
    assert duplicate_failed.json == {"received": True, "failed": False}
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
        _async_failed_event(intent),
    )

    assert credited.status_code == 200
    assert credited.json == {"received": True, "credited": True}
    assert stale_failure.status_code == 200
    assert stale_failure.json == {"received": True, "credited": False}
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
    assert duplicate_expired.json == {
        "received": True,
        "expired": False,
    }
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
    assert duplicate_paid.json == late_paid.json
    older_unpaid = _paid_event(intent)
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
                50,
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
                50,
            )
        assert CreditCheckoutIntent.query.one().status == (
            CHECKOUT_STATUS_FAILED
        )

    deleted = _post_delete(client, monkeypatch)
    assert deleted.status_code == 200


def test_checkout_response_returning_after_owner_erasure_is_not_exposed(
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

    def create(**_kwargs):
        receipt = DataPrivacyService().delete_account(USER_ID, str(uuid4()))
        assert receipt["is_complete"] is True
        return {
            "id": "cs_returned_too_late",
            "url": "https://checkout.test/must-not-be-returned",
        }

    _install_fake_stripe(monkeypatch, create)
    with app.app_context():
        with pytest.raises(
            StripeCheckoutError,
            match="awaiting reconciliation",
        ):
            StripeCheckoutService.create_session(
                USER_ID,
                50,
            )
        assert db.session.get(User, USER_ID).password_hash == "DELETED"
        intent = CreditCheckoutIntent.query.one()
        assert intent.provider_session_id == "cs_returned_too_late"
        assert intent.status == CHECKOUT_STATUS_RECONCILIATION_REQUIRED
        assert CreditAccount.query.count() == 0
        assert CreditLedgerEntry.query.count() == 0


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
                50,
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
                50,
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
