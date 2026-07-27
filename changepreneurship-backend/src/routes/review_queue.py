"""Workspace-scoped human review queue for actions requiring approval."""
from flask import Blueprint, jsonify, request
from sqlalchemy import select

from src.models.assessment import db
from src.models.user_action import REQUIRES_APPROVAL, UserAction
from src.models.workspace import Workspace, WorkspaceMembership
from src.utils.auth import verify_session_token


review_queue_bp = Blueprint("review_queue", __name__)
_REVIEWER_ROLES = frozenset({"owner", "admin", "reviewer"})
_REVIEWABLE_STATUSES = ("PROPOSED", "REVIEWED")  # REVIEWED is legacy-compatible.
_MAX_PAGE_SIZE = 100


def _current_user():
    user, _session, error, status = verify_session_token()
    if error:
        return None, (jsonify(error), status)
    return user, None


def _membership(workspace_id, user_id):
    return db.session.scalar(
        select(WorkspaceMembership).where(
            WorkspaceMembership.workspace_id == workspace_id,
            WorkspaceMembership.user_id == user_id,
            WorkspaceMembership.revoked_at.is_(None),
        )
    )


def _workspace_and_membership(workspace_id, user_id):
    workspace = db.session.get(Workspace, workspace_id)
    membership = _membership(workspace_id, user_id)
    # Avoid exposing a workspace's existence to non-members.
    return (workspace, membership) if workspace and membership else (None, None)


def _reviewer_membership(workspace_id, user_id):
    workspace, membership = _workspace_and_membership(workspace_id, user_id)
    if not workspace:
        return None, None, (jsonify({"error": "Workspace not found"}), 404)
    if membership.role not in _REVIEWER_ROLES:
        return None, None, (jsonify({"error": "Reviewer permission required"}), 403)
    return workspace, membership, None


def _page_size():
    try:
        requested = int(request.args.get("limit", 50))
    except (TypeError, ValueError):
        requested = 50
    return max(1, min(requested, _MAX_PAGE_SIZE))


def _decision_history(action):
    return [
        entry for entry in (action.audit_trail or [])
        if (entry.get("data") or {}).get("review_decision") in {"approve", "reject"}
    ]


def _action_payload(action):
    payload = action.to_dict()
    payload["review_decisions"] = _decision_history(action)
    return payload


@review_queue_bp.route("/workspaces/<int:workspace_id>/review-actions/<int:action_id>/submit", methods=["POST"])
def submit_for_review(workspace_id, action_id):
    """Let an action owner opt a pending personal action into one workspace queue."""
    user, failure = _current_user()
    if failure:
        return failure
    workspace, _membership = _workspace_and_membership(workspace_id, user.id)
    if not workspace:
        return jsonify({"error": "Workspace not found"}), 404

    action = db.session.scalar(
        select(UserAction).where(UserAction.id == action_id).with_for_update()
    )
    if not action or action.user_id != user.id:
        return jsonify({"error": "Action not found"}), 404
    if not action.requires_approval() or action.approval_status not in _REVIEWABLE_STATUSES:
        return jsonify({"error": "Action is not reviewable"}), 409
    if action.workspace_id and action.workspace_id != workspace.id:
        return jsonify({"error": "Action is already assigned to another workspace"}), 409

    action.workspace_id = workspace.id
    db.session.commit()
    return jsonify({"action": _action_payload(action)}), 200


@review_queue_bp.route("/workspaces/<int:workspace_id>/review-actions", methods=["GET"])
def list_review_actions(workspace_id):
    user, failure = _current_user()
    if failure:
        return failure
    _workspace, _membership, failure = _reviewer_membership(workspace_id, user.id)
    if failure:
        return failure

    limit = _page_size()
    actions = db.session.scalars(
        select(UserAction)
        .where(
            UserAction.workspace_id == workspace_id,
            UserAction.action_type.in_(REQUIRES_APPROVAL),
            UserAction.approval_status.in_(_REVIEWABLE_STATUSES),
        )
        .order_by(UserAction.proposed_at.asc(), UserAction.id.asc())
        .limit(limit)
    ).all()
    return jsonify({"actions": [_action_payload(action) for action in actions], "limit": limit})


@review_queue_bp.route("/workspaces/<int:workspace_id>/review-actions/<int:action_id>/history", methods=["GET"])
def review_history(workspace_id, action_id):
    user, failure = _current_user()
    if failure:
        return failure
    _workspace, _membership, failure = _reviewer_membership(workspace_id, user.id)
    if failure:
        return failure
    action = db.session.scalar(
        select(UserAction)
        .where(UserAction.id == action_id, UserAction.workspace_id == workspace_id)
    )
    if not action:
        return jsonify({"error": "Action not found"}), 404
    return jsonify({"decisions": _decision_history(action)})


@review_queue_bp.route("/workspaces/<int:workspace_id>/review-actions/<int:action_id>/decision", methods=["POST"])
def decide_review_action(workspace_id, action_id):
    user, failure = _current_user()
    if failure:
        return failure
    _workspace, membership, failure = _reviewer_membership(workspace_id, user.id)
    if failure:
        return failure
    action = db.session.scalar(
        select(UserAction)
        .where(UserAction.id == action_id, UserAction.workspace_id == workspace_id)
        .with_for_update()
    )
    if not action:
        return jsonify({"error": "Action not found"}), 404
    if not action.requires_approval() or action.approval_status not in _REVIEWABLE_STATUSES:
        return jsonify({"error": "Action is no longer reviewable"}), 409

    data = request.get_json(silent=True) or {}
    decision = data.get("decision")
    reason = data.get("reason")
    if decision not in {"approve", "reject"}:
        return jsonify({"error": "decision must be approve or reject"}), 400
    if not isinstance(reason, str) or not (reason := reason.strip()):
        return jsonify({"error": "reason is required"}), 400

    audit_data = {
        "review_decision": decision,
        "reason": reason[:1000],
        "workspace_id": workspace_id,
        "reviewer_role": membership.role,
    }
    actor = f"user:{user.id}"
    target_status = "APPROVED" if decision == "approve" else "CANCELLED"
    if not action.transition(target_status, actor=actor, data=audit_data):
        return jsonify({"error": "Action is no longer reviewable"}), 409
    if decision == "reject":
        action.rejection_reason = reason[:1000]
    db.session.commit()
    return jsonify({"action": _action_payload(action)}), 200
