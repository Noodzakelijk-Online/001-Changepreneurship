"""Exercise our payment boundary through the installed SDK, never Stripe's API."""
import hashlib
import hmac
import json
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlsplit

import pytest
import stripe
from stripe import _stripe_client

from src.models.assessment import User, db
from src.models.credits import (
    CHECKOUT_STATUS_CREATING,
    CHECKOUT_STATUS_CREDITED,
    CreditCheckoutIntent,
    CreditLedgerEntry,
    StripeWebhookEvent,
)
from src.services.stripe_checkout_service import (
    StripeCheckoutError,
    StripeCheckoutReconciliationError,
    StripeCheckoutService,
)


API_VERSION = "2026-02-25.clover"  # The pre-upgrade stripe-python 14.4 contract.
OWNER_ID = 19001
SIGNING_SECRET = "whsec_sdk_compatibility_synthetic"


class OfflineTransport(stripe.HTTPClient):
    """Only replace the HTTP boundary; SDK serialization/parsing remain real."""

    name = "offline-contract-test"

    def __init__(self):
        super().__init__()
        self.requests = []
        self.responses = []

    def request(self, method, url, headers, post_data=None, *, _usage=None):
        self.requests.append((method, url, dict(headers), post_data))
        assert self.responses, "Unexpected SDK request (no network is available)"
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return json.dumps(response), 200, {"request-id": "req_synthetic_sdk"}

    def close(self):
        pass


@pytest.fixture
def offline_stripe(monkeypatch):
    transport = OfflineTransport()
    monkeypatch.setattr(
        _stripe_client, "new_default_http_client", lambda **_kwargs: transport,
    )
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_sdk_compatibility")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", SIGNING_SECRET)
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://changepreneurship.example")
    monkeypatch.delenv("OPERATOR_SAFETY_STOP", raising=False)
    return transport


def _owner():
    db.session.add(User(
        id=OWNER_ID,
        username="sdk_contract_founder",
        email="sdk-contract@example.test",
        password_hash="synthetic-hash",
    ))
    db.session.commit()


def _checkout_response():
    return {
        "id": "cs_sdk_contract",
        "object": "checkout.session",
        "url": "https://checkout.stripe.test/sdk-contract",
        "livemode": False,
        "payment_intent": "pi_sdk_contract",
    }


def test_real_sdk_checkout_preserves_version_and_exact_form_contract(app, offline_stripe):
    offline_stripe.responses.append(_checkout_response())
    with app.app_context():
        _owner()
        result = StripeCheckoutService.create_session(OWNER_ID, 100)
        intent = CreditCheckoutIntent.query.one()
        checkout_key = intent.checkout_key
        expires_at = int(intent.expires_at.replace(
            tzinfo=timezone.utc,
        ).timestamp())
        assert intent.provider_payment_intent_id == "pi_sdk_contract"

    assert result["id"] == "cs_sdk_contract"
    assert len(offline_stripe.requests) == 1
    method, url, headers, body = offline_stripe.requests[0]
    assert method == "post"
    assert url == "https://api.stripe.com/v1/checkout/sessions"
    assert headers["Stripe-Version"] == API_VERSION
    assert headers["Idempotency-Key"] == f"venture-credit-checkout:{checkout_key}"
    metadata = {
        "checkout_intent_id": checkout_key,
        "credits": "100",
        "kind": "venture_credit_replenishment",
    }
    expected = {
        "mode": ["payment"],
        "client_reference_id": [checkout_key],
        "customer_email": ["sdk-contract@example.test"],
        "success_url": ["https://changepreneurship.example/billing?checkout=success&session_id={CHECKOUT_SESSION_ID}"],
        "cancel_url": ["https://changepreneurship.example/billing?checkout=cancelled"],
        "expires_at": [str(expires_at)],
        "line_items[0][quantity]": ["1"],
        "line_items[0][price_data][currency]": ["eur"],
        "line_items[0][price_data][unit_amount]": ["1000"],
        "line_items[0][price_data][product_data][name]": ["100 Changepreneurship credits"],
    }
    for key, value in metadata.items():
        expected[f"metadata[{key}]"] = [value]
        expected[f"payment_intent_data[metadata][{key}]"] = [value]
    # Nested form keys are encoded by the real SDK, not a service stub.
    assert parse_qs(body) == expected


def test_real_sdk_ambiguous_retry_reuses_exact_body_and_idempotency_key(app, offline_stripe):
    offline_stripe.responses.extend([
        stripe.APIConnectionError("synthetic lost response", should_retry=False),
        _checkout_response(),
    ])
    with app.app_context():
        _owner()
        with pytest.raises(StripeCheckoutError, match="outcome is not yet known"):
            StripeCheckoutService.create_session(OWNER_ID, 100)
        assert CreditCheckoutIntent.query.one().status == CHECKOUT_STATUS_CREATING
        StripeCheckoutService.create_session(OWNER_ID, 100)
        assert CreditCheckoutIntent.query.count() == 1
    assert len(offline_stripe.requests) == 2
    first, second = offline_stripe.requests
    assert first[3] == second[3]
    assert first[2]["Idempotency-Key"] == second[2]["Idempotency-Key"]
    assert first[2]["Stripe-Version"] == second[2]["Stripe-Version"] == API_VERSION


def test_real_sdk_legacy_retrieval_preserves_version_expansion_and_identity(app, offline_stripe):
    metadata = {
        "checkout_intent_id": "sdk-legacy-key",
        "credits": "50",
        "kind": "venture_credit_replenishment",
    }
    offline_stripe.responses.append({
        **_checkout_response(),
        "mode": "payment", "payment_status": "paid", "currency": "eur",
        "amount_total": 500, "metadata": metadata,
        "client_reference_id": "sdk-legacy-key",
        "payment_intent": {
            "id": "pi_sdk_contract", "object": "payment_intent",
            "amount_received": 500, "currency": "eur", "status": "succeeded",
            "latest_charge": {
                "id": "ch_sdk_contract", "object": "charge",
                "payment_intent": "pi_sdk_contract", "amount": 500,
                "currency": "eur", "paid": True,
            },
        },
    })
    with app.app_context():
        _owner()
        db.session.add(CreditCheckoutIntent(
            checkout_key="sdk-legacy-key", user_id=OWNER_ID, credits=50,
            amount_cents=500, currency="eur", status=CHECKOUT_STATUS_CREDITED,
            provider_session_id="cs_sdk_contract", provider_livemode=False,
            expires_at=datetime.utcnow() + timedelta(hours=1),
        ))
        db.session.commit()
        assert StripeCheckoutService.backfill_legacy_purchase_identities() == {
            "attempted": 1, "backfilled": 1, "failed": 0,
        }
        intent = CreditCheckoutIntent.query.one()
        assert intent.provider_payment_intent_id == "pi_sdk_contract"
        assert intent.provider_charge_id == "ch_sdk_contract"
    assert len(offline_stripe.requests) == 1
    method, url, headers, body = offline_stripe.requests[0]
    assert method == "get"
    assert urlsplit(url).path == "/v1/checkout/sessions/cs_sdk_contract"
    assert parse_qs(urlsplit(url).query) == {
        "expand[0]": ["payment_intent.latest_charge"],
    }
    assert body is None
    assert headers["Stripe-Version"] == API_VERSION


def _signed_event(*, timestamp=None, livemode=False, session=None):
    now = int(time.time()) if timestamp is None else timestamp
    payload = json.dumps({
        "id": "evt_sdk_contract", "object": "event", "api_version": API_VERSION,
        "type": "checkout.session.completed", "livemode": livemode,
        "created": now, "data": {"object": session or _checkout_response()},
    }).encode()
    digest = hmac.new(
        SIGNING_SECRET.encode(), str(now).encode() + b"." + payload,
        hashlib.sha256,
    ).hexdigest()
    return payload, f"t={now},v1={digest}"


def test_real_sdk_signed_snapshot_preserves_endpoint_event_version(offline_stripe):
    payload, signature = _signed_event()
    event = StripeCheckoutService.construct_event(payload, signature)
    assert isinstance(event, dict)
    assert event["api_version"] == API_VERSION
    assert event["data"]["object"]["id"] == "cs_sdk_contract"
    assert offline_stripe.requests == []


def test_real_sdk_signed_delivery_reconciles_once_via_billing_route(app, client, offline_stripe):
    offline_stripe.responses.append(_checkout_response())
    with app.app_context():
        _owner()
        StripeCheckoutService.create_session(OWNER_ID, 100)
        intent = CreditCheckoutIntent.query.one()
        metadata = {
            "checkout_intent_id": intent.checkout_key,
            "credits": "100", "kind": "venture_credit_replenishment",
        }
        session = {
            **_checkout_response(),
            "mode": "payment", "payment_status": "paid", "currency": "eur",
            "amount_total": 1000, "metadata": metadata,
            "client_reference_id": intent.checkout_key,
            "payment_intent": {
                "id": "pi_sdk_contract", "object": "payment_intent",
                "metadata": metadata, "latest_charge": "ch_sdk_contract",
            },
        }
    payload, signature = _signed_event(session=session)
    response = client.post(
        "/api/v1/billing/stripe/webhook", data=payload,
        headers={"Stripe-Signature": signature}, content_type="application/json",
    )
    assert response.status_code == 200
    assert response.json["received"] is True
    repeated = client.post(
        "/api/v1/billing/stripe/webhook", data=payload,
        headers={"Stripe-Signature": signature}, content_type="application/json",
    )
    assert repeated.status_code == 200
    assert repeated.json == {"received": True, "duplicate": True}
    with app.app_context():
        assert CreditCheckoutIntent.query.one().status == CHECKOUT_STATUS_CREDITED
        assert StripeWebhookEvent.query.count() == 1
        receipt = CreditLedgerEntry.query.filter_by(
            provider_reference="cs_sdk_contract",
        ).one()
        assert receipt.billed_credits == -100
    assert len(offline_stripe.requests) == 1


@pytest.mark.parametrize("invalid", ["changed-body", "wrong-signature", "expired", "missing"])
def test_real_sdk_rejects_untrusted_webhook_before_any_request(offline_stripe, invalid):
    payload, signature = _signed_event(
        timestamp=int(time.time()) - 600 if invalid == "expired" else None,
    )
    if invalid == "changed-body":
        payload += b" "
    elif invalid == "wrong-signature":
        signature = signature.split(",v1=")[0] + ",v1=" + "0" * 64
    elif invalid == "missing":
        signature = None
    with pytest.raises((ValueError, stripe.SignatureVerificationError)):
        StripeCheckoutService.construct_event(payload, signature)
    assert offline_stripe.requests == []


def test_real_sdk_signed_wrong_mode_still_fails_envelope_validation(offline_stripe):
    payload, signature = _signed_event(livemode=True)
    with pytest.raises(StripeCheckoutReconciliationError, match="mode does not match"):
        StripeCheckoutService.construct_event(payload, signature)
    assert offline_stripe.requests == []
