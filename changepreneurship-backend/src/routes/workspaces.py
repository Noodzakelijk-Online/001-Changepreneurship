"""Authenticated workspace and membership APIs."""
import hashlib
import secrets
from datetime import datetime, timedelta

from flask import Blueprint, jsonify, request
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from src.models.assessment import db, lock_user_rows_for_update
from src.models.user_action import UserAction
from src.models.workspace import (
    INVITATION_STATUSES,
    WORKSPACE_ROLES,
    Workspace,
    WorkspaceAuditEvent,
    WorkspaceInvitation,
    WorkspaceMembership,
    invitation_email_digest,
)
from src.services.auth_service import AuthService
from src.services.user_action_service import UserActionService
from src.utils.auth import verify_session_token
from src.utils.limiter import authenticated_user_or_ip, limiter


workspaces_bp = Blueprint("workspaces", __name__)
_MAX_PAGE_SIZE = 100
_INVITATION_TTL_DAYS = 30


def _current_user():
    user, _session, error, status = verify_session_token()
    if error:
        return None, (jsonify(error), status)
    return user, None


def _workspace_membership(workspace_id, user_id, *, for_update=False):
    statement = (
        select(WorkspaceMembership).where(
            WorkspaceMembership.workspace_id == workspace_id,
            WorkspaceMembership.user_id == user_id,
            WorkspaceMembership.revoked_at.is_(None),
        )
    )
    if for_update:
        statement = statement.with_for_update()
    return db.session.scalar(statement)


def _workspace_for_member(workspace_id, user_id, *, for_update=False):
    workspace = db.session.get(Workspace, workspace_id)
    membership = _workspace_membership(workspace_id, user_id, for_update=for_update)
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


def _page_args(default_per_page=20):
    try:
        page = max(1, int(request.args.get("page", 1)))
    except (TypeError, ValueError):
        page = 1
    try:
        per_page = int(request.args.get("per_page", request.args.get("limit", default_per_page)))
    except (TypeError, ValueError):
        per_page = default_per_page
    return page, max(1, min(per_page, _MAX_PAGE_SIZE))


def _page_payload(page, per_page, total):
    return {
        "page": page,
        "per_page": per_page,
        "total": total,
        "total_pages": (total + per_page - 1) // per_page if total else 0,
    }


def _audit_event(workspace_id, event_type, *, actor_user_id=None, subject_user_id=None, payload=None):
    """Keep collaboration history immutable and free of raw invitation emails."""
    db.session.add(WorkspaceAuditEvent(
        workspace_id=workspace_id,
        event_type=event_type,
        actor_user_id=actor_user_id,
        subject_user_id=subject_user_id,
        payload=payload or {},
    ))


@workspaces_bp.route("/workspaces", methods=["POST"])
@limiter.limit("20 per hour", key_func=authenticated_user_or_ip)
def create_workspace():
    user, failure = _current_user()
    if failure:
        return failure
    name = _name_from_request(request.get_json(silent=True) or {})
    if not name:
        return jsonify({"error": "name is required"}), 400

    lock_user_rows_for_update({user.id})
    workspace = Workspace(name=name, owner_id=user.id)
    db.session.add(workspace)
    db.session.flush()
    membership = WorkspaceMembership(workspace_id=workspace.id, user_id=user.id, role="owner")
    db.session.add(membership)
    _audit_event(workspace.id, "workspace.created", actor_user_id=user.id, subject_user_id=user.id)
    db.session.commit()
    return jsonify({"workspace": workspace.to_dict(membership)}), 201


@workspaces_bp.route("/workspaces", methods=["GET"])
@limiter.limit("120 per hour", key_func=authenticated_user_or_ip)
def list_workspaces():
    user, failure = _current_user()
    if failure:
        return failure
    page, per_page = _page_args()
    filters = (
        WorkspaceMembership.user_id == user.id,
        WorkspaceMembership.revoked_at.is_(None),
    )
    statement = (
        select(WorkspaceMembership)
        .options(joinedload(WorkspaceMembership.workspace))
        .where(*filters)
        .order_by(WorkspaceMembership.created_at.desc(), WorkspaceMembership.id.desc())
    )
    total = db.session.scalar(
        select(func.count()).select_from(WorkspaceMembership).where(*filters)
    ) or 0
    page = min(page, max(1, (total + per_page - 1) // per_page))
    memberships = db.session.scalars(statement.offset((page - 1) * per_page).limit(per_page)).all()
    return jsonify({
        "workspaces": [entry.workspace.to_dict(entry) for entry in memberships],
        "pagination": _page_payload(page, per_page, total),
    })


@workspaces_bp.route("/workspaces/<int:workspace_id>", methods=["GET"])
@limiter.limit("120 per hour", key_func=authenticated_user_or_ip)
def get_workspace(workspace_id):
    user, failure = _current_user()
    if failure:
        return failure
    workspace, membership = _workspace_for_member(workspace_id, user.id)
    if not workspace:
        return jsonify({"error": "Workspace not found"}), 404
    return jsonify({"workspace": workspace.to_dict(membership)})


@workspaces_bp.route("/workspaces/<int:workspace_id>/members", methods=["GET"])
@limiter.limit("120 per hour", key_func=authenticated_user_or_ip)
def list_members(workspace_id):
    user, failure = _current_user()
    if failure:
        return failure
    workspace, _membership = _workspace_for_member(workspace_id, user.id)
    if not workspace:
        return jsonify({"error": "Workspace not found"}), 404
    page, per_page = _page_args()
    filters = (
        WorkspaceMembership.workspace_id == workspace.id,
        WorkspaceMembership.revoked_at.is_(None),
    )
    statement = (
        select(WorkspaceMembership)
        .options(joinedload(WorkspaceMembership.user))
        .where(*filters)
        .order_by(WorkspaceMembership.created_at, WorkspaceMembership.id)
    )
    total = db.session.scalar(
        select(func.count()).select_from(WorkspaceMembership).where(*filters)
    ) or 0
    page = min(page, max(1, (total + per_page - 1) // per_page))
    members = db.session.scalars(statement.offset((page - 1) * per_page).limit(per_page)).all()
    return jsonify({
        "members": [member.to_dict() for member in members],
        "pagination": _page_payload(page, per_page, total),
    })


@workspaces_bp.route("/workspaces/<int:workspace_id>/members", methods=["POST"])
@limiter.limit("30 per hour", key_func=authenticated_user_or_ip)
def invite_member(workspace_id):
    user, failure = _current_user()
    if failure:
        return failure
    lock_user_rows_for_update({user.id})
    workspace, actor = _workspace_for_member(workspace_id, user.id, for_update=True)
    if not workspace:
        return jsonify({"error": "Workspace not found"}), 404

    data = request.get_json(silent=True) or {}
    email = data.get("email")
    role = data.get("role", "member")
    if not isinstance(email, str) or not email.strip():
        return jsonify({"error": "email is required"}), 400
    normalized_email = email.strip().casefold()
    if not AuthService.validate_email(normalized_email):
        return jsonify({"error": "Invalid email format"}), 400
    if not isinstance(role, str) or role not in WORKSPACE_ROLES or role == "owner":
        return jsonify({"error": "role must be admin, member, or reviewer"}), 400
    if not _can_manage(actor, role):
        return jsonify({"error": "Insufficient workspace permission"}), 403

    email_digest = invitation_email_digest(normalized_email)
    invitation = db.session.scalar(
        select(WorkspaceInvitation)
        .where(
            WorkspaceInvitation.workspace_id == workspace.id,
            WorkspaceInvitation.email_digest == email_digest,
        )
        .with_for_update()
    )
    now = datetime.utcnow()
    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    if not invitation:
        candidate = WorkspaceInvitation(
            workspace_id=workspace.id,
            email_digest=email_digest,
            token_hash=token_hash,
            role=role,
            invited_by_user_id=user.id,
            expires_at=now + timedelta(days=_INVITATION_TTL_DAYS),
        )
        try:
            with db.session.begin_nested():
                db.session.add(candidate)
                db.session.flush()
            invitation = candidate
        except IntegrityError:
            # Another request inserted the same workspace/email pair while the
            # initial lookup found no row. Lock and rotate that durable record.
            invitation = db.session.scalar(
                select(WorkspaceInvitation)
                .where(
                    WorkspaceInvitation.workspace_id == workspace.id,
                    WorkspaceInvitation.email_digest == email_digest,
                )
                .with_for_update()
            )
            if invitation is None:
                raise
    invitation.email_digest = email_digest
    invitation.token_hash = token_hash
    invitation.role = role
    invitation.status = "PENDING"
    invitation.invited_by_user_id = user.id
    invitation.accepted_by_user_id = None
    invitation.expires_at = now + timedelta(days=_INVITATION_TTL_DAYS)
    _audit_event(
        workspace.id,
        "member.invited",
        actor_user_id=user.id,
        payload={"role": role},
    )
    db.session.commit()

    from src.services.platform_email_service import PlatformEmailService
    invite_url = f"{PlatformEmailService.public_base_url()}/workspaces/invitations/accept?token={raw_token}"
    delivery = PlatformEmailService.send_email(
        to_email=normalized_email,
        subject=f"You have been invited to workspace '{workspace.name}'",
        text_body=(
            f"Hi,\n\n"
            f"You have been invited to collaborate on the '{workspace.name}' workspace "
            f"in Changepreneurship as {role}.\n\n"
            f"Accept your invitation here:\n{invite_url}\n\n"
            f"This invitation expires in {_INVITATION_TTL_DAYS} days.\n"
        ),
        category="workspace_invitation",
    )

    # There is no account lookup: existing and not-yet-registered recipients
    # have the same durable, token-bound flow and observable side effects.
    return jsonify({
        "message": "Invitation request accepted",
        "invitation_token": raw_token,
        "expires_at": invitation.expires_at.isoformat(),
        "email_sent": bool(delivery.get("delivered")),
    }), 202


@workspaces_bp.route("/workspaces/invitations/accept", methods=["POST"])
@limiter.limit("30 per hour", key_func=authenticated_user_or_ip)
def accept_invitation():
    user, failure = _current_user()
    if failure:
        return failure
    token = (request.get_json(silent=True) or {}).get("invitation_token")
    if not isinstance(token, str) or not 32 <= len(token) <= 256:
        return jsonify({"error": "A valid invitation token is required"}), 400

    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    invitation_ref = db.session.execute(
        select(WorkspaceInvitation.id, WorkspaceInvitation.workspace_id)
        .where(WorkspaceInvitation.token_hash == token_hash)
    ).first()
    if not invitation_ref:
        return jsonify({"error": "Invitation is invalid or no longer available"}), 404

    lock_user_rows_for_update({user.id})
    # Keep lock order consistent with member update/revocation: membership
    # before invitation. This avoids a self-invitation accept/reinvite deadlock.
    membership = db.session.scalar(
        select(WorkspaceMembership)
        .where(
            WorkspaceMembership.workspace_id == invitation_ref.workspace_id,
            WorkspaceMembership.user_id == user.id,
        )
        .with_for_update()
    )
    invitation = db.session.scalar(
        select(WorkspaceInvitation)
        .where(
            WorkspaceInvitation.id == invitation_ref.id,
            WorkspaceInvitation.token_hash == token_hash,
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    now = datetime.utcnow()
    if not invitation:
        return jsonify({"error": "Invitation is invalid or no longer available"}), 404
    if invitation.status == "ACCEPTED":
        if invitation.expires_at <= now:
            # The retained one-way hash is only a bounded recovery window for
            # a lost success response, not a permanent alternate credential.
            invitation.token_hash = None
            db.session.commit()
            return jsonify({"error": "Invitation is invalid or no longer available"}), 404
        if (
            invitation.accepted_by_user_id != user.id
            or membership is None
            or not membership.is_active
        ):
            return jsonify({"error": "Invitation is invalid or no longer available"}), 404
        return jsonify({
            "workspace": invitation.workspace.to_dict(membership),
            "membership": membership.to_dict(),
            "already_accepted": True,
        }), 200
    if invitation.status != "PENDING" or invitation.expires_at <= now:
        if invitation.status == "PENDING":
            invitation.status = "EXPIRED"
            invitation.email_digest = None
            invitation.token_hash = None
            db.session.commit()
        return jsonify({"error": "Invitation is invalid or no longer available"}), 404

    expected_digest = invitation_email_digest(user.email)
    if not secrets.compare_digest(invitation.email_digest, expected_digest):
        return jsonify({"error": "Invitation is invalid or no longer available"}), 404

    if membership is None:
        membership = WorkspaceMembership(
            workspace_id=invitation.workspace_id,
            user_id=user.id,
            role=invitation.role,
        )
        db.session.add(membership)
    elif not membership.is_active:
        membership.role = invitation.role
        membership.revoked_at = None
    # Never downgrade or silently rewrite an existing active role, including
    # the workspace owner's role.
    invitation.status = "ACCEPTED"
    invitation.accepted_by_user_id = user.id
    invitation.email_digest = None
    # Retain only the one-way hash so a lost 200 response can be retried by the
    # same authenticated recipient without creating another membership/event.
    _audit_event(
        invitation.workspace_id,
        "member.invitation_accepted",
        actor_user_id=user.id,
        subject_user_id=user.id,
        payload={"role": membership.role},
    )
    db.session.commit()
    return jsonify({
        "workspace": invitation.workspace.to_dict(membership),
        "membership": membership.to_dict(),
        "already_accepted": False,
    }), 200


@workspaces_bp.route("/workspaces/<int:workspace_id>/members/<int:member_id>", methods=["PATCH"])
@limiter.limit("60 per hour", key_func=authenticated_user_or_ip)
def update_member(workspace_id, member_id):
    user, failure = _current_user()
    if failure:
        return failure
    workspace, actor = _workspace_for_member(workspace_id, user.id)
    if not workspace:
        return jsonify({"error": "Workspace not found"}), 404
    target_user_id = db.session.scalar(
        select(WorkspaceMembership.user_id).where(
            WorkspaceMembership.id == member_id,
            WorkspaceMembership.workspace_id == workspace.id,
            WorkspaceMembership.revoked_at.is_(None),
        )
    )
    lock_user_rows_for_update({user.id, target_user_id})
    workspace, actor = _workspace_for_member(workspace_id, user.id, for_update=True)
    if not workspace:
        return jsonify({"error": "Workspace not found"}), 404
    target = db.session.scalar(
        select(WorkspaceMembership).where(
            WorkspaceMembership.id == member_id,
            WorkspaceMembership.workspace_id == workspace.id,
            WorkspaceMembership.revoked_at.is_(None),
        ).with_for_update()
    )
    if not target:
        return jsonify({"error": "Member not found"}), 404
    role = (request.get_json(silent=True) or {}).get("role")
    if not isinstance(role, str) or role not in WORKSPACE_ROLES or role == "owner":
        return jsonify({"error": "role must be admin, member, or reviewer"}), 400
    if target.user_id == actor.user_id or not _can_manage(actor, target.role) or not _can_manage(actor, role):
        return jsonify({"error": "Insufficient workspace permission"}), 403
    target.role = role
    _audit_event(
        workspace.id, "member.role_changed", actor_user_id=user.id, subject_user_id=target.user_id,
        payload={"role": role},
    )
    db.session.commit()
    return jsonify({"member": target.to_dict()})


@workspaces_bp.route("/workspaces/<int:workspace_id>/members/<int:member_id>", methods=["DELETE"])
@limiter.limit("60 per hour", key_func=authenticated_user_or_ip)
def revoke_member(workspace_id, member_id):
    user, failure = _current_user()
    if failure:
        return failure
    workspace, actor = _workspace_for_member(workspace_id, user.id)
    if not workspace:
        return jsonify({"error": "Workspace not found"}), 404
    target_user_id = db.session.scalar(
        select(WorkspaceMembership.user_id).where(
            WorkspaceMembership.id == member_id,
            WorkspaceMembership.workspace_id == workspace.id,
            WorkspaceMembership.revoked_at.is_(None),
        )
    )
    lock_user_rows_for_update({user.id, target_user_id})
    workspace, actor = _workspace_for_member(workspace_id, user.id, for_update=True)
    if not workspace:
        return jsonify({"error": "Workspace not found"}), 404
    target = db.session.scalar(
        select(WorkspaceMembership).where(
            WorkspaceMembership.id == member_id,
            WorkspaceMembership.workspace_id == workspace.id,
            WorkspaceMembership.revoked_at.is_(None),
        ).with_for_update()
    )
    if not target:
        return jsonify({"error": "Member not found"}), 404
    if target.user_id == actor.user_id or not _can_manage(actor, target.role):
        return jsonify({"error": "Insufficient workspace permission"}), 403
    target.revoked_at = datetime.utcnow()
    cancelled_actions = 0
    owned_actions = db.session.scalars(
        select(UserAction)
        .where(
            UserAction.workspace_id == workspace.id,
            UserAction.user_id == target.user_id,
        )
        .with_for_update()
    ).all()
    for action in owned_actions:
        if UserActionService.cancel_for_workspace_membership_revocation(
            action,
            workspace_id=workspace.id,
            actor=f"user:{user.id}",
        ):
            cancelled_actions += 1
    invitation = db.session.scalar(
        select(WorkspaceInvitation).where(
            WorkspaceInvitation.workspace_id == workspace.id,
            WorkspaceInvitation.email_digest
            == invitation_email_digest(target.user.email),
        ).with_for_update()
    )
    if invitation and invitation.status in INVITATION_STATUSES - {"REVOKED"}:
        invitation.status = "REVOKED"
        invitation.email_digest = None
        invitation.token_hash = None
    _audit_event(
        workspace.id,
        "member.revoked",
        actor_user_id=user.id,
        subject_user_id=target.user_id,
        payload={"cancelled_action_count": cancelled_actions},
    )
    db.session.commit()
    return "", 204


@workspaces_bp.route("/workspaces/<int:workspace_id>/audit-events", methods=["GET"])
@limiter.limit("120 per hour", key_func=authenticated_user_or_ip)
def list_audit_events(workspace_id):
    user, failure = _current_user()
    if failure:
        return failure
    workspace, membership = _workspace_for_member(workspace_id, user.id)
    if not workspace:
        return jsonify({"error": "Workspace not found"}), 404
    if membership.role not in {"owner", "admin"}:
        return jsonify({"error": "Workspace manager permission required"}), 403
    page, per_page = _page_args()
    statement = (
        select(WorkspaceAuditEvent)
        .where(WorkspaceAuditEvent.workspace_id == workspace.id)
        .order_by(WorkspaceAuditEvent.id.desc())
    )
    total = db.session.scalar(
        select(func.count())
        .select_from(WorkspaceAuditEvent)
        .where(WorkspaceAuditEvent.workspace_id == workspace.id)
    ) or 0
    page = min(page, max(1, (total + per_page - 1) // per_page))
    events = db.session.scalars(statement.offset((page - 1) * per_page).limit(per_page)).all()
    return jsonify({
        "events": [event.to_dict() for event in events],
        "pagination": _page_payload(page, per_page, total),
    })
