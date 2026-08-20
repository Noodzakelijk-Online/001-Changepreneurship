from datetime import datetime, timedelta

from src.models.assessment import User, UserSession, db
from src.models.user_action import UserAction
from src.services.user_action_service import UserActionService


def _owner_and_action():
    user = User(
        username="email-payload-owner",
        email="email-payload-owner@example.com",
        password_hash="hashed",
    )
    db.session.add(user)
    db.session.flush()
    db.session.add(UserSession(
        user_id=user.id,
        session_token="email-payload-token",
        expires_at=datetime.utcnow() + timedelta(hours=1),
    ))
    db.session.commit()
    action = UserActionService().propose_action(
        user_id=user.id,
        action_type="SEND_OUTREACH",
        action_data={
            "recipient_email": "recipient@example.com",
            "subject": "Reviewed subject",
            "message_body": "Reviewed message",
        },
        external_platform="EMAIL",
    )
    return user.id, action.id, action.to_dict()["content_hash"]


def test_owner_approval_requires_and_records_the_exact_email_payload_digest(
    app,
    client,
):
    with app.app_context():
        _user_id, action_id, digest = _owner_and_action()

    url = f"/api/v1/actions/{action_id}/approve"
    headers = {"Authorization": "Bearer email-payload-token"}
    missing = client.post(url, headers=headers, json={})
    wrong = client.post(
        url,
        headers=headers,
        json={"acknowledged_content_hash": "0" * 64},
    )
    approved = client.post(
        url,
        headers=headers,
        json={"acknowledged_content_hash": digest},
    )

    assert missing.status_code == wrong.status_code == 409
    assert missing.json["error_code"] == "ACTION_PAYLOAD_ACKNOWLEDGEMENT_REQUIRED"
    assert approved.status_code == 200
    with app.app_context():
        action = db.session.get(UserAction, action_id)
        approval = [
            entry for entry in action.audit_trail
            if entry.get("event") == "APPROVED"
        ][-1]
        assert approval["data"]["acknowledged_content_hash"] == digest
        assert action.content_hash == digest


def test_execution_rejects_payload_changed_after_email_approval(app, client):
    with app.app_context():
        _user_id, action_id, digest = _owner_and_action()
    headers = {"Authorization": "Bearer email-payload-token"}
    assert client.post(
        f"/api/v1/actions/{action_id}/approve",
        headers=headers,
        json={"acknowledged_content_hash": digest},
    ).status_code == 200

    with app.app_context():
        action = db.session.get(UserAction, action_id)
        action.action_data = {
            **action.action_data,
            "message_body": "Changed after approval",
        }
        db.session.commit()
        changed_digest = UserAction.compute_content_hash(
            action.action_type,
            action.action_data,
        )

    execute = client.post(
        f"/api/v1/actions/{action_id}/execute",
        headers=headers,
        json={"acknowledged_content_hash": changed_digest},
    )
    assert execute.status_code == 409
    assert execute.json["error_code"] == "ACTION_PAYLOAD_ACKNOWLEDGEMENT_REQUIRED"
    with app.app_context():
        assert db.session.get(UserAction, action_id).queued_at is None


def test_execution_requires_the_same_acknowledged_email_digest(app, client):
    with app.app_context():
        _user_id, action_id, digest = _owner_and_action()
    headers = {"Authorization": "Bearer email-payload-token"}
    assert client.post(
        f"/api/v1/actions/{action_id}/approve",
        headers=headers,
        json={"acknowledged_content_hash": digest},
    ).status_code == 200

    missing = client.post(
        f"/api/v1/actions/{action_id}/execute",
        headers=headers,
        json={},
    )
    exact = client.post(
        f"/api/v1/actions/{action_id}/execute",
        headers=headers,
        json={"acknowledged_content_hash": digest},
    )

    assert missing.status_code == 409
    assert exact.status_code == 200
    assert exact.json["action"]["approval_status"] == "MANUAL_SEND_REQUIRED"
