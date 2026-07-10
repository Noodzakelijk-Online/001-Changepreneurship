import pytest
from src.models.assessment import User, EntrepreneurProfile
from src.services import auth_service as auth_service_module


def test_register_rolls_back_user_on_profile_failure(app, client, monkeypatch):
    def failing_profile(*args, **kwargs):
        raise RuntimeError("Simulated failure while creating profile")

    monkeypatch.setattr(auth_service_module, "EntrepreneurProfile", failing_profile)

    payload = {
        "username": "testuser",
        "email": "test@example.com",
        "password": "Password12345!",
    }

    response = client.post("/api/auth/register", json=payload)

    assert response.status_code == 400
    assert response.get_json()["error"] == "An error occurred while creating your account. Please try again."

    with app.app_context():
        assert User.query.count() == 0
        assert EntrepreneurProfile.query.count() == 0
