"""Workspace-scoped human review queue for actions requiring approval."""
from flask import Blueprint, jsonify, request
from sqlalchemy import func, select

from src.models.assessment import db, lock_user_rows_for_update
from src.models.user_action import REQUIRES_APPROVAL, UserAction
from src.models.workspace import Workspace, WorkspaceAuditEvent, WorkspaceMembership
from src.services.user_action_service import (
    ActionPayloadAcknowledgementError,
    UserActionService,
)
from src.services.action_venture_binding import ActionVentureBindingError
from src.utils.auth import verify_session_token
from src.utils.limiter import authenticated_user_or_ip, limiter


review_queue_bp = Blueprint("review_queue", __name__)
_REVIEWER_ROLES = frozenset({"owner", "admin", "reviewer"})
_REVIEWABLE_STATUSES = ("PROPOSED", "REVIEWED")  # REVIEWED is legacy-compatible.
_MAX_PAGE_SIZE = 100


def _current_user():
    user, _session, error, status = verify_session_token()
    if error:
        return None, (jsonify(error), status)
    return user, None


def _membership(workspace_id, user_id, *, for_update=False):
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


def _workspace_and_membership(workspace_id, user_id, *, for_update=False):
    workspace = db.session.get(Workspace, workspace_id)
    membership = _membership(workspace_id, user_id, for_update=for_update)
    # Avoid exposing a workspace's existence to non-members.
    return (workspace, membership) if workspace and membership else (None, None)


def _reviewer_membership(workspace_id, user_id, *, for_update=False):
    workspace, membership = _workspace_and_membership(
        workspace_id, user_id, for_update=for_update
    )
    if not workspace:
        return None, None, (jsonify({"error": "Workspace not found"}), 404)
    if membership.role not in _REVIEWER_ROLES:
        return None, None, (jsonify({"error": "Reviewer permission required"}), 403)
    return workspace, membership, None


def _active_action_owner_ids(workspace_id):
    return select(WorkspaceMembership.user_id).where(
        WorkspaceMembership.workspace_id == workspace_id,
        WorkspaceMembership.revoked_at.is_(None),
    )


def _page_size():
    try:
        requested = int(request.args.get("limit", 50))
    except (TypeError, ValueError):
        requested = 50
    return max(1, min(requested, _MAX_PAGE_SIZE))


def _page_args():
    try:
        page = max(1, int(request.args.get("page", 1)))
    except (TypeError, ValueError):
        page = 1
    return page, _page_size()


def _page_payload(page, per_page, total):
    return {
        "page": page,
        "per_page": per_page,
        "total": total,
        "total_pages": (total + per_page - 1) // per_page if total else 0,
    }


def _audit_event(workspace_id, event_type, *, actor_user_id, subject_user_id=None, payload=None):
    db.session.add(WorkspaceAuditEvent(
        workspace_id=workspace_id,
        event_type=event_type,
        actor_user_id=actor_user_id,
        subject_user_id=subject_user_id,
        payload=payload or {},
    ))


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
@limiter.limit("60 per hour", key_func=authenticated_user_or_ip)
def submit_for_review(workspace_id, action_id):
    """Let an action owner opt a pending personal action into one workspace queue."""
    user, failure = _current_user()
    if failure:
        return failure
    lock_user_rows_for_update({user.id})
    workspace, _membership = _workspace_and_membership(
        workspace_id, user.id, for_update=True
    )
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
    _audit_event(
        workspace.id, "review.submitted", actor_user_id=user.id, subject_user_id=user.id,
        payload={"action_id": action.id},
    )
    db.session.commit()
    return jsonify({"action": _action_payload(action)}), 200


@review_queue_bp.route("/workspaces/<int:workspace_id>/review-actions", methods=["GET"])
@limiter.limit("120 per hour", key_func=authenticated_user_or_ip)
def list_review_actions(workspace_id):
    user, failure = _current_user()
    if failure:
        return failure
    _workspace, _membership, failure = _reviewer_membership(workspace_id, user.id)
    if failure:
        return failure

    page, limit = _page_args()
    statement = (
        select(UserAction)
        .where(
            UserAction.workspace_id == workspace_id,
            UserAction.action_type.in_(REQUIRES_APPROVAL),
            UserAction.approval_status.in_(_REVIEWABLE_STATUSES),
            UserAction.user_id.in_(_active_action_owner_ids(workspace_id)),
        )
        .order_by(UserAction.proposed_at.asc(), UserAction.id.asc())
    )
    total = db.session.scalar(select(func.count()).select_from(statement.subquery())) or 0
    actions = db.session.scalars(statement.offset((page - 1) * limit).limit(limit)).all()
    return jsonify({
        "actions": [_action_payload(action) for action in actions],
        "limit": limit,
        "pagination": _page_payload(page, limit, total),
    })


@review_queue_bp.route("/workspaces/<int:workspace_id>/review-actions/<int:action_id>/history", methods=["GET"])
@limiter.limit("120 per hour", key_func=authenticated_user_or_ip)
def review_history(workspace_id, action_id):
    user, failure = _current_user()
    if failure:
        return failure
    _workspace, _membership, failure = _reviewer_membership(workspace_id, user.id)
    if failure:
        return failure
    action = db.session.scalar(
        select(UserAction)
        .where(
            UserAction.id == action_id,
            UserAction.workspace_id == workspace_id,
            UserAction.user_id.in_(_active_action_owner_ids(workspace_id)),
        )
    )
    if not action:
        return jsonify({"error": "Action not found"}), 404
    return jsonify({"decisions": _decision_history(action)})


@review_queue_bp.route("/workspaces/<int:workspace_id>/review-actions/<int:action_id>/decision", methods=["POST"])
@limiter.limit("60 per hour", key_func=authenticated_user_or_ip)
def decide_review_action(workspace_id, action_id):
    user, failure = _current_user()
    if failure:
        return failure
    _workspace, membership, failure = _reviewer_membership(workspace_id, user.id)
    if failure:
        return failure
    action_owner_id = db.session.scalar(
        select(UserAction.user_id).where(
            UserAction.id == action_id,
            UserAction.workspace_id == workspace_id,
            UserAction.user_id.in_(_active_action_owner_ids(workspace_id)),
        )
    )
    if action_owner_id is None:
        return jsonify({"error": "Action not found"}), 404
    lock_user_rows_for_update({user.id, action_owner_id})
    _workspace, membership, failure = _reviewer_membership(
        workspace_id, user.id, for_update=True
    )
    if failure:
        return failure
    action = db.session.scalar(
        select(UserAction)
        .where(
            UserAction.id == action_id,
            UserAction.workspace_id == workspace_id,
            UserAction.user_id.in_(_active_action_owner_ids(workspace_id)),
        )
        .with_for_update()
    )
    if not action:
        return jsonify({"error": "Action not found"}), 404
    if action.user_id == user.id:
        return jsonify({"error": "An action owner cannot review their own action"}), 403
    if not action.requires_approval() or action.approval_status not in _REVIEWABLE_STATUSES:
        return jsonify({"error": "Action is no longer reviewable"}), 409

    data = request.get_json(silent=True)
    if data is None:
        data = {}
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object"}), 400
    decision = data.get("decision")
    reason = data.get("reason")
    if not isinstance(decision, str) or decision not in {"approve", "reject"}:
        return jsonify({"error": "decision must be approve or reject"}), 400
    if not isinstance(reason, str) or not (reason := reason.strip()):
        return jsonify({"error": "reason is required"}), 400

    actor = f"user:{user.id}"
    try:
        applied = UserActionService.apply_workspace_review_decision(
            action,
            decision=decision,
            reason=reason,
            workspace_id=workspace_id,
            reviewer_role=membership.role,
            actor=actor,
            acknowledged_content_hash=data.get("acknowledged_content_hash"),
        )
    except ActionVentureBindingError:
        db.session.rollback()
        return jsonify({
            'error': 'The venture linked to this action needs review before approval.',
            'error_code': 'ACTION_VENTURE_BINDING_INVALID',
        }), 409
    except ActionPayloadAcknowledgementError:
        return jsonify({
            "error": (
                "Review the current email recipient, subject, and message "
                "before approving"
            ),
            "error_code": "ACTION_PAYLOAD_ACKNOWLEDGEMENT_REQUIRED",
        }), 409
    if not applied:
        return jsonify({"error": "Action is no longer reviewable"}), 409
    _audit_event(
        workspace_id, "review.approved" if decision == "approve" else "review.rejected",
        actor_user_id=user.id, subject_user_id=action.user_id,
        payload={"action_id": action.id, "reviewer_role": membership.role},
    )
    db.session.commit()
    return jsonify({"action": _action_payload(action)}), 200
