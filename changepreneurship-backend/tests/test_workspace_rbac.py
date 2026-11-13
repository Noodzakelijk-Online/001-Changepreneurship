from datetime import datetime, timedelta

from src.main import app as flask_app
import pytest

from src.models.assessment import User, UserSession, db
from src.models.workspace import (
    WorkspaceAuditEvent,
    WorkspaceInvitation,
    WorkspaceMembership,
    invitation_email_digest,
)
from src.routes.workspaces import workspaces_bp


if "workspaces" not in flask_app.blueprints:
    flask_app.register_blueprint(workspaces_bp, url_prefix="/api/v1")


def _user(username):
    user = User(username=username, email=f"{username}@example.com", password_hash="hashed")
    db.session.add(user)
    db.session.flush()
    token = f"workspace-{username}-token"
    db.session.add(UserSession(
        user_id=user.id,
        session_token=token,
        expires_at=datetime.utcnow() + timedelta(hours=1),
    ))
    return user, {"Authorization": f"Bearer {token}"}


def _create_workspace(client, headers, name="Founder team"):
    response = client.post("/api/v1/workspaces", headers=headers, json={"name": name})
    assert response.status_code == 201
    return response.get_json()["workspace"]


def _members_by_email(client, workspace_id, headers):
    response = client.get(f"/api/v1/workspaces/{workspace_id}/members", headers=headers)
    assert response.status_code == 200
    return {member["email"]: member for member in response.get_json()["members"]}


def _invite(client, workspace_id, headers, email, role):
    return client.post(
        f"/api/v1/workspaces/{workspace_id}/members", headers=headers,
        json={"email": email, "role": role},
    )


def _accept(client, invite_response, headers):
    return client.post(
        "/api/v1/workspaces/invitations/accept",
        headers=headers,
        json={"invitation_token": invite_response.get_json()["invitation_token"]},
    )


def test_owner_creates_workspace_and_owner_scope_isolated(app, client):
    with app.app_context():
        _owner, owner_headers = _user("workspace-owner")
        _other, other_headers = _user("workspace-outsider")
        db.session.commit()

    workspace = _create_workspace(client, owner_headers)
    assert workspace["role"] == "owner"
    assert client.get(f"/api/v1/workspaces/{workspace['id']}", headers=other_headers).status_code == 404
    response = client.get("/api/v1/workspaces", headers=other_headers)
    assert response.get_json() == {
        "workspaces": [],
        "pagination": {"page": 1, "per_page": 20, "total": 0, "total_pages": 0},
    }


def test_member_and_reviewer_are_read_only(app, client):
    with app.app_context():
        _owner, owner_headers = _user("rbac-owner")
        _member, member_headers = _user("rbac-member")
        _reviewer, reviewer_headers = _user("rbac-reviewer")
        db.session.commit()

    workspace = _create_workspace(client, owner_headers)
    workspace_id = workspace["id"]
    member_invite = _invite(
        client, workspace_id, owner_headers, "rbac-member@example.com", "member"
    )
    reviewer_invite = _invite(
        client, workspace_id, owner_headers, "rbac-reviewer@example.com", "reviewer"
    )
    assert _accept(client, member_invite, member_headers).status_code == 200
    assert _accept(client, reviewer_invite, reviewer_headers).status_code == 200

    members = _members_by_email(client, workspace_id, owner_headers)
    assert client.get(f"/api/v1/workspaces/{workspace_id}", headers=member_headers).status_code == 200
    assert client.get(f"/api/v1/workspaces/{workspace_id}/members", headers=reviewer_headers).status_code == 200
    assert client.post(
        f"/api/v1/workspaces/{workspace_id}/members", headers=member_headers,
        json={"email": "rbac-reviewer@example.com", "role": "reviewer"},
    ).status_code == 403
    assert client.patch(
        f"/api/v1/workspaces/{workspace_id}/members/{members['rbac-member@example.com']['id']}",
        headers=reviewer_headers, json={"role": "reviewer"},
    ).status_code == 403


def test_admin_can_manage_member_roles_but_not_admins(app, client):
    with app.app_context():
        _owner, owner_headers = _user("admin-owner")
        _admin, admin_headers = _user("team-admin")
        _member, _member_headers = _user("managed-member")
        _reviewer, _reviewer_headers = _user("managed-reviewer")
        db.session.commit()

    workspace = _create_workspace(client, owner_headers, "Admin team")
    workspace_id = workspace["id"]
    admin_invite = _invite(
        client, workspace_id, owner_headers, "team-admin@example.com", "admin"
    )
    assert _accept(client, admin_invite, admin_headers).status_code == 200
    member_invite = _invite(
        client, workspace_id, admin_headers, "managed-member@example.com", "member"
    )
    assert _accept(client, member_invite, _member_headers).status_code == 200
    members = _members_by_email(client, workspace_id, owner_headers)
    assert client.patch(
        f"/api/v1/workspaces/{workspace_id}/members/{members['managed-member@example.com']['id']}",
        headers=admin_headers, json={"role": "reviewer"},
    ).status_code == 200
    assert client.post(
        f"/api/v1/workspaces/{workspace_id}/members", headers=admin_headers,
        json={"email": "managed-reviewer@example.com", "role": "admin"},
    ).status_code == 403
    assert client.delete(
        f"/api/v1/workspaces/{workspace_id}/members/{members['team-admin@example.com']['id']}",
        headers=admin_headers,
    ).status_code == 403


def test_owner_can_revoke_and_revoked_member_loses_access(app, client):
    with app.app_context():
        _owner, owner_headers = _user("revoke-owner")
        _member, member_headers = _user("revoke-member")
        db.session.commit()

    workspace = _create_workspace(client, owner_headers, "Revoke team")
    workspace_id = workspace["id"]
    invite = _invite(
        client, workspace_id, owner_headers, "revoke-member@example.com", "member"
    )
    assert _accept(client, invite, member_headers).status_code == 200
    member = _members_by_email(client, workspace_id, owner_headers)["revoke-member@example.com"]
    assert client.delete(
        f"/api/v1/workspaces/{workspace_id}/members/{member['id']}", headers=owner_headers,
    ).status_code == 204
    assert client.get(f"/api/v1/workspaces/{workspace_id}", headers=member_headers).status_code == 404


def test_inviting_existing_or_unknown_email_has_the_same_response(app, client):
    with app.app_context():
        _owner, owner_headers = _user("invite-owner")
        _existing, existing_headers = _user("invite-existing")
        db.session.commit()

    workspace = _create_workspace(client, owner_headers, "Private invitations")
    existing = _invite(
        client, workspace["id"], owner_headers, "invite-existing@example.com", "reviewer"
    )
    unknown = _invite(
        client, workspace["id"], owner_headers, "unknown-person@example.com", "reviewer"
    )

    assert existing.status_code == unknown.status_code == 202
    assert existing.json["message"] == unknown.json["message"] == "Invitation request accepted"
    assert set(existing.json) == set(unknown.json) == {
        "message", "invitation_token", "expires_at", "email_sent",
    }
    assert len(existing.json["invitation_token"]) == len(unknown.json["invitation_token"])
    assert "invite-existing@example.com" not in _members_by_email(
        client, workspace["id"], owner_headers
    )
    assert "unknown-person@example.com" not in _members_by_email(client, workspace["id"], owner_headers)
    assert _accept(client, existing, existing_headers).status_code == 200
    assert "invite-existing@example.com" in _members_by_email(
        client, workspace["id"], owner_headers
    )


def test_pending_invitation_requires_its_token_after_registration_and_events_are_append_only(app, client):
    with app.app_context():
        _owner, owner_headers = _user("durable-invite-owner")
        db.session.commit()

    workspace = _create_workspace(client, owner_headers, "Durable team")
    workspace_id = workspace["id"]
    invite = _invite(
        client, workspace_id, owner_headers, "new-collaborator@example.com", "reviewer"
    )
    assert invite.status_code == 202
    with app.app_context():
        invitation = WorkspaceInvitation.query.filter_by(
            workspace_id=workspace_id,
            email_digest=invitation_email_digest(
                "new-collaborator@example.com",
                app.config["INVITATION_LOOKUP_KEY"],
            ),
        ).one()
        assert invitation.status == "PENDING"
        assert not hasattr(invitation, "email")
        assert WorkspaceMembership.query.filter_by(workspace_id=workspace_id).count() == 1

    registration = client.post("/api/auth/register", json={
        "username": "new-collaborator",
        "email": "new-collaborator@example.com",
        "password": "StrongPassword1!",
    })
    assert registration.status_code == 201
    with app.app_context():
        invitation = WorkspaceInvitation.query.filter_by(workspace_id=workspace_id).one()
        assert invitation.status == "PENDING"
        assert invitation.accepted_by_user_id is None
        assert WorkspaceMembership.query.filter_by(workspace_id=workspace_id).count() == 1

    registration_headers = {
        "Authorization": f"Bearer {registration.json['session_token']}"
    }
    assert _accept(client, invite, owner_headers).status_code == 404
    assert _accept(client, invite, registration_headers).status_code == 200
    with app.app_context():
        invitation = WorkspaceInvitation.query.filter_by(workspace_id=workspace_id).one()
        member = WorkspaceMembership.query.filter_by(
            workspace_id=workspace_id,
            user_id=invitation.accepted_by_user_id,
        ).one()
        assert invitation.status == "ACCEPTED"
        assert member.role == "reviewer"
        event = WorkspaceAuditEvent.query.filter_by(
            workspace_id=workspace_id, event_type="member.invitation_accepted"
        ).one()
        event.event_type = "rewritten"
        with pytest.raises(RuntimeError, match="append-only"):
            db.session.commit()
        db.session.rollback()


def test_accept_invitation_retry_recovers_a_lost_success_response(app, client):
    with app.app_context():
        _owner, owner_headers = _user("retry-invite-owner")
        recipient, recipient_headers = _user("retry-invite-recipient")
        _outsider, outsider_headers = _user("retry-invite-outsider")
        recipient_email = recipient.email
        db.session.commit()

    workspace = _create_workspace(client, owner_headers, "Retry-safe invitation")
    invite = _invite(
        client, workspace["id"], owner_headers, recipient_email, "reviewer"
    )
    token = invite.get_json()["invitation_token"]

    accepted = _accept(client, invite, recipient_headers)
    assert accepted.status_code == 200
    assert accepted.get_json()["already_accepted"] is False

    retry = client.post(
        "/api/v1/workspaces/invitations/accept",
        headers=recipient_headers,
        json={"invitation_token": token},
    )
    assert retry.status_code == 200
    assert retry.get_json()["already_accepted"] is True
    assert retry.get_json()["membership"]["role"] == "reviewer"
    assert client.post(
        "/api/v1/workspaces/invitations/accept",
        headers=outsider_headers,
        json={"invitation_token": token},
    ).status_code == 404

    with app.app_context():
        invitation = WorkspaceInvitation.query.filter_by(
            workspace_id=workspace["id"]
        ).one()
        assert invitation.status == "ACCEPTED"
        assert invitation.token_hash is not None
        assert WorkspaceMembership.query.filter_by(
            workspace_id=workspace["id"],
            user_id=invitation.accepted_by_user_id,
        ).count() == 1
        assert WorkspaceAuditEvent.query.filter_by(
            workspace_id=workspace["id"],
            event_type="member.invitation_accepted",
        ).count() == 1
        invitation.expires_at = datetime.utcnow() - timedelta(seconds=1)
        db.session.commit()

    assert client.post(
        "/api/v1/workspaces/invitations/accept",
        headers=recipient_headers,
        json={"invitation_token": token},
    ).status_code == 404

    with app.app_context():
        invitation = WorkspaceInvitation.query.filter_by(
            workspace_id=workspace["id"]
        ).one()
        assert invitation.status == "ACCEPTED"
        assert invitation.token_hash is None


def test_reinviting_rotates_one_unique_record_and_owner_acceptance_never_downgrades(app, client):
    with app.app_context():
        owner, owner_headers = _user("invite-owner-role")
        owner_email = owner.email
        db.session.commit()

    workspace = _create_workspace(client, owner_headers, "Owner invitation")
    first = _invite(
        client, workspace["id"], owner_headers, owner_email, "member"
    )
    second = _invite(
        client, workspace["id"], owner_headers, owner_email, "reviewer"
    )
    assert first.status_code == second.status_code == 202
    assert first.json["invitation_token"] != second.json["invitation_token"]
    assert _accept(client, first, owner_headers).status_code == 404
    accepted = _accept(client, second, owner_headers)
    assert accepted.status_code == 200
    assert accepted.json["membership"]["role"] == "owner"
    with app.app_context():
        assert WorkspaceInvitation.query.filter_by(workspace_id=workspace["id"]).count() == 1
        assert WorkspaceMembership.query.filter_by(workspace_id=workspace["id"]).count() == 1

    assert _invite(
        client, workspace["id"], owner_headers, "next@example.com", "owner"
    ).status_code == 400
    assert _invite(
        client, workspace["id"], owner_headers, "next@example.com", ["reviewer"]
    ).status_code == 400


def test_expired_invitation_destroys_recipient_digest_and_token_hash(app, client):
    with app.app_context():
        _owner, owner_headers = _user("expired-invite-owner")
        _recipient, recipient_headers = _user("expired-invite-recipient")
        db.session.commit()

    workspace = _create_workspace(client, owner_headers, "Expired invitation")
    invite = _invite(
        client,
        workspace["id"],
        owner_headers,
        "expired-invite-recipient@example.com",
        "member",
    )
    with app.app_context():
        invitation = WorkspaceInvitation.query.filter_by(
            workspace_id=workspace["id"]
        ).one()
        invitation.expires_at = datetime.utcnow() - timedelta(seconds=1)
        db.session.commit()

    assert _accept(client, invite, recipient_headers).status_code == 404
    with app.app_context():
        invitation = WorkspaceInvitation.query.filter_by(
            workspace_id=workspace["id"]
        ).one()
        assert invitation.status == "EXPIRED"
        assert invitation.email_digest is None
        assert invitation.token_hash is None
        assert WorkspaceMembership.query.filter_by(
            workspace_id=workspace["id"]
        ).count() == 1


def test_member_list_and_audit_event_contracts_are_paginated_and_manager_scoped(app, client):
    with app.app_context():
        _owner, owner_headers = _user("audit-owner")
        _member, member_headers = _user("audit-member")
        db.session.commit()
    workspace = _create_workspace(client, owner_headers, "Auditable team")
    workspace_id = workspace["id"]
    invite = _invite(
        client, workspace_id, owner_headers, "audit-member@example.com", "member"
    )
    assert _accept(client, invite, member_headers).status_code == 200

    members = client.get(f"/api/v1/workspaces/{workspace_id}/members?per_page=1", headers=owner_headers)
    assert members.status_code == 200
    assert len(members.json["members"]) == 1
    assert members.json["pagination"] == {"page": 1, "per_page": 1, "total": 2, "total_pages": 2}
    assert client.get(f"/api/v1/workspaces/{workspace_id}/audit-events", headers=member_headers).status_code == 403
    events = client.get(f"/api/v1/workspaces/{workspace_id}/audit-events?per_page=1", headers=owner_headers)
    assert events.status_code == 200
    assert events.json["events"][0]["event_type"] == "member.invitation_accepted"
    assert events.json["pagination"]["total"] == 3
