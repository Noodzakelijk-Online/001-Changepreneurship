from datetime import datetime, timedelta

from src.main import app as flask_app
from src.models.assessment import User, UserSession, db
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


def test_owner_creates_workspace_and_owner_scope_isolated(app, client):
    with app.app_context():
        _owner, owner_headers = _user("workspace-owner")
        _other, other_headers = _user("workspace-outsider")
        db.session.commit()

    workspace = _create_workspace(client, owner_headers)
    assert workspace["role"] == "owner"
    assert client.get(f"/api/v1/workspaces/{workspace['id']}", headers=other_headers).status_code == 404
    assert client.get("/api/v1/workspaces", headers=other_headers).get_json() == {"workspaces": []}


def test_member_and_reviewer_are_read_only(app, client):
    with app.app_context():
        _owner, owner_headers = _user("rbac-owner")
        _member, member_headers = _user("rbac-member")
        _reviewer, reviewer_headers = _user("rbac-reviewer")
        db.session.commit()

    workspace = _create_workspace(client, owner_headers)
    workspace_id = workspace["id"]
    assert _invite(client, workspace_id, owner_headers, "rbac-member@example.com", "member").status_code == 202
    assert _invite(client, workspace_id, owner_headers, "rbac-reviewer@example.com", "reviewer").status_code == 202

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
    assert _invite(client, workspace_id, owner_headers, "team-admin@example.com", "admin").status_code == 202
    assert _invite(client, workspace_id, admin_headers, "managed-member@example.com", "member").status_code == 202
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
    assert _invite(client, workspace_id, owner_headers, "revoke-member@example.com", "member").status_code == 202
    member = _members_by_email(client, workspace_id, owner_headers)["revoke-member@example.com"]
    assert client.delete(
        f"/api/v1/workspaces/{workspace_id}/members/{member['id']}", headers=owner_headers,
    ).status_code == 204
    assert client.get(f"/api/v1/workspaces/{workspace_id}", headers=member_headers).status_code == 404


def test_inviting_existing_or_unknown_email_has_the_same_response(app, client):
    with app.app_context():
        _owner, owner_headers = _user("invite-owner")
        _existing, _existing_headers = _user("invite-existing")
        db.session.commit()

    workspace = _create_workspace(client, owner_headers, "Private invitations")
    existing = _invite(
        client, workspace["id"], owner_headers, "invite-existing@example.com", "reviewer"
    )
    unknown = _invite(
        client, workspace["id"], owner_headers, "unknown-person@example.com", "reviewer"
    )

    assert existing.status_code == unknown.status_code == 202
    assert existing.get_json() == unknown.get_json() == {"message": "Invitation request accepted"}
    assert "invite-existing@example.com" in _members_by_email(client, workspace["id"], owner_headers)
    assert "unknown-person@example.com" not in _members_by_email(client, workspace["id"], owner_headers)
