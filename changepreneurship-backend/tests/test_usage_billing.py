from src.models.assessment import db, User


def _session(user):
    return user, None, None, 200


def _user(email):
    user = User.query.filter_by(email=email).first()
    if user is None:
        user = User(username=email.split("@")[0], email=email, password_hash="hashed")
        db.session.add(user)
        db.session.commit()
    return user


def test_usage_billing_exposes_cost_rule_and_receipts_not_subscription_tiers(client, monkeypatch):
    user = _user("usagebilling@example.com")
    monkeypatch.setattr("src.routes.billing.verify_session_token", lambda: _session(user))

    response = client.get("/api/v1/billing/usage")
    assert response.status_code == 200
    data = response.get_json()
    assert data["billing_model"] == "attributable_usage"
    assert data["pricing"]["actual_cost_markup"] == 2.5
    assert data["account"]["balance"] == 15
    assert data["introductory_credits"] == 15
    assert data["supported_payment_methods"] == ["card", "ideal"]
    assert "tier" not in data
    assert "subscription" not in str(data).lower()


def test_legacy_billing_endpoint_returns_the_same_usage_shape(client, monkeypatch):
    user = _user("legacybilling@example.com")
    monkeypatch.setattr("src.routes.billing.verify_session_token", lambda: _session(user))

    response = client.get("/api/v1/billing/subscription")
    assert response.status_code == 200
    assert response.get_json()["billing_model"] == "attributable_usage"
