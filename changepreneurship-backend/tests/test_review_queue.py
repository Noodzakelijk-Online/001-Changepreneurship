from datetime import datetime, timedelta

import pytest

from src.main import app as flask_app
from src.models.assessment import User, UserSession, db
from src.models.user_action import UserAction
from src.models.workspace import WorkspaceMembership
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
    return response.json["invitation_token"]


def _accept(client, token, headers):
    response = client.post(
        "/api/v1/workspaces/invitations/accept",
        headers=headers,
        json={"invitation_token": token},
    )
    assert response.status_code == 200
    return response


def _action(user_id):
    action = UserAction(
        user_id=user_id,
        action_type="HIGH_IMPACT_ACTION",
        approval_status="PROPOSED",
        audit_trail=[],
    )
    db.session.add(action)
    db.session.commit()
    return action.id


def _email_action(user_id):
    action_data = {
        "recipient_email": "review-recipient@example.com",
        "subject": "Exact review subject",
        "message_body": "Exact review message body",
    }
    action = UserAction(
        user_id=user_id,
        action_type="SEND_OUTREACH",
        action_data=action_data,
        content_hash=UserAction.compute_content_hash("SEND_OUTREACH", action_data),
        approval_status="PROPOSED",
        audit_trail=[],
    )
    db.session.add(action)
    db.session.commit()
    return action.id


@pytest.mark.parametrize('invalid', [False, True])
def test_workspace_review_validates_and_records_venture_binding(app, client, invalid):
    from src.models.venture_record import VentureRecord
    from src.services.action_venture_binding import ActionVentureBinding
    with app.app_context():
        owner, owner_headers = _user('venture-review-owner')
        reviewer, reviewer_headers = _user('venture-reviewer')
        db.session.flush()
        owner_id, reviewer_email = owner.id, reviewer.email
        db.session.add(VentureRecord(id=11, user_id=owner_id, idea_raw='Scoped idea'))
        db.session.commit()
    workspace_id = _workspace(client, owner_headers, 'Scoped review')
    _accept(client, _invite(client, workspace_id, owner_headers, reviewer_email, 'reviewer'), reviewer_headers)
    with app.app_context():
        action = UserAction(user_id=owner_id, action_type='HIGH_IMPACT_ACTION',
            approval_status='PROPOSED', action_data={'venture_id': True if invalid else 11}, audit_trail=[])
        db.session.add(action)
        db.session.commit()
        action_id = action.id
    prefix = f'/api/v1/workspaces/{workspace_id}/review-actions/{action_id}'
    assert client.post(prefix + '/submit', headers=owner_headers).status_code == 200
    response = client.post(prefix + '/decision', headers=reviewer_headers,
        json={'decision': 'approve', 'reason': 'Reviewed the scoped work'})
    assert response.status_code == (409 if invalid else 200)
    with app.app_context():
        action = db.session.get(UserAction, action_id)
        assert action.approval_status == ('PROPOSED' if invalid else 'APPROVED')
        if not invalid:
            assert ActionVentureBinding.for_action(action, owner_id, require_approval=True).venture_id == 11
    if invalid:
        assert response.get_json()['error_code'] == 'ACTION_VENTURE_BINDING_INVALID'
        assert client.post(prefix + '/decision', headers=reviewer_headers,
            json={'decision': 'reject', 'reason': 'Invalid scope needs a fresh proposal'}).status_code == 200


@pytest.mark.parametrize('status', ['PROPOSED', 'REVIEWED'])
@pytest.mark.parametrize('obsolete', ['expired', 'stale_flag'])
def test_workspace_http_cannot_approve_obsolete_proposal_but_can_reject(app, client, status, obsolete):
    with app.app_context():
        owner, owner_headers = _user('obsolete-owner')
        reviewer, reviewer_headers = _user('obsolete-reviewer')
        db.session.commit()
        owner_id, reviewer_email = owner.id, reviewer.email
    workspace_id = _workspace(client, owner_headers, 'Obsolete proposal review')
    _accept(client, _invite(client, workspace_id, owner_headers, reviewer_email, 'reviewer'), reviewer_headers)
    with app.app_context():
        action_id = _action(owner_id)
    prefix = f'/api/v1/workspaces/{workspace_id}/review-actions/{action_id}'
    assert client.post(prefix + '/submit', headers=owner_headers).status_code == 200
    with app.app_context():
        action = db.session.get(UserAction, action_id)
        action.approval_status = status
        if obsolete == 'expired':
            action.expires_at = datetime(2000, 1, 1)
        else:
            action.is_stale = True
        db.session.commit()
        before = action.to_dict()
    response = client.post(prefix + '/decision', headers=reviewer_headers,
        json={'decision': 'approve', 'reason': 'Review old proposal'})
    assert response.status_code == 409
    with app.app_context():
        assert db.session.get(UserAction, action_id).to_dict() == before
    assert client.post(prefix + '/decision', headers=reviewer_headers,
        json={'decision': 'reject', 'reason': 'Request a refreshed proposal'}).status_code == 200
    with app.app_context():
        assert db.session.get(UserAction, action_id).approval_status == 'CANCELLED'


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
    _accept(
        client,
        _invite(client, workspace_id, owner_headers, reviewer_email, "reviewer"),
        reviewer_headers,
    )
    _accept(
        client,
        _invite(client, workspace_id, owner_headers, member_email, "member"),
        member_headers,
    )
    _accept(
        client,
        _invite(
            client,
            other_workspace_id,
            other_owner_headers,
            other_reviewer_email,
            "reviewer",
        ),
        other_reviewer_headers,
    )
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
    _accept(
        client,
        _invite(client, workspace_id, owner_headers, reviewer_email, "reviewer"),
        reviewer_headers,
    )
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


def test_email_peer_review_exposes_and_binds_the_exact_payload_digest(app, client):
    with app.app_context():
        owner, owner_headers = _user("email-review-owner")
        reviewer, reviewer_headers = _user("email-reviewer")
        db.session.commit()
        owner_id = owner.id
        reviewer_email = reviewer.email
    workspace_id = _workspace(client, owner_headers, "Email review team")
    _accept(
        client,
        _invite(client, workspace_id, owner_headers, reviewer_email, "reviewer"),
        reviewer_headers,
    )
    with app.app_context():
        action_id = _email_action(owner_id)
    assert client.post(
        f"/api/v1/workspaces/{workspace_id}/review-actions/{action_id}/submit",
        headers=owner_headers,
    ).status_code == 200

    queue_action = client.get(
        f"/api/v1/workspaces/{workspace_id}/review-actions",
        headers=reviewer_headers,
    ).json["actions"][0]
    assert queue_action["action_data"] == {
        "recipient_email": "review-recipient@example.com",
        "subject": "Exact review subject",
        "message_body": "Exact review message body",
    }
    digest = queue_action["content_hash"]
    decision_url = (
        f"/api/v1/workspaces/{workspace_id}/review-actions/{action_id}/decision"
    )
    missing = client.post(
        decision_url,
        headers=reviewer_headers,
        json={"decision": "approve", "reason": "Reviewed exact content."},
    )
    wrong = client.post(
        decision_url,
        headers=reviewer_headers,
        json={
            "decision": "approve",
            "reason": "Reviewed exact content.",
            "acknowledged_content_hash": "0" * 64,
        },
    )
    approved = client.post(
        decision_url,
        headers=reviewer_headers,
        json={
            "decision": "approve",
            "reason": "Reviewed exact content.",
            "acknowledged_content_hash": digest,
        },
    )

    assert missing.status_code == wrong.status_code == 409
    assert approved.status_code == 200
    assert (
        approved.json["action"]["review_decisions"][-1]["data"]
        ["acknowledged_content_hash"]
        == digest
    )


def test_reviewer_rejection_uses_the_existing_cancelled_lifecycle(app, client):
    with app.app_context():
        owner, owner_headers = _user("reject-owner")
        reviewer, reviewer_headers = _user("reject-reviewer")
        db.session.commit()
        owner_id = owner.id
        reviewer_email = reviewer.email
    workspace_id = _workspace(client, owner_headers, "Rejection team")
    _accept(
        client,
        _invite(client, workspace_id, owner_headers, reviewer_email, "reviewer"),
        reviewer_headers,
    )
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


def test_submitting_for_review_requires_a_different_workspace_reviewer(app, client):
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
    assert client.post(f"/api/v1/actions/{action_id}/approve", headers=owner_headers).status_code == 400
    assert client.post(
        f"/api/v1/workspaces/{workspace_id}/review-actions/{action_id}/decision",
        headers=owner_headers,
        json={"decision": "approve", "reason": "I cannot review my own action."},
    ).status_code == 403
    with app.app_context():
        assert db.session.get(UserAction, action_id).approval_status == "PROPOSED"


def test_revoked_reviewer_cannot_see_or_decide_and_action_remains_pending(app, client):
    with app.app_context():
        owner, owner_headers = _user("revoked-review-owner")
        reviewer, reviewer_headers = _user("revoked-reviewer")
        reviewer_email = reviewer.email
        reviewer_id = reviewer.id
        owner_id = owner.id
        db.session.commit()

    workspace_id = _workspace(client, owner_headers, "Revoked review team")
    _accept(
        client,
        _invite(client, workspace_id, owner_headers, reviewer_email, "reviewer"),
        reviewer_headers,
    )
    with app.app_context():
        action_id = _action(owner_id)
        membership_id = WorkspaceMembership.query.filter_by(
            workspace_id=workspace_id,
            user_id=reviewer_id,
        ).one().id
    assert client.post(
        f"/api/v1/workspaces/{workspace_id}/review-actions/{action_id}/submit",
        headers=owner_headers,
    ).status_code == 200
    assert client.delete(
        f"/api/v1/workspaces/{workspace_id}/members/{membership_id}",
        headers=owner_headers,
    ).status_code == 204

    assert client.get(
        f"/api/v1/workspaces/{workspace_id}/review-actions",
        headers=reviewer_headers,
    ).status_code == 404
    assert client.post(
        f"/api/v1/workspaces/{workspace_id}/review-actions/{action_id}/decision",
        headers=reviewer_headers,
        json={"decision": "approve", "reason": "Should no longer be accepted."},
    ).status_code == 404
    with app.app_context():
        assert db.session.get(UserAction, action_id).approval_status == "PROPOSED"


def test_revoking_action_owner_cancels_and_detaches_pending_workspace_actions(
    app,
    client,
):
    with app.app_context():
        owner, owner_headers = _user("revoked-action-owner-manager")
        member, member_headers = _user("revoked-action-owner")
        member_email = member.email
        member_id = member.id
        db.session.commit()

    workspace_id = _workspace(client, owner_headers, "Revoked action owner team")
    _accept(
        client,
        _invite(client, workspace_id, owner_headers, member_email, "member"),
        member_headers,
    )
    with app.app_context():
        action_id = _action(member_id)
        membership_id = WorkspaceMembership.query.filter_by(
            workspace_id=workspace_id,
            user_id=member_id,
        ).one().id

    assert client.post(
        f"/api/v1/workspaces/{workspace_id}/review-actions/{action_id}/submit",
        headers=member_headers,
    ).status_code == 200
    assert client.get(
        f"/api/v1/workspaces/{workspace_id}/review-actions",
        headers=owner_headers,
    ).json["actions"][0]["id"] == action_id

    assert client.delete(
        f"/api/v1/workspaces/{workspace_id}/members/{membership_id}",
        headers=owner_headers,
    ).status_code == 204

    queue = client.get(
        f"/api/v1/workspaces/{workspace_id}/review-actions",
        headers=owner_headers,
    )
    history = client.get(
        f"/api/v1/workspaces/{workspace_id}/review-actions/{action_id}/history",
        headers=owner_headers,
    )
    decision = client.post(
        f"/api/v1/workspaces/{workspace_id}/review-actions/{action_id}/decision",
        headers=owner_headers,
        json={"decision": "approve", "reason": "Must stay inaccessible."},
    )

    assert queue.status_code == 200
    assert queue.json["actions"] == []
    assert history.status_code == decision.status_code == 404
    with app.app_context():
        action = db.session.get(UserAction, action_id)
        assert action.approval_status == "CANCELLED"
        assert action.workspace_id is None
        assert action.audit_trail[-1]["data"] == {
            "workspace_membership_revoked": True,
            "workspace_id": workspace_id,
        }


def test_review_paths_hide_legacy_actions_owned_by_revoked_members(app, client):
    with app.app_context():
        owner, owner_headers = _user("legacy-orphan-manager")
        member, member_headers = _user("legacy-orphan-owner")
        member_email = member.email
        member_id = member.id
        db.session.commit()

    workspace_id = _workspace(client, owner_headers, "Legacy orphan team")
    _accept(
        client,
        _invite(client, workspace_id, owner_headers, member_email, "member"),
        member_headers,
    )
    with app.app_context():
        action_id = _action(member_id)
    assert client.post(
        f"/api/v1/workspaces/{workspace_id}/review-actions/{action_id}/submit",
        headers=member_headers,
    ).status_code == 200
    with app.app_context():
        membership = WorkspaceMembership.query.filter_by(
            workspace_id=workspace_id,
            user_id=member_id,
        ).one()
        membership.revoked_at = datetime.utcnow()
        db.session.commit()

    queue = client.get(
        f"/api/v1/workspaces/{workspace_id}/review-actions",
        headers=owner_headers,
    )
    history = client.get(
        f"/api/v1/workspaces/{workspace_id}/review-actions/{action_id}/history",
        headers=owner_headers,
    )
    decision = client.post(
        f"/api/v1/workspaces/{workspace_id}/review-actions/{action_id}/decision",
        headers=owner_headers,
        json={"decision": "approve", "reason": "Legacy orphan must stay hidden."},
    )

    assert queue.status_code == 200
    assert queue.json["actions"] == []
    assert history.status_code == decision.status_code == 404
    with app.app_context():
        assert db.session.get(UserAction, action_id).approval_status == "PROPOSED"


def test_only_the_first_review_decision_can_win(app, client):
    with app.app_context():
        owner, owner_headers = _user("single-decision-owner")
        first, first_headers = _user("single-decision-first")
        second, second_headers = _user("single-decision-second")
        owner_id = owner.id
        first_email = first.email
        second_email = second.email
        db.session.commit()

    workspace_id = _workspace(client, owner_headers, "Single decision team")
    _accept(
        client,
        _invite(client, workspace_id, owner_headers, first_email, "reviewer"),
        first_headers,
    )
    _accept(
        client,
        _invite(client, workspace_id, owner_headers, second_email, "reviewer"),
        second_headers,
    )
    with app.app_context():
        action_id = _action(owner_id)
    assert client.post(
        f"/api/v1/workspaces/{workspace_id}/review-actions/{action_id}/submit",
        headers=owner_headers,
    ).status_code == 200

    approved = client.post(
        f"/api/v1/workspaces/{workspace_id}/review-actions/{action_id}/decision",
        headers=first_headers,
        json={"decision": "approve", "reason": "First durable decision."},
    )
    rejected = client.post(
        f"/api/v1/workspaces/{workspace_id}/review-actions/{action_id}/decision",
        headers=second_headers,
        json={"decision": "reject", "reason": "Late competing decision."},
    )
    assert approved.status_code == 200
    assert rejected.status_code == 409
    with app.app_context():
        action = db.session.get(UserAction, action_id)
        assert action.approval_status == "APPROVED"
        assert len([
            entry for entry in action.audit_trail
            if (entry.get("data") or {}).get("review_decision")
        ]) == 1
