"""Authenticated workspace and membership APIs."""
from datetime import datetime

from flask import Blueprint, jsonify, request
from sqlalchemy import select

from src.models.assessment import User, db
from src.models.workspace import WORKSPACE_ROLES, Workspace, WorkspaceMembership
from src.utils.auth import verify_session_token


workspaces_bp = Blueprint("workspaces", __name__)


def _current_user():
    user, _session, error, status = verify_session_token()
    if error:
        return None, (jsonify(error), status)
    return user, None


def _workspace_membership(workspace_id, user_id):
    return db.session.scalar(
        select(WorkspaceMembership).where(
            WorkspaceMembership.workspace_id == workspace_id,
            WorkspaceMembership.user_id == user_id,
            WorkspaceMembership.revoked_at.is_(None),
        )
    )


def _workspace_for_member(workspace_id, user_id):
    workspace = db.session.get(Workspace, workspace_id)
    membership = _workspace_membership(workspace_id, user_id)
    # Return 404 for an inaccessible workspace to avoid disclosing its existence.
    return (workspace, membership) if workspace and membership else (None, None)


def _can_manage(actor, target_role=None):
    if actor.role == "owner":
        return target_role != "owner"
    return actor.role == "admin" and target_role in {"member", "reviewer"}


def _name_from_request(data):
    name = data.get("name") if isinstance(data, dict) else None
    if not isinstance(name, str) or not (name := name.strip()):
        return None
    return name[:120]


@workspaces_bp.route("/workspaces", methods=["POST"])
def create_workspace():
    user, failure = _current_user()
    if failure:
        return failure
    name = _name_from_request(request.get_json(silent=True) or {})
    if not name:
        return jsonify({"error": "name is required"}), 400

    workspace = Workspace(name=name, owner_id=user.id)
    db.session.add(workspace)
    db.session.flush()
    membership = WorkspaceMembership(workspace_id=workspace.id, user_id=user.id, role="owner")
    db.session.add(membership)
    db.session.commit()
    return jsonify({"workspace": workspace.to_dict(membership)}), 201


@workspaces_bp.route("/workspaces", methods=["GET"])
def list_workspaces():
    user, failure = _current_user()
    if failure:
        return failure
    memberships = db.session.scalars(
        select(WorkspaceMembership)
        .where(WorkspaceMembership.user_id == user.id, WorkspaceMembership.revoked_at.is_(None))
        .order_by(WorkspaceMembership.created_at.desc())
    ).all()
    return jsonify({"workspaces": [entry.workspace.to_dict(entry) for entry in memberships]})


@workspaces_bp.route("/workspaces/<int:workspace_id>", methods=["GET"])
def get_workspace(workspace_id):
    user, failure = _current_user()
    if failure:
        return failure
    workspace, membership = _workspace_for_member(workspace_id, user.id)
    if not workspace:
        return jsonify({"error": "Workspace not found"}), 404
    return jsonify({"workspace": workspace.to_dict(membership)})


@workspaces_bp.route("/workspaces/<int:workspace_id>/members", methods=["GET"])
def list_members(workspace_id):
    user, failure = _current_user()
    if failure:
        return failure
    workspace, _membership = _workspace_for_member(workspace_id, user.id)
    if not workspace:
        return jsonify({"error": "Workspace not found"}), 404
    members = db.session.scalars(
        select(WorkspaceMembership)
        .where(WorkspaceMembership.workspace_id == workspace.id, WorkspaceMembership.revoked_at.is_(None))
        .order_by(WorkspaceMembership.created_at)
    ).all()
    return jsonify({"members": [member.to_dict() for member in members]})


@workspaces_bp.route("/workspaces/<int:workspace_id>/members", methods=["POST"])
def invite_member(workspace_id):
    user, failure = _current_user()
    if failure:
        return failure
    workspace, actor = _workspace_for_member(workspace_id, user.id)
    if not workspace:
        return jsonify({"error": "Workspace not found"}), 404

    data = request.get_json(silent=True) or {}
    email = data.get("email")
    role = data.get("role", "member")
    if not isinstance(email, str) or not email.strip():
        return jsonify({"error": "email is required"}), 400
    if role not in WORKSPACE_ROLES or role == "owner":
        return jsonify({"error": "role must be admin, member, or reviewer"}), 400
    if not _can_manage(actor, role):
        return jsonify({"error": "Insufficient workspace permission"}), 403

    invited_user = db.session.scalar(select(User).where(User.email == email.strip().lower()))
    if invited_user:
        membership = db.session.scalar(
            select(WorkspaceMembership).where(
                WorkspaceMembership.workspace_id == workspace.id,
                WorkspaceMembership.user_id == invited_user.id,
            )
        )
        if not membership:
            db.session.add(WorkspaceMembership(
                workspace_id=workspace.id,
                user_id=invited_user.id,
                role=role,
            ))
        elif not membership.is_active:
            membership.role = role
            membership.revoked_at = None
        db.session.commit()

    # The response is intentionally identical whether an account exists.
    return jsonify({"message": "Invitation request accepted"}), 202


@workspaces_bp.route("/workspaces/<int:workspace_id>/members/<int:member_id>", methods=["PATCH"])
def update_member(workspace_id, member_id):
    user, failure = _current_user()
    if failure:
        return failure
    workspace, actor = _workspace_for_member(workspace_id, user.id)
    if not workspace:
        return jsonify({"error": "Workspace not found"}), 404
    target = db.session.scalar(
        select(WorkspaceMembership).where(
            WorkspaceMembership.id == member_id,
            WorkspaceMembership.workspace_id == workspace.id,
            WorkspaceMembership.revoked_at.is_(None),
        )
    )
    if not target:
        return jsonify({"error": "Member not found"}), 404
    role = (request.get_json(silent=True) or {}).get("role")
    if role not in WORKSPACE_ROLES or role == "owner":
        return jsonify({"error": "role must be admin, member, or reviewer"}), 400
    if target.user_id == actor.user_id or not _can_manage(actor, target.role) or not _can_manage(actor, role):
        return jsonify({"error": "Insufficient workspace permission"}), 403
    target.role = role
    db.session.commit()
    return jsonify({"member": target.to_dict()})


@workspaces_bp.route("/workspaces/<int:workspace_id>/members/<int:member_id>", methods=["DELETE"])
def revoke_member(workspace_id, member_id):
    user, failure = _current_user()
    if failure:
        return failure
    workspace, actor = _workspace_for_member(workspace_id, user.id)
    if not workspace:
        return jsonify({"error": "Workspace not found"}), 404
    target = db.session.scalar(
        select(WorkspaceMembership).where(
            WorkspaceMembership.id == member_id,
            WorkspaceMembership.workspace_id == workspace.id,
            WorkspaceMembership.revoked_at.is_(None),
        )
    )
    if not target:
        return jsonify({"error": "Member not found"}), 404
    if target.user_id == actor.user_id or not _can_manage(actor, target.role):
        return jsonify({"error": "Insufficient workspace permission"}), 403
    target.revoked_at = datetime.utcnow()
    db.session.commit()
    return "", 204
