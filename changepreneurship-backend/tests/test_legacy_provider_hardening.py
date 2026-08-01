import logging
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import requests

from src.models.assessment import User, UserSession, db
from src.models.data_consent_log import (
    CATEGORY_ACCOUNT_CONN,
    CATEGORY_OUTREACH,
    DataConsentLog,
    has_consent,
)
from src.models.mvp_infrastructure import DataConsentLog as LegacyDataConsentLog
from src.models.user_action import UserAction
from src.services.micromentor_integration import (
    MicroMentorIntegration,
    MicroMentorUnavailable,
    OutreachDraft,
)
from src.services.venture_state_service import VentureStateService


def _authenticated_user(name):
    user = User(
        username=name,
        email=f"{name}@example.test",
        password_hash="hashed",
    )
    db.session.add(user)
    db.session.flush()
    token = f"{name}-token"
    db.session.add(UserSession(
        user_id=user.id,
        session_token=token,
        expires_at=datetime.utcnow() + timedelta(hours=1),
    ))
    db.session.commit()
    return user.id, {"Authorization": f"Bearer {token}"}


def test_legacy_consent_endpoint_writes_canonical_enforcement_state(app, client):
    with app.app_context():
        user_id, headers = _authenticated_user("legacy-consent-canonical")

    granted = client.post(
        "/api/mvp/consent",
        headers=headers,
        json={
            "data_category": CATEGORY_OUTREACH,
            "consent_given": True,
        },
    )
    assert granted.status_code == 201
    with app.app_context():
        assert has_consent(user_id, CATEGORY_OUTREACH)
        assert DataConsentLog.query.filter_by(user_id=user_id).count() == 1
        assert LegacyDataConsentLog.query.filter_by(user_id=user_id).count() == 0

    revoked = client.post(
        "/api/mvp/consent",
        headers=headers,
        json={
            "data_category": CATEGORY_OUTREACH,
            "consent_given": False,
        },
    )
    assert revoked.status_code == 201
    with app.app_context():
        assert not has_consent(user_id, CATEGORY_OUTREACH)
        assert DataConsentLog.query.filter_by(user_id=user_id).count() == 2


@pytest.mark.parametrize(
    "payload",
    [
        {
            "data_category": CATEGORY_ACCOUNT_CONN,
            "consent_given": "false",
        },
        {"data_category": "NOT_A_CATEGORY", "consent_given": True},
        {"data_category": ["OUTREACH_CONTENT"], "consent_given": True},
        {"data_category": {"name": "OUTREACH_CONTENT"}, "consent_given": True},
        {
            "data_category": CATEGORY_OUTREACH,
            "consent_given": True,
            "consent_text_version": False,
        },
        {
            "data_category": CATEGORY_OUTREACH,
            "consent_given": True,
            "consent_text_version": "",
        },
        ["not", "an", "object"],
    ],
)
def test_legacy_consent_endpoint_rejects_ambiguous_or_invalid_state(
    app,
    client,
    payload,
):
    with app.app_context():
        user_id, headers = _authenticated_user(
            f"legacy-consent-invalid-{len(str(payload))}"
        )

    response = client.post("/api/mvp/consent", headers=headers, json=payload)

    assert response.status_code == 400
    with app.app_context():
        assert DataConsentLog.query.filter_by(user_id=user_id).count() == 0


def test_mentor_match_uses_canonical_state_user_type_and_blocker_fields(
    app,
    client,
    monkeypatch,
):
    with app.app_context():
        _user_id, headers = _authenticated_user("mentor-match-canonical")
    calls = []

    def state(_self, user_id):
        calls.append(user_id)
        return {
            "user_type": "IMPACT_FOUNDER",
            "blockers": [
                {
                    "type": "FINANCIAL_SURVIVAL",
                    "dimension": "runway",
                    "what_is_blocked": "Spending before cash risk is addressed",
                    "unlock_condition": "Confirm runway",
                },
                {
                    "type": "LEGAL_REGULATORY",
                    "dimension": "compliance",
                    "what_is_blocked": "External submission",
                    "unlock_condition": "Obtain legal review",
                },
                {
                    "type": "MARKET_EVIDENCE",
                    "dimension": "demand",
                    "what_is_blocked": "Scaling",
                    "unlock_condition": "Collect customer evidence",
                },
            ],
        }

    monkeypatch.setattr(VentureStateService, "get_or_compute", state)
    response = client.post(
        "/api/v1/actions/mentors/request-match",
        headers=headers,
        json={},
    )

    assert response.status_code == 201
    tags = response.get_json()["expertise_tags"]
    assert calls
    assert tags[:3] == ["social-impact", "nonprofit", "sustainability"]
    assert {"finance", "legal", "market-research"}.issubset(tags)
    assert len(tags) <= 10
    assert response.get_json()["action"]["action_data"]["auto_derived"] is True


@pytest.mark.parametrize(
    "value",
    [
        {"not": "a list"},
        [1],
        ["x"] * 11,
        ["x" * 101],
        [""],
    ],
)
def test_mentor_match_rejects_invalid_or_unbounded_tags(
    app,
    client,
    value,
):
    with app.app_context():
        user_id, headers = _authenticated_user(
            f"mentor-match-invalid-{len(str(value))}"
        )

    response = client.post(
        "/api/v1/actions/mentors/request-match",
        headers=headers,
        json={"expertise_tags": value},
    )

    assert response.status_code == 400
    with app.app_context():
        assert UserAction.query.filter_by(user_id=user_id).count() == 0


def test_mentor_match_normalizes_and_deduplicates_explicit_tags(app, client):
    with app.app_context():
        _user_id, headers = _authenticated_user("mentor-match-explicit")

    response = client.post(
        "/api/v1/actions/mentors/request-match",
        headers=headers,
        json={
            "expertise_tags": [
                "  Finance ",
                "finance",
                "Market   Research",
            ],
        },
    )

    assert response.status_code == 201
    assert response.get_json()["expertise_tags"] == [
        "Finance",
        "Market Research",
    ]
    assert response.get_json()["action"]["action_data"]["auto_derived"] is False


@pytest.mark.parametrize(
    "payload",
    [
        ["not", "an", "object"],
        {"mentor": "not-an-object"},
        {"mentor": {}},
        {
            "mentor": {"id": "mentor-1", "name": "Mentor"},
            "founder_context": ["not", "an", "object"],
        },
        {
            "mentor": {
                "id": "mentor-1",
                "name": "Mentor",
                "expertise": [1],
            },
        },
        {
            "mentor": {
                "id": "mentor-1",
                "name": "Mentor",
                "match_score": "0.8",
            },
        },
        {
            "mentor": {"id": "mentor-1", "name": "Mentor"},
            "founder_context": {"founder_name": {"not": "text"}},
        },
        {
            "mentor": {"id": "mentor-1", "name": "Mentor"},
            "founder_context": {"specific_ask": "x" * 2_001},
        },
    ],
)
def test_outreach_draft_rejects_malformed_or_unbounded_payloads(
    app,
    client,
    payload,
):
    with app.app_context():
        user_id, headers = _authenticated_user(
            f"draft-shape-{len(str(payload))}"
        )

    response = client.post(
        "/api/v1/actions/outreach/draft",
        headers=headers,
        json=payload,
    )

    assert response.status_code == 400
    with app.app_context():
        assert UserAction.query.filter_by(user_id=user_id).count() == 0


def test_outreach_draft_normalizes_single_line_identity_fields(app, client):
    with app.app_context():
        _user_id, headers = _authenticated_user("draft-normalized")

    response = client.post(
        "/api/v1/actions/outreach/draft",
        headers=headers,
        json={
            "mentor": {
                "id": " mentor-1 ",
                "name": " Mentor\nName ",
                "expertise": [" Customer   Discovery "],
            },
            "founder_context": {
                "founder_name": " Founder\nName ",
                "specific_ask": "review my validation plan",
                "venture_summary": "a founder validation platform",
            },
        },
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["draft"]["mentor_id"] == "mentor-1"
    assert "\n" not in payload["draft"]["subject"]
    assert payload["action"]["action_data"]["mentor_id"] == "mentor-1"


@pytest.mark.parametrize(
    "payload",
    [
        ["not", "an", "object"],
        {"referral_type": ["LEGAL"]},
        {"referral_type": "LEGAL", "context": {"not": "text"}},
        {"referral_type": "LEGAL", "context": "x" * 2_001},
    ],
)
def test_referral_request_rejects_malformed_or_unbounded_payloads(
    app,
    client,
    payload,
):
    with app.app_context():
        user_id, headers = _authenticated_user(
            f"referral-shape-{len(str(payload))}"
        )

    response = client.post(
        "/api/v1/actions/request-referral",
        headers=headers,
        json=payload,
    )

    assert response.status_code == 400
    with app.app_context():
        assert UserAction.query.filter_by(user_id=user_id).count() == 0


@pytest.mark.parametrize(
    ("provider_error", "failure_type"),
    [
        (requests.Timeout("private-timeout-detail"), "timeout"),
        (
            requests.ConnectionError("private-connection-detail"),
            "connection",
        ),
        (
            requests.HTTPError(
                "private-http-body",
                response=SimpleNamespace(status_code=503),
            ),
            "http",
        ),
    ],
)
def test_micromentor_translates_transport_errors_to_safe_typed_failures(
    monkeypatch,
    provider_error,
    failure_type,
):
    monkeypatch.setenv("MICROMENTOR_API_URL", "https://mentor.example.test")
    monkeypatch.setenv("MICROMENTOR_API_TOKEN", "configured")
    monkeypatch.setattr(
        "src.services.micromentor_integration.requests.post",
        Mock(side_effect=provider_error),
    )

    with pytest.raises(MicroMentorUnavailable) as caught:
        MicroMentorIntegration().search_mentors(["finance"])

    assert caught.value.failure_type == failure_type
    assert "private" not in str(caught.value)


@pytest.mark.parametrize(
    ("raw", "failure_type"),
    [
        (ValueError("private-json-detail"), "invalid_json"),
        (
            {
                "mentors": [
                    {
                        "id": "mentor-1",
                        "name": "A mentor",
                        "expertise": "finance",
                        "match_score": 0.8,
                    }
                ]
            },
            "invalid_schema",
        ),
    ],
)
def test_micromentor_rejects_invalid_json_and_schema(
    monkeypatch,
    raw,
    failure_type,
):
    monkeypatch.setenv("MICROMENTOR_API_URL", "https://mentor.example.test")
    monkeypatch.setenv("MICROMENTOR_API_TOKEN", "configured")
    response = Mock(status_code=200)
    response.raise_for_status.return_value = None
    if isinstance(raw, Exception):
        response.json.side_effect = raw
    else:
        response.json.return_value = raw
    monkeypatch.setattr(
        "src.services.micromentor_integration.requests.post",
        Mock(return_value=response),
    )

    with pytest.raises(MicroMentorUnavailable) as caught:
        MicroMentorIntegration().search_mentors(["finance"])

    assert caught.value.failure_type == failure_type
    assert "private" not in str(caught.value)


def test_micromentor_logs_metadata_only(monkeypatch, caplog):
    secret_tag = "private-founder-problem"
    secret_location = "private-founder-location"
    secret_mentor_id = "private-mentor-identifier"
    monkeypatch.setenv("MICROMENTOR_API_URL", "https://mentor.example.test")
    monkeypatch.setenv("MICROMENTOR_API_TOKEN", "configured")
    response = Mock(status_code=200)
    response.raise_for_status.return_value = None
    response.json.return_value = {
        "mentors": [
            {
                "id": secret_mentor_id,
                "name": "A mentor",
                "expertise": ["finance"],
                "location": "Remote",
                "bio": "",
                "availability": "Available",
                "match_score": 0.8,
            }
        ]
    }
    monkeypatch.setattr(
        "src.services.micromentor_integration.requests.post",
        Mock(return_value=response),
    )

    with caplog.at_level(
        logging.INFO,
        logger="src.services.micromentor_integration",
    ):
        result = MicroMentorIntegration().search_mentors(
            [secret_tag],
            location=secret_location,
        )

    assert result[0].id == secret_mentor_id
    assert secret_tag not in caplog.text
    assert secret_location not in caplog.text
    assert secret_mentor_id not in caplog.text
    assert "tag_count=1" in caplog.text


def test_micromentor_send_requires_a_typed_receipt_schema(monkeypatch):
    monkeypatch.setenv("MICROMENTOR_API_URL", "https://mentor.example.test")
    response = Mock(status_code=200)
    response.raise_for_status.return_value = None
    response.json.return_value = {"status": "sent"}
    monkeypatch.setattr(
        "src.services.micromentor_integration.requests.post",
        Mock(return_value=response),
    )
    draft = OutreachDraft(
        subject="Subject",
        body="Body",
        mentor_id="mentor-1",
        platform="micromentor",
        estimated_read_time_seconds=10,
    )

    with pytest.raises(MicroMentorUnavailable) as caught:
        MicroMentorIntegration().send_outreach(draft, "oauth-token")

    assert caught.value.failure_type == "invalid_schema"


def test_mentor_route_maps_typed_provider_failure_to_redacted_503(
    app,
    client,
    monkeypatch,
    caplog,
):
    with app.app_context():
        _user_id, headers = _authenticated_user("mentor-provider-503")
    private_detail = "private-provider-response"

    def fail(*_args, **_kwargs):
        raise MicroMentorUnavailable("timeout")

    monkeypatch.setattr(
        "src.routes.actions._mentor_integration.search_mentors",
        fail,
    )
    with caplog.at_level(logging.WARNING, logger="src.routes.actions"):
        response = client.post(
            "/api/v1/actions/mentors",
            headers=headers,
            json={"expertise": ["finance"]},
        )

    assert response.status_code == 503
    assert response.get_json()["error_code"] == "MENTOR_SEARCH_UNAVAILABLE"
    assert response.get_json()["retryable"] is True
    assert private_detail not in response.get_data(as_text=True)
    assert private_detail not in caplog.text
