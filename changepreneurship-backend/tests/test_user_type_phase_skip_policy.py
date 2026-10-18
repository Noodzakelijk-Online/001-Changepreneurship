import pytest
from types import SimpleNamespace

from src.routes import graduation
from src.services.user_type_detection_service import UserTypeDetectionService


@pytest.mark.parametrize(
    ("text", "user_type"),
    [
        ("I already have paying customers and revenue from my side project", "SIDE_HUSTLER"),
        ("I shut down my previous venture and learned from failure", "FAILED_FOUNDER"),
    ],
)
def test_founder_type_does_not_skip_core_phases_without_validated_evidence(text, user_type):
    flags = UserTypeDetectionService().get_adaptive_flags(text)

    assert flags["user_type"] == user_type
    assert flags["skip_phases"] == []


def test_user_type_api_keeps_all_core_phases_when_only_text_signals_traction(client, monkeypatch):
    user = SimpleNamespace(id=73)
    monkeypatch.setattr(
        graduation,
        "verify_session_token",
        lambda: (user, object(), None, 200),
    )
    monkeypatch.setattr(graduation._utype_svc, "update_user_type", lambda *_args: None)

    response = client.post(
        "/api/v1/venture/detect-user-type",
        json={"text": "I have paying customers and recurring revenue from my side project"},
    )

    assert response.status_code == 200
    assert response.json["user_type"] == "SIDE_HUSTLER"
    assert response.json["adaptive_flags"]["skip_phases"] == []
