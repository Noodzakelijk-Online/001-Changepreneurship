"""Routes for codable MVP logic requirements.

These endpoints expose the document-derived policy models/services without
requiring real external integrations. They are meant for backend testing and for a
future frontend action-review/admin view.
"""

import logging
from datetime import datetime

from flask import Blueprint, jsonify, request

from src.models.assessment import db
from src.models.mvp_infrastructure import FounderReadinessProfile, UserAction
from src.models.mvp_logic import (
    ActionOutcome,
    BenchmarkEvent,
    CostEstimate,
    EvidenceRecord,
    UserFitAssessment,
)
from src.models.venture import Venture
from src.models.vos_records import AssumptionRecord
from src.services.mvp_policies import (
    AIBoundaryPolicy,
    AssumptionPolicy,
    BlockerPolicy,
    ConnectionModeService,
    CostEstimateService,
    EvidencePolicy,
    FounderTypeClassifier,
    OutcomeService,
    PermissionPolicyService,
    ProfessionalReviewService,
    SpendingCapService,
    UserFitClassifier,
    venture_record_id_for,
)
from src.utils.auth import verify_session_token
from src.utils.public_error import public_error_message

mvp_logic_bp = Blueprint("mvp_logic", __name__)
logger = logging.getLogger(__name__)
_MAX_DATABASE_INTEGER_ID = 2_147_483_647
_MAX_PAGE_SIZE = 100
_PERMISSION_POLICY_ERRORS = frozenset({
    "permission_scope must be a supported string",
    "execution_mode must be a supported string",
    "allowed_operations must be a list",
    "allowed_operations must contain supported strings",
    "allowed_operations exceed the selected permission_scope",
    "external_execute requires an external-effect permission_scope",
    "external action types require an external-effect permission policy",
    "follow_up mode requires follow_up permission_scope",
    "draft_only mode cannot allow execution or external operations",
})
_SPENDING_CAP_ERRORS = frozenset({
    "amount must be a non-negative finite number",
    "billed_price must be a non-negative finite number",
})
_PROFESSIONAL_REVIEW_ERRORS = frozenset({
    "text must be a string",
    f"text must be at most {ProfessionalReviewService.MAX_TEXT_LENGTH} characters",
    "action_type must be a string",
    (
        "action_type must be at most "
        f"{ProfessionalReviewService.MAX_ACTION_TYPE_LENGTH} characters"
    ),
})
_CONNECTION_MODE_ERRORS = frozenset({
    "connection_mode must be a supported string",
    "connection_mode exceeds current live connection capability",
    "explanation must be a string",
    (
        "explanation must be at most "
        f"{ConnectionModeService.MAX_EXPLANATION_LENGTH} characters"
    ),
})


def _policy_failure(user_id: int, operation: str, error: Exception):
    db.session.rollback()
    logger.error(
        "MVP policy operation failed user_id=%s operation=%s error_type=%s",
        user_id,
        operation,
        type(error).__name__,
    )
    return jsonify({
        "error": "Policy operation failed",
        "error_code": "POLICY_OPERATION_FAILED",
    }), 500


def _current_user_or_error():
    user, session, error, status = verify_session_token()
    if error:
        return None, (jsonify(error), status)
    return user, None


def _action_or_404(action_id: int, user_id: int):
    action = UserAction.query.filter_by(id=action_id, user_id=user_id).first()
    if not action:
        return None, (jsonify({"error": "Action not found"}), 404)
    return action, None


def _paginate_collection(query, collection_key, *order_by):
    """Return the established bounded collection contract."""
    try:
        page = max(int(request.args.get("page", 1)), 1)
    except (TypeError, ValueError):
        page = 1
    try:
        per_page = min(
            max(int(request.args.get("per_page", 20)), 1),
            _MAX_PAGE_SIZE,
        )
    except (TypeError, ValueError):
        per_page = 20

    total = query.count()
    pages = (total + per_page - 1) // per_page
    page = min(page, pages) if pages else 1
    records = (
        query.order_by(*order_by)
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return {
        collection_key: [record.to_dict() for record in records],
        "count": total,
        "page": page,
        "per_page": per_page,
        "pages": pages,
        "has_next": page < pages,
        "has_previous": page > 1,
    }


def _optional_positive_integer_or_error(field_name: str, value):
    if value is None:
        return None, None
    if isinstance(value, int) and not isinstance(value, bool):
        normalized_id = value
    elif isinstance(value, str) and value.isascii() and value.isdigit():
        try:
            normalized_id = int(value)
        except ValueError:
            return None, (
                jsonify({"error": f"{field_name} must be a positive integer"}),
                400,
            )
    else:
        return None, (
            jsonify({"error": f"{field_name} must be a positive integer"}),
            400,
        )
    if normalized_id <= 0 or normalized_id > _MAX_DATABASE_INTEGER_ID:
        return None, (
            jsonify({"error": f"{field_name} must be a positive integer"}),
            400,
        )
    return normalized_id, None


def _owned_venture_id_or_error(user_id: int, value):
    """Normalize an optional venture id and reject non-owned resources."""
    venture_id, error_response = _optional_positive_integer_or_error(
        "venture_id", value
    )
    if error_response or venture_id is None:
        return venture_id, error_response
    if not Venture.query.filter_by(id=venture_id, user_id=user_id).first():
        return None, (jsonify({"error": "Venture not found"}), 404)
    return venture_id, None


def _owned_action_id_or_error(user_id: int, value):
    """Normalize an optional action id and reject non-owned resources."""
    action_id, error_response = _optional_positive_integer_or_error(
        "action_id", value
    )
    if error_response or action_id is None:
        return action_id, error_response
    action, error_response = _action_or_404(action_id, user_id)
    if error_response:
        return None, error_response
    return action.id, None


@mvp_logic_bp.route("/blocker-message", methods=["POST"])
def create_blocker_message():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    data = request.get_json() or {}
    message = BlockerPolicy().message(
        blocked_action=data.get("blocked_action") or "unsafe action",
        reason=data.get("reason") or "A platform safety rule requires this action to be delayed.",
        risk_explanation=data.get("risk_explanation") or "Proceeding now may create avoidable harm or unreliable progress.",
        unlock_condition=data.get("unlock_condition") or "Resolve the blocker and provide enough evidence to proceed.",
        blocker_category=data.get("blocker_category") or "market_demand_or_evidence_quality",
        severity=data.get("severity") or "warning",
        allowed_actions=data.get("allowed_actions") or None,
    )
    return jsonify({"success": True, "blocker_message": {**message.to_dict(), "user_facing_message": message.user_facing_message}})


@mvp_logic_bp.route("/evidence", methods=["POST"])
def create_evidence():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    data = request.get_json() or {}
    claim = data.get("claim")
    if not isinstance(claim, str) or not claim.strip():
        return jsonify({"error": "claim is required"}), 400
    venture_id, error_response = _owned_venture_id_or_error(user.id, data.get("venture_id"))
    if error_response:
        return error_response
    record = EvidencePolicy().create_evidence(
        user_id=user.id,
        venture_id=venture_id,
        claim=claim,
        evidence_type=data.get("evidence_type") or "general",
        source=data.get("source"),
        evidence_strength=data.get("evidence_strength") or "assumption",
        confidence=data.get("confidence") or "low",
        metadata=data.get("metadata") or {},
    )
    return jsonify({"success": True, "evidence": record.to_dict()}), 201


@mvp_logic_bp.route("/evidence", methods=["GET"])
def list_evidence():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    venture_id, error_response = _owned_venture_id_or_error(
        user.id, request.args.get("venture_id")
    )
    if error_response:
        return error_response
    query = EvidenceRecord.query.filter_by(user_id=user.id)
    if venture_id:
        query = query.filter_by(venture_id=venture_id)
    return jsonify({
        "success": True,
        **_paginate_collection(
            query,
            "evidence",
            EvidenceRecord.created_at.desc(),
            EvidenceRecord.id.desc(),
        ),
    })


@mvp_logic_bp.route("/evidence/guard-claim", methods=["POST"])
def guard_claim():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    data = request.get_json() or {}
    claim_text = data.get("claim_text", "")
    required_strength = data.get("required_strength", "partial_validation")
    if not isinstance(claim_text, str):
        return jsonify({"error": "claim_text must be a string"}), 400
    if (
        not isinstance(required_strength, str)
        or required_strength not in EvidencePolicy.STRENGTH_ORDER
    ):
        return jsonify({"error": "required_strength is invalid"}), 400
    venture_id, error_response = _owned_venture_id_or_error(user.id, data.get("venture_id"))
    if error_response:
        return error_response
    result = EvidencePolicy().guard_claim(
        user_id=user.id,
        venture_id=venture_id,
        claim_text=claim_text,
        required_strength=required_strength,
    )
    return jsonify({"success": True, "guard": result})


@mvp_logic_bp.route("/assumptions", methods=["POST"])
def create_assumption():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    data = request.get_json() or {}
    if not data.get("assumption_text"):
        return jsonify({"error": "assumption_text is required"}), 400
    venture_id, error_response = _owned_venture_id_or_error(user.id, data.get("venture_id"))
    if error_response:
        return error_response
    assumption = AssumptionPolicy().create_assumption(
        user_id=user.id,
        venture_id=venture_id,
        assumption_text=data["assumption_text"],
        category=data.get("category") or "general",
        risk_level=data.get("risk_level") or "medium",
    )
    return jsonify({"success": True, "assumption": assumption.to_dict()}), 201


@mvp_logic_bp.route("/assumptions", methods=["GET"])
def list_assumptions():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    venture_id, error_response = _owned_venture_id_or_error(
        user.id, request.args.get("venture_id")
    )
    if error_response:
        return error_response
    query = AssumptionRecord.query.filter_by(user_id=user.id)
    if venture_id:
        query = query.filter_by(
            venture_id=venture_record_id_for(venture_id, user_id=user.id)
        )
    return jsonify({
        "success": True,
        **_paginate_collection(
            query,
            "assumptions",
            AssumptionRecord.created_at.desc(),
            AssumptionRecord.id.desc(),
        ),
    })


@mvp_logic_bp.route("/assumptions/<int:assumption_id>/validation-action", methods=["POST"])
def assumption_validation_action(assumption_id):
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    assumption = AssumptionRecord.query.filter_by(id=assumption_id, user_id=user.id).first()
    if not assumption:
        return jsonify({"error": "Assumption not found"}), 404
    payload = AssumptionPolicy().validation_action_payload(assumption)
    return jsonify({"success": True, "validation_action_payload": payload})


@mvp_logic_bp.route("/founder-type", methods=["POST"])
def classify_founder_type():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    data = request.get_json() or {}
    venture_id, error_response = _owned_venture_id_or_error(user.id, data.get("venture_id"))
    if error_response:
        return error_response
    profile = FounderReadinessProfile.query.filter_by(
        user_id=user.id, venture_id=venture_id
    ).first()
    if not profile:
        return jsonify({"error": "Readiness profile required"}), 400
    result = FounderTypeClassifier().classify(profile)
    profile.founder_type = result["founder_type"]
    db.session.commit()
    return jsonify({"success": True, "founder_type": result})


@mvp_logic_bp.route("/user-fit", methods=["POST"])
def classify_user_fit():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    data = request.get_json() or {}
    venture_id, error_response = _owned_venture_id_or_error(user.id, data.get("venture_id"))
    if error_response:
        return error_response
    assessment = UserFitClassifier().classify_from_text(
        user_id=user.id,
        venture_id=venture_id,
        text=data.get("text") or "",
    )
    return jsonify({"success": True, "user_fit": assessment.to_dict()}), 201


@mvp_logic_bp.route("/user-fit", methods=["GET"])
def list_user_fit():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    return jsonify({
        "success": True,
        **_paginate_collection(
            UserFitAssessment.query.filter_by(user_id=user.id),
            "user_fit_assessments",
            UserFitAssessment.created_at.desc(),
            UserFitAssessment.id.desc(),
        ),
    })


@mvp_logic_bp.route("/actions/<int:action_id>/permission-policy", methods=["POST"])
def create_action_permission(action_id):
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    action, error_response = _action_or_404(action_id, user.id)
    if error_response:
        return error_response
    data = request.get_json() or {}
    try:
        policy = PermissionPolicyService().create_for_action(
            action=action,
            permission_scope=data.get("permission_scope", "prepare"),
            execution_mode=data.get("execution_mode", "manual"),
            allowed_operations=data.get("allowed_operations"),
        )
    except ValueError as exc:
        logger.warning(
            "Permission policy rejected user_id=%s action_id=%s error_type=%s",
            user.id,
            action_id,
            type(exc).__name__,
        )
        return jsonify({
            "error": public_error_message(
                exc,
                _PERMISSION_POLICY_ERRORS,
                "Invalid permission policy",
            ),
            "error_code": "INVALID_PERMISSION_POLICY",
        }), 400
    except Exception as exc:
        return _policy_failure(user.id, "create_permission_policy", exc)
    return jsonify({"success": True, "permission_policy": policy.to_dict()}), 201


@mvp_logic_bp.route("/actions/<int:action_id>/can-execute", methods=["GET"])
def can_execute_action(action_id):
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    action, error_response = _action_or_404(action_id, user.id)
    if error_response:
        return error_response
    return jsonify({
        "success": True,
        "execution_check": PermissionPolicyService().can_execute(
            action,
            operation=request.args.get("operation") or "execute",
        ),
    })


@mvp_logic_bp.route("/actions/<int:action_id>/outcome", methods=["POST"])
def record_action_outcome(action_id):
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    action, error_response = _action_or_404(action_id, user.id)
    if error_response:
        return error_response
    data = request.get_json() or {}
    follow_up = None
    if data.get("next_follow_up_at"):
        follow_up = datetime.fromisoformat(data["next_follow_up_at"])
    outcome = OutcomeService().record(
        action=action,
        outcome_status=data.get("outcome_status") or "completed",
        outcome_summary=data.get("outcome_summary"),
        next_recommended_action_type=data.get("next_recommended_action_type"),
        next_follow_up_at=follow_up,
    )
    return jsonify({"success": True, "outcome": outcome.to_dict()}), 201


@mvp_logic_bp.route("/actions/<int:action_id>/outcomes", methods=["GET"])
def list_action_outcomes(action_id):
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    action, error_response = _action_or_404(action_id, user.id)
    if error_response:
        return error_response
    return jsonify({
        "success": True,
        **_paginate_collection(
            ActionOutcome.query.filter_by(action_id=action.id, user_id=user.id),
            "outcomes",
            ActionOutcome.created_at.desc(),
            ActionOutcome.id.desc(),
        ),
    })


@mvp_logic_bp.route("/benchmark-events", methods=["GET"])
def list_benchmark_events():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    return jsonify({
        "success": True,
        **_paginate_collection(
            BenchmarkEvent.query.filter_by(user_id=user.id),
            "benchmark_events",
            BenchmarkEvent.created_at.desc(),
            BenchmarkEvent.id.desc(),
        ),
    })


@mvp_logic_bp.route("/cost-estimates", methods=["POST"])
def create_cost_estimate():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    data = request.get_json() or {}
    venture_id, error_response = _owned_venture_id_or_error(user.id, data.get("venture_id"))
    if error_response:
        return error_response
    action_id, error_response = _owned_action_id_or_error(
        user.id, data.get("action_id")
    )
    if error_response:
        return error_response
    direct_cost = float(data.get("estimated_direct_cost") or 0)
    estimate = CostEstimateService().create_estimate(
        user_id=user.id,
        venture_id=venture_id,
        action_id=action_id,
        estimated_direct_cost=direct_cost,
        currency=data.get("currency") or "EUR",
    )
    return jsonify({"success": True, "cost_estimate": estimate.to_dict()}), 201


@mvp_logic_bp.route("/cost-estimates", methods=["GET"])
def list_cost_estimates():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    return jsonify({
        "success": True,
        **_paginate_collection(
            CostEstimate.query.filter_by(user_id=user.id),
            "cost_estimates",
            CostEstimate.created_at.desc(),
            CostEstimate.id.desc(),
        ),
    })


@mvp_logic_bp.route("/spending-caps", methods=["POST"])
def create_spending_cap():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    data = request.get_json() or {}
    venture_id, error_response = _owned_venture_id_or_error(user.id, data.get("venture_id"))
    if error_response:
        return error_response
    try:
        cap = SpendingCapService().create_cap(
            user_id=user.id,
            venture_id=venture_id,
            amount=data.get("amount", 0),
            cap_type=data.get("cap_type") or "per_action",
            currency=data.get("currency") or "EUR",
        )
    except ValueError as exc:
        logger.warning(
            "Spending cap rejected user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )
        return jsonify({
            "error": public_error_message(
                exc,
                _SPENDING_CAP_ERRORS,
                "Invalid spending cap",
            ),
            "error_code": "INVALID_SPENDING_CAP",
        }), 400
    except Exception as exc:
        return _policy_failure(user.id, "create_spending_cap", exc)
    return jsonify({"success": True, "spending_cap": cap.to_dict()}), 201


@mvp_logic_bp.route("/spending-caps/check", methods=["POST"])
def check_spending_cap():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    data = request.get_json() or {}
    venture_id, error_response = _owned_venture_id_or_error(user.id, data.get("venture_id"))
    if error_response:
        return error_response
    try:
        result = SpendingCapService().check_per_action_cap(
            user_id=user.id,
            venture_id=venture_id,
            billed_price=data.get("billed_price", 0),
        )
    except ValueError as exc:
        logger.warning(
            "Spending cap check rejected user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )
        return jsonify({
            "error": public_error_message(
                exc,
                _SPENDING_CAP_ERRORS,
                "Invalid spending cap check",
            ),
            "error_code": "INVALID_SPENDING_CAP_CHECK",
        }), 400
    except Exception as exc:
        return _policy_failure(user.id, "check_spending_cap", exc)
    return jsonify({"success": True, "spending_cap_check": result})


@mvp_logic_bp.route("/ai-boundary/evaluate-action", methods=["POST"])
def evaluate_ai_action():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    data = request.get_json() or {}
    venture_id, error_response = _owned_venture_id_or_error(user.id, data.get("venture_id"))
    if error_response:
        return error_response
    result = AIBoundaryPolicy().evaluate_generated_action(
        user_id=user.id,
        action_payload=data.get("action_payload") or {},
        venture_id=venture_id,
    )
    return jsonify({"success": True, "ai_boundary_check": result})


@mvp_logic_bp.route("/professional-review/detect", methods=["POST"])
def detect_professional_review():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    data = request.get_json() or {}
    venture_id, error_response = _owned_venture_id_or_error(user.id, data.get("venture_id"))
    if error_response:
        return error_response
    try:
        requirements = ProfessionalReviewService().detect_and_create(
            user_id=user.id,
            venture_id=venture_id,
            text=data.get("text", ""),
            action_type=data.get("action_type"),
        )
    except ValueError as exc:
        logger.warning(
            "Professional review detection rejected user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )
        return jsonify({
            "error": public_error_message(
                exc,
                _PROFESSIONAL_REVIEW_ERRORS,
                "Invalid professional review request",
            ),
            "error_code": "INVALID_PROFESSIONAL_REVIEW_REQUEST",
        }), 400
    except Exception as exc:
        return _policy_failure(user.id, "detect_professional_review", exc)
    return jsonify({"success": True, "requirements": [req.to_dict() for req in requirements]})


@mvp_logic_bp.route("/professional-review/check", methods=["POST"])
def check_professional_review():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    data = request.get_json() or {}
    venture_id, error_response = _owned_venture_id_or_error(user.id, data.get("venture_id"))
    if error_response:
        return error_response
    try:
        result = ProfessionalReviewService().is_satisfied_for_action(
            user_id=user.id,
            venture_id=venture_id,
            action_type=data.get("action_type", "general"),
        )
    except ValueError as exc:
        logger.warning(
            "Professional review check rejected user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )
        return jsonify({
            "error": public_error_message(
                exc,
                _PROFESSIONAL_REVIEW_ERRORS,
                "Invalid professional review check",
            ),
            "error_code": "INVALID_PROFESSIONAL_REVIEW_CHECK",
        }), 400
    except Exception as exc:
        return _policy_failure(user.id, "check_professional_review", exc)
    return jsonify({"success": True, "professional_review_check": result})


@mvp_logic_bp.route("/connection-mode", methods=["POST"])
def set_connection_mode():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object"}), 400
    venture_id, error_response = _owned_venture_id_or_error(user.id, data.get("venture_id"))
    if error_response:
        return error_response
    mode_value = data.get("connection_mode", "manual_mode")
    if mode_value is None:
        mode_value = "manual_mode"
    try:
        mode = ConnectionModeService().set_mode(
            user_id=user.id,
            venture_id=venture_id,
            mode=mode_value,
            explanation=data.get("explanation"),
        )
    except ValueError as exc:
        logger.warning(
            "Connection mode rejected user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )
        return jsonify({
            "error": public_error_message(
                exc,
                _CONNECTION_MODE_ERRORS,
                "Invalid connection mode",
            ),
            "error_code": "INVALID_CONNECTION_MODE",
        }), 400
    except Exception as exc:
        return _policy_failure(user.id, "set_connection_mode", exc)
    return jsonify({"success": True, "connection_mode": mode.to_dict()}), 201


@mvp_logic_bp.route("/connection-mode", methods=["GET"])
def get_connection_mode():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    venture_id, error_response = _owned_venture_id_or_error(
        user.id, request.args.get("venture_id")
    )
    if error_response:
        return error_response
    try:
        mode = ConnectionModeService().current_mode(
            user_id=user.id,
            venture_id=venture_id,
        )
    except Exception as exc:
        return _policy_failure(user.id, "get_connection_mode", exc)
    return jsonify({"success": True, "connection_mode": mode})
