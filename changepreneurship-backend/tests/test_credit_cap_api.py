from src.models.assessment import db, User
from src.models.credits import CreditAccount, CreditLedgerEntry
from src.services import credit_service


def _user(email):
    user = User.query.filter_by(email=email).first()
    if user is None:
        user = User(
            username=email.split("@")[0],
            email=email,
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.commit()
    return user


def _session(user):
    return user, None, None, 200


def test_authenticated_user_can_set_and_clear_monthly_credit_cap(client, monkeypatch):
    user = _user("credit-cap-api@example.com")
    monkeypatch.setattr("src.routes.credits.verify_session_token", lambda: _session(user))

    response = client.patch(
        "/api/v1/credits/cap",
        json={"monthly_cap": 300},
    )

    assert response.status_code == 200
    assert response.get_json()["account"]["monthly_cap"] == 300
    assert response.get_json()["account"]["monthly_cap_user_set"] is True

    cleared = client.patch("/api/v1/credits/cap", json={"monthly_cap": None})
    assert cleared.status_code == 200
    assert cleared.get_json()["account"]["monthly_cap"] is None
    assert cleared.get_json()["account"]["monthly_cap_user_set"] is True


def test_monthly_cap_patch_rejects_invalid_or_ambiguous_values(client, monkeypatch):
    user = _user("credit-cap-invalid@example.com")
    monkeypatch.setattr("src.routes.credits.verify_session_token", lambda: _session(user))

    for payload in (
        {},
        {"monthly_cap": True},
        {"monthly_cap": 1.5},
        {"monthly_cap": -1},
        {"monthly_cap": 1_000_001},
        {"monthly_cap": 100, "extra": "ignored"},
    ):
        response = client.patch("/api/v1/credits/cap", json=payload)
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "INVALID_MONTHLY_CAP"

    assert CreditAccount.query.filter_by(user_id=user.id).count() == 0


def test_user_cap_changed_through_api_is_enforced_by_paid_charge(client, monkeypatch):
    user = _user("credit-cap-enforcement@example.com")
    account = credit_service.get_or_create_account(user.id)
    account.balance = 500
    account.monthly_spend = 15
    db.session.commit()
    monkeypatch.setattr("src.routes.credits.verify_session_token", lambda: _session(user))

    cap_response = client.patch("/api/v1/credits/cap", json={"monthly_cap": 20})
    assert cap_response.status_code == 200

    allowed, info = credit_service.charge(
        user_id=user.id,
        action_type="api_capped_action",
        category="RESEARCH",
        actual_cost_eur=0.40,
    )

    assert allowed is False
    assert info["error"] == "MONTHLY_CAP_REACHED"
    account = CreditAccount.query.filter_by(user_id=user.id).one()
    assert account.monthly_cap == 20
    assert account.monthly_spend == 15
    assert account.balance == 500
    assert CreditLedgerEntry.query.filter_by(user_id=user.id).count() == 0
