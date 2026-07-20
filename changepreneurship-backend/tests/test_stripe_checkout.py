from types import SimpleNamespace

from src.models.assessment import User
from src.models.credits import CreditLedgerEntry
from src.services import credit_service
from src.services.stripe_checkout_service import StripeCheckoutService


def _session():
    return SimpleNamespace(id=71, email="founder@example.test"), None, None, 200


def test_checkout_uses_hosted_one_time_session_without_card_lock_in(monkeypatch):
    captured = {}

    class FakeSession:
        @staticmethod
        def create(**kwargs):
            captured.update(kwargs)
            return {"id": "cs_test_123", "url": "https://checkout.stripe.test/session"}

    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_valid")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "whsec_valid")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://changepreneurship.example")
    monkeypatch.setattr(StripeCheckoutService, "_stripe", staticmethod(lambda: SimpleNamespace(checkout=SimpleNamespace(Session=FakeSession))))

    checkout = StripeCheckoutService.create_session(71, "founder@example.test", 100)

    assert checkout["amount_eur"] == 10.0
    assert captured["mode"] == "payment"
    assert "payment_method_types" not in captured
    assert captured["metadata"]["kind"] == "venture_credit_replenishment"
    assert "{CHECKOUT_SESSION_ID}" in captured["success_url"]


def test_verified_payment_credits_once_even_when_a_webhook_retries(app):
    with app.app_context():
        user = User(username="paid_founder", email="paid_founder@example.test", password_hash="hashed")
        from src.models.assessment import db
        db.session.add(user)
        db.session.commit()

        entry, created = credit_service.grant_paid_credits(user.id, 100, 10.0, "stripe", "cs_paid_123")
        duplicate, duplicate_created = credit_service.grant_paid_credits(user.id, 100, 10.0, "stripe", "cs_paid_123")

        assert created is True
        assert duplicate_created is False
        assert duplicate["id"] == entry["id"]
        assert entry["billed_credits"] == -100
        assert CreditLedgerEntry.query.filter_by(provider_reference="cs_paid_123").count() == 1


def test_checkout_and_webhook_routes_require_verified_server_flow(app, client, monkeypatch):
    monkeypatch.setattr("src.routes.billing.verify_session_token", _session)
    with app.app_context():
        from src.models.assessment import db
        db.session.add(User(id=71, username="webhook_founder", email="webhook_founder@example.test", password_hash="hashed"))
        db.session.commit()
    monkeypatch.setattr("src.routes.billing.StripeCheckoutService.create_session", lambda *args: {"id": "cs_1", "url": "https://checkout.stripe.test/1", "credits": 50, "amount_eur": 5.0})
    checkout = client.post("/api/v1/billing/credit-checkout", json={"credits": 50})
    assert checkout.status_code == 201
    assert checkout.get_json()["checkout"]["url"].startswith("https://checkout.stripe.test")

    event = {
        "type": "checkout.session.completed",
        "data": {"object": {
            "id": "cs_webhook_123", "payment_status": "paid", "mode": "payment", "currency": "eur", "amount_total": 500,
            "metadata": {"kind": "venture_credit_replenishment", "user_id": "71", "credits": "50"},
        }},
    }
    monkeypatch.setattr("src.routes.billing.StripeCheckoutService.construct_event", lambda *_args: event)
    webhook = client.post("/api/v1/billing/stripe/webhook", data=b"{}", headers={"Stripe-Signature": "test"})
    assert webhook.status_code == 200
    assert webhook.get_json()["credited"] is True
