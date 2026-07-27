from datetime import datetime, timedelta

from src.main import app as flask_app
from src.models.assessment import User, UserSession, db
from src.models.user_action import UserAction
from src.routes.review_queue import review_queue_bp


if "review_queue" not in flask_app.blueprints:
    flask_app.register_blueprint(review_queue_bp, url_prefix="/api/v1")


def _user(username):
    user = User(username=username, email=f"{username}@example.com", password_hash="hashed")
    db.session.add(user)
    db.session.flush()
    token = f"review-{username}-token"
    db.session.add(UserSession(
        user_id=user.id,
        session_token=token,
        expires_at=datetime.utcnow() + timedelta(hours=1),
    ))
    return user, {"Authorization": f"Bearer {token}"}


def _workspace(client, headers, name):
    response = client.post("/api/v1/workspaces", headers=headers, json={"name": name})
    assert response.status_code == 201
    return response.json["workspace"]["id"]


def _invite(client, workspace_id, owner_headers, email, role):
    response = client.post(
        f"/api/v1/workspaces/{workspace_id}/members",
        headers=owner_headers,
        json={"email": email, "role": role},
    )
    assert response.status_code == 202


def _action(user_id):
    action = UserAction(
        user_id=user_id,
        action_type="SEND_OUTREACH",
        approval_status="PROPOSED",
        audit_trail=[],
    )
    db.session.add(action)
    db.session.commit()
    return action.id


def test_review_queue_is_workspace_scoped_and_reviewer_limited(app, client):
    with app.app_context():
        owner, owner_headers = _user("review-owner")
        reviewer, reviewer_headers = _user("reviewer")
        member, member_headers = _user("review-member")
        other_owner, other_owner_headers = _user("other-owner")
        other_reviewer, other_reviewer_headers = _user("other-reviewer")
        db.session.commit()
        owner_id = owner.id
        reviewer_email = reviewer.email
        member_email = member.email
        other_reviewer_email = other_reviewer.email

    workspace_id = _workspace(client, owner_headers, "Owner team")
    other_workspace_id = _workspace(client, other_owner_headers, "Other team")
    _invite(client, workspace_id, owner_headers, reviewer_email, "reviewer")
    _invite(client, workspace_id, owner_headers, member_email, "member")
    _invite(client, other_workspace_id, other_owner_headers, other_reviewer_email, "reviewer")
    with app.app_context():
        action_id = _action(owner_id)

    assert client.post(
        f"/api/v1/workspaces/{workspace_id}/review-actions/{action_id}/submit", headers=owner_headers
    ).status_code == 200
    queue = client.get(f"/api/v1/workspaces/{workspace_id}/review-actions?limit=1000", headers=reviewer_headers)
    assert queue.status_code == 200
    assert queue.json["limit"] == 100
    assert [item["id"] for item in queue.json["actions"]] == [action_id]
    assert client.get(f"/api/v1/workspaces/{workspace_id}/review-actions", headers=member_headers).status_code == 403
    assert client.get(
        f"/api/v1/workspaces/{other_workspace_id}/review-actions/{action_id}/history",
        headers=other_reviewer_headers,
    ).status_code == 404


def test_reviewer_decision_records_actor_reason_and_time(app, client):
    with app.app_context():
        owner, owner_headers = _user("decision-owner")
        reviewer, reviewer_headers = _user("decision-reviewer")
        db.session.commit()
        owner_id = owner.id
        reviewer_id = reviewer.id
        reviewer_email = reviewer.email
    workspace_id = _workspace(client, owner_headers, "Decision team")
    _invite(client, workspace_id, owner_headers, reviewer_email, "reviewer")
    with app.app_context():
        action_id = _action(owner_id)
    assert client.post(
        f"/api/v1/workspaces/{workspace_id}/review-actions/{action_id}/submit", headers=owner_headers
    ).status_code == 200

    response = client.post(
        f"/api/v1/workspaces/{workspace_id}/review-actions/{action_id}/decision",
        headers=reviewer_headers,
        json={"decision": "approve", "reason": "Evidence is sufficient."},
    )
    assert response.status_code == 200
    decision = response.json["action"]["review_decisions"][-1]
    assert response.json["action"]["approval_status"] == "APPROVED"
    assert decision["by"] == f"user:{reviewer_id}"
    assert decision["data"]["reason"] == "Evidence is sufficient."
    assert decision["data"]["reviewer_role"] == "reviewer"
    assert decision["at"]


def test_reviewer_rejection_uses_the_existing_cancelled_lifecycle(app, client):
    with app.app_context():
        owner, owner_headers = _user("reject-owner")
        reviewer, reviewer_headers = _user("reject-reviewer")
        db.session.commit()
        owner_id = owner.id
        reviewer_email = reviewer.email
    workspace_id = _workspace(client, owner_headers, "Rejection team")
    _invite(client, workspace_id, owner_headers, reviewer_email, "reviewer")
    with app.app_context():
        action_id = _action(owner_id)
    assert client.post(
        f"/api/v1/workspaces/{workspace_id}/review-actions/{action_id}/submit", headers=owner_headers
    ).status_code == 200

    response = client.post(
        f"/api/v1/workspaces/{workspace_id}/review-actions/{action_id}/decision",
        headers=reviewer_headers,
        json={"decision": "reject", "reason": "Needs source validation."},
    )
    assert response.status_code == 200
    assert response.json["action"]["approval_status"] == "CANCELLED"
    assert response.json["action"]["review_decisions"][-1]["data"]["reason"] == "Needs source validation."
    with app.app_context():
        assert db.session.get(UserAction, action_id).rejection_reason == "Needs source validation."


def test_submitting_for_review_does_not_change_owner_approval_path(app, client):
    with app.app_context():
        owner, owner_headers = _user("compatible-owner")
        db.session.commit()
        owner_id = owner.id
    workspace_id = _workspace(client, owner_headers, "Compatible team")
    with app.app_context():
        action_id = _action(owner_id)
    assert client.post(
        f"/api/v1/workspaces/{workspace_id}/review-actions/{action_id}/submit", headers=owner_headers
    ).status_code == 200
    assert client.post(f"/api/v1/actions/{action_id}/approve", headers=owner_headers).status_code == 200
    with app.app_context():
        assert db.session.get(UserAction, action_id).approval_status == "APPROVED"
