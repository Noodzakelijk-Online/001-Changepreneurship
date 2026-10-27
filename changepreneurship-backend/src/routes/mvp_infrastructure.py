"""MVP infrastructure API routes.

These routes expose the first diagnosis-to-action loop without real external
integrations yet:

1. Create/update a structured readiness profile.
2. Run the rule-based path decision engine.
3. Turn a decision into a proposed UserAction.
4. Approve/edit/reject/cancel/mock-execute the action.
5. Expose one canonical journey state for the MVP user experience.
"""

import logging
import math
import os
from datetime import datetime
from flask import Blueprint, jsonify, request

from src.models.assessment import db
from src.models.data_consent_log import (
    ALL_CATEGORIES,
    LEGAL_BASIS_CONSENT,
    LEGAL_BASIS_CONTRACT,
    REQUIRED_FOR_SERVICE,
    DataConsentLog,
    record_consent as record_canonical_consent,
)
from src.models.mvp_infrastructure import (
    ExternalConnection,
    VentureReadinessSnapshot,
    PhaseGate,
    UserAction,
    Venture,
)
from src.models.user_action import UserAction as CanonicalUserAction
from src.services.assessment_to_mvp_adapter import AssessmentToMVPAdapter
from src.services.mvp_journey_orchestrator import MVPJourneyOrchestrator
from src.services.path_decision_engine import PathDecisionEngine
from src.services.user_action_service import UserActionService, UserFitActionBlocked
from src.utils.auth import verify_session_token
from src.utils.production_config import is_production_environment
from src.utils.readiness_payloads import ReadinessDataError, validate_dimension_updates

mvp_bp = Blueprint("mvp_infrastructure", __name__)
logger = logging.getLogger(__name__)
_MAX_DATABASE_INTEGER_ID = 2_147_483_647
_MAX_PAGE_SIZE = 100


def _mock_features_enabled() -> bool:
    return (
        not is_production_environment()
        and os.getenv('ENABLE_TEST_HELPERS', 'false').lower() in {'1', 'true', 'yes'}
    )


def _current_user_or_error():
    user, session, error, status = verify_session_token()
    if error:
        return None, (jsonify(error), status)
    return user, None


def _get_user_action_or_404(action_id: int, user_id: int):
    action = UserAction.query.filter_by(id=action_id, user_id=user_id).first()
    if not action:
        return None, (jsonify({"error": "Action not found"}), 404)
    return action, None


def _legacy_action_mutation_retired():
    return jsonify({
        "error": "Legacy action mutations are retired; use /api/v1/actions.",
        "error_code": "LEGACY_ACTION_MUTATION_RETIRED",
    }), 410


def _owned_reference_or_404(model, user_id: int, value, label: str):
    if value is None:
        return None, None
    if isinstance(value, int) and not isinstance(value, bool):
        record_id = value
    elif (
        isinstance(value, str)
        and value.isascii()
        and value.isdigit()
        and len(value) <= len(str(_MAX_DATABASE_INTEGER_ID))
    ):
        record_id = int(value)
    else:
        record_id = 0
    record = None
    if 0 < record_id <= _MAX_DATABASE_INTEGER_ID:
        record = model.query.filter_by(id=record_id, user_id=user_id).first()
    if record is None:
        return None, (jsonify({"error": f"{label} not found"}), 404)
    return record, None


def _propose_canonical_mvp_action(
    *,
    user_id: int,
    venture_id: int | None,
    action_type: str,
    title: str,
    description: str | None = None,
    proposed_content: dict | None = None,
    external_platform: str | None = None,
    external_account_id: int | None = None,
    estimated_cost: float | None = None,
    source: str = 'mvp_journey',
):
    """Create MVP recommendations through the single canonical action service."""
    action_data = {
        'recommended_action_payload': proposed_content or {},
    }
    if venture_id is not None:
        action_data['mvp_venture_id'] = venture_id
    if external_account_id is not None:
        action_data['mvp_external_account_id'] = external_account_id
    if estimated_cost is not None:
        action_data['mvp_estimated_cost'] = estimated_cost
    service = UserActionService()
    try:
        return service.propose_action(
            user_id=user_id,
            action_type=action_type,
            action_data=action_data,
            rationale=description or '',
            external_platform=external_platform,
            title=title,
            source=source,
        )
    except ValueError:
        retry = service.find_retry_action(user_id, action_type, action_data)
        if retry:
            return retry
        raise


def _founder_action_summary(action):
    """Return only the founder-visible action summary from an internal record."""
    if action is None:
        return None
    data = action.to_dict()
    return {
        "id": data.get("id"),
        "title": data.get("title"),
        "approval_status": data.get("approval_status"),
    }


def _founder_next_step_summary(decision):
    """Keep rule-engine diagnostics and framework outputs on the server."""
    return {
        "title": decision.recommended_action_title or "Review your next step",
        "message": (
            "Your latest information has been connected to your venture. "
            "Review this suggestion before deciding whether to act."
        ),
        "blocked": decision.blocker_status != "open",
    }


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


@mvp_bp.route("/journey-state", methods=["GET", "POST"])
def get_journey_state():
    """Return the canonical MVP user journey state.

    This is the product-level endpoint the frontend can use to show:
    - where the user is now;
    - what is blocked or risky;
    - what evidence/assumptions exist;
    - what the next safe action is;
    - whether mentor routing is appropriate.
    """
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response

    data = request.get_json(silent=True) or {}
    venture_value = data.get("venture_id")
    if venture_value is None:
        venture_value = request.args.get("venture_id")
    venture, error_response = _owned_reference_or_404(
        Venture, user.id, venture_value, "Venture"
    )
    if error_response:
        return error_response
    venture_id = venture.id if venture else None
    create_action = bool(data.get("create_action", False) or request.args.get("create_action") == "true")

    try:
        state = MVPJourneyOrchestrator().get_state(
            user_id=user.id,
            venture_id=venture_id,
            country=data.get("country") or request.args.get("country"),
            region=data.get("region") or request.args.get("region"),
            venture_type=data.get("venture_type") or request.args.get("venture_type"),
            create_action=create_action,
        )
        return jsonify({"success": True, "journey_state": _founder_journey_view(state)})
    except UserFitActionBlocked:
        db.session.rollback()
        return jsonify({
            "success": False,
            "error": "This action is paused by your current venture guidance.",
            "error_code": "USER_FIT_ACTION_BLOCKED",
        }), 409
    except ReadinessDataError:
        raise  # Shared API policy rolls back and returns a redacted review hold.
    except Exception as exc:
        db.session.rollback()
        logger.error(
            "MVP journey state failed user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )
        return jsonify({"success": False, "error": "Internal server error"}), 500


def _founder_journey_view(state):
    """Allowlist the founder-facing journey view; keep engine diagnostics server-side."""
    venture = state.get("venture") or {}
    action = state.get("current_action") or {}
    next_step = state.get("next_step_card") or {}
    evidence = state.get("evidence_summary") or {}
    assumptions = state.get("assumption_summary") or {}
    risk = state.get("risk_summary") or {}
    blocked = bool(next_step.get("blocked") or risk.get("is_hard_blocked"))

    return {
        "party_explanation": state.get("party_explanation"),
        "mvp_status": {"label": (state.get("mvp_status") or {}).get("label")},
        "venture": {
            "id": venture.get("id"),
            "name": venture.get("venture_name") or venture.get("name"),
        },
        "current_action": ({
            "id": action.get("id"),
            "title": action.get("title"),
            "approval_status": action.get("approval_status"),
        } if action else None),
        "next_step_card": {
            "title": next_step.get("title"),
            "why_this_now": next_step.get("why_this_now"),
            "blocked": blocked,
            "unlock_condition": next_step.get("unlock_condition"),
        },
        "evidence_summary": {"message": evidence.get("message")},
        "assumption_summary": {"message": assumptions.get("message")},
        "risk_summary": {"is_hard_blocked": blocked},
    }


@mvp_bp.route("/bootstrap-from-assessment", methods=["POST"])
def bootstrap_from_assessment():
    """Connect existing assessment responses to the MVP readiness/action layer."""
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response

    data = request.get_json() or {}
    venture, error_response = _owned_reference_or_404(
        Venture, user.id, data.get("venture_id"), "Venture"
    )
    if error_response:
        return error_response
    venture_id = venture.id if venture else None
    create_action = bool(data.get("create_action", False))

    try:
        venture, profile, decision, gate = AssessmentToMVPAdapter().bootstrap(
            user_id=user.id,
            venture_id=venture_id,
        )
        response = {
            "success": True,
            "venture": {"id": venture.id, "name": venture.venture_name},
            "next_step": _founder_next_step_summary(decision),
        }

        if create_action:
            action = _propose_canonical_mvp_action(
                user_id=user.id,
                venture_id=venture.id,
                action_type=decision.next_action_type,
                title=decision.recommended_action_title or "Recommended next action",
                description=decision.explanation,
                proposed_content=decision.recommended_action_payload or {},
                source='mvp_bootstrap',
            )
            response["action"] = _founder_action_summary(action)

        return jsonify(response)
    except UserFitActionBlocked:
        db.session.rollback()
        return jsonify({
            "success": False,
            "error": "This action is paused by your current venture guidance.",
            "error_code": "USER_FIT_ACTION_BLOCKED",
        }), 409
    except ReadinessDataError:
        raise  # Do not convert a data-integrity hold into a generic 500.
    except Exception as exc:
        db.session.rollback()
        logger.error(
            "MVP assessment bootstrap failed user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )
        return jsonify({"success": False, "error": "Internal server error"}), 500


@mvp_bp.route("/ventures", methods=["POST"])
def create_venture():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response

    data = request.get_json() or {}
    venture = Venture(
        user_id=user.id,
        venture_name=data.get("name") or "Untitled venture",
        venture_type=data.get("venture_type"),
        venture_stage=data.get("stage") or "CLARIFYING",
        status=(data.get("status") or "ACTIVE").upper(),
    )
    db.session.add(venture)
    db.session.commit()
    return jsonify({"success": True, "venture": venture.to_dict()}), 201


@mvp_bp.route("/ventures", methods=["GET"])
def list_ventures():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response

    return jsonify({
        "success": True,
        **_paginate_collection(
            Venture.query.filter_by(user_id=user.id),
            "ventures",
            Venture.created_at.desc(),
            Venture.id.desc(),
        ),
    })


@mvp_bp.route("/readiness-profile", methods=["POST"])
def upsert_readiness_profile():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response

    data = request.get_json()
    if not isinstance(data, dict):
        return jsonify({"error": "Readiness updates must be a JSON object"}), 400
    venture, error_response = _owned_reference_or_404(
        Venture, user.id, data.get("venture_id"), "Venture"
    )
    if error_response:
        return error_response
    venture_id = venture.id if venture else None

    try:
        dimensions = validate_dimension_updates(
            data.get("dimensions", {}), VentureReadinessSnapshot.DIMENSIONS,
        )
    except ValueError:
        return jsonify({"error": "Invalid venture guidance update"}), 400

    profile = (
        VentureReadinessSnapshot.query
        .filter_by(user_id=user.id, venture_id=venture_id)
        .with_for_update()
        .first()
    )
    if not profile:
        profile = VentureReadinessSnapshot(user_id=user.id, venture_id=venture_id)
        db.session.add(profile)

    owner_changed_profile = False
    for dimension, payload in dimensions.items():
        profile.set_dimension(dimension, payload)
        owner_changed_profile = True

    for field in [
        "venture_readiness_status",
        "risk_level",
        "evidence_confidence",
        "next_step_eligibility",
        "external_readiness_status",
        "survival_risk_indicator",
        "founder_venture_fit_status",
        "route_confidence",
        "founder_type",
        "routing_state",
        "summary",
    ]:
        if field in data:
            setattr(profile, field, data.get(field))
            owner_changed_profile = True

    if owner_changed_profile:
        profile.owner_modified_at = datetime.utcnow()

    db.session.commit()
    return jsonify({"success": True, "updated": True})


@mvp_bp.route("/readiness-profile", methods=["GET"])
def get_readiness_profile():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response

    venture_id = request.args.get("venture_id", type=int)
    profile = VentureReadinessSnapshot.query.filter_by(user_id=user.id, venture_id=venture_id).first()
    if not profile:
        return jsonify({"error": "Readiness profile not found"}), 404
    for dimension in profile.DIMENSIONS:
        profile.get_dimension(dimension)
    return jsonify({
        "success": True,
        "available": True,
        "message": "Your venture guidance is ready. Open your journey to review the next step.",
    })


@mvp_bp.route("/decide-next-step", methods=["POST"])
def decide_next_step():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response

    data = request.get_json() or {}
    venture, error_response = _owned_reference_or_404(
        Venture, user.id, data.get("venture_id"), "Venture"
    )
    if error_response:
        return error_response
    venture_id = venture.id if venture else None
    create_action = bool(data.get("create_action", False))

    profile = VentureReadinessSnapshot.query.filter_by(user_id=user.id, venture_id=venture_id).first()
    if not profile:
        return jsonify({"error": "Readiness profile required before decision"}), 400

    decision = PathDecisionEngine().decide(profile)
    response = {
        "success": True,
        "next_step": _founder_next_step_summary(decision),
    }

    if create_action:
        try:
            action = _propose_canonical_mvp_action(
                user_id=user.id,
                venture_id=venture_id,
                action_type=decision.next_action_type,
                title=decision.recommended_action_title or "Recommended next action",
                description=decision.explanation,
                proposed_content=decision.recommended_action_payload or {},
                source='mvp_decision',
            )
        except UserFitActionBlocked:
            return jsonify({
                "success": False,
                "error": "This action is paused by your current venture guidance.",
                "error_code": "USER_FIT_ACTION_BLOCKED",
            }), 409
        response["action"] = _founder_action_summary(action)

    return jsonify(response)


@mvp_bp.route("/phase-gates", methods=["POST"])
def create_phase_gate():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response

    data = request.get_json() or {}
    venture, error_response = _owned_reference_or_404(
        Venture, user.id, data.get("venture_id"), "Venture"
    )
    if error_response:
        return error_response
    gate = PhaseGate(
        user_id=user.id,
        venture_id=venture.id if venture else None,
        phase_id=data.get("phase_id") or "self_discovery",
        gate_status=data.get("gate_status") or "open",
        blocking_dimension=data.get("blocking_dimension"),
        blocking_reason=data.get("blocking_reason"),
        unlock_condition=data.get("unlock_condition"),
    )
    db.session.add(gate)
    db.session.commit()
    return jsonify({"success": True, "phase_gate": gate.to_dict()}), 201


@mvp_bp.route("/phase-gates", methods=["GET"])
def list_phase_gates():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response

    venture_id = request.args.get("venture_id", type=int)
    query = PhaseGate.query.filter_by(user_id=user.id)
    if venture_id:
        query = query.filter_by(venture_id=venture_id)
    return jsonify({
        "success": True,
        **_paginate_collection(
            query,
            "phase_gates",
            PhaseGate.created_at.desc(),
            PhaseGate.id.desc(),
        ),
    })


@mvp_bp.route("/actions", methods=["POST"])
def propose_action():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response

    data = request.get_json() or {}
    if not data.get("action_type") or not data.get("title"):
        return jsonify({"error": "action_type and title are required"}), 400
    estimated_cost = data.get('estimated_cost')
    if estimated_cost is not None and (
        isinstance(estimated_cost, bool)
        or not isinstance(estimated_cost, (int, float))
        or not math.isfinite(estimated_cost)
        or estimated_cost < 0
    ):
        return jsonify({"error": "estimated_cost must be a finite non-negative number"}), 400
    venture, error_response = _owned_reference_or_404(
        Venture, user.id, data.get("venture_id"), "Venture"
    )
    if error_response:
        return error_response
    external_connection, error_response = _owned_reference_or_404(
        ExternalConnection,
        user.id,
        data.get("external_account_id"),
        "External connection",
    )
    if error_response:
        return error_response

    try:
        action = _propose_canonical_mvp_action(
            user_id=user.id,
            venture_id=venture.id if venture else None,
            action_type=data["action_type"],
            title=data["title"],
            description=data.get("description"),
            proposed_content=data.get("proposed_content") or {},
            external_platform=data.get("external_platform"),
            external_account_id=(
                external_connection.id if external_connection else None
            ),
            estimated_cost=estimated_cost,
            source='mvp_action_api',
        )
    except UserFitActionBlocked:
        return jsonify({
            "success": False,
            "error": "This action is paused by your current venture guidance.",
            "error_code": "USER_FIT_ACTION_BLOCKED",
        }), 409
    return jsonify({"success": True, "action": action.to_dict()}), 201


@mvp_bp.route("/actions", methods=["GET"])
def list_actions():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response

    venture_id = request.args.get("venture_id", type=int)
    query = CanonicalUserAction.query.filter_by(user_id=user.id)
    if venture_id:
        query = query.filter(
            CanonicalUserAction.action_data['mvp_venture_id'].as_integer() == venture_id
        )
    legacy_query = UserAction.query.filter_by(user_id=user.id)
    if venture_id:
        legacy_query = legacy_query.filter_by(venture_id=venture_id)
    return jsonify({
        "success": True,
        **_paginate_collection(
            query,
            "actions",
            CanonicalUserAction.proposed_at.desc(),
            CanonicalUserAction.id.desc(),
        ),
        "legacy_history": _paginate_collection(
            legacy_query,
            "actions",
            UserAction.created_at.desc(),
            UserAction.id.desc(),
        ),
    })


@mvp_bp.route("/actions/<int:action_id>", methods=["GET"])
def get_action(action_id):
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response

    action, error_response = _get_user_action_or_404(action_id, user.id)
    if error_response:
        return error_response
    return jsonify({"success": True, "action": action.to_dict()})


@mvp_bp.route("/actions/<int:action_id>/edit", methods=["POST"])
def edit_action(action_id):
    _, error_response = _current_user_or_error()
    if error_response:
        return error_response
    return _legacy_action_mutation_retired()


@mvp_bp.route("/actions/<int:action_id>/approve", methods=["POST"])
def approve_action(action_id):
    _, error_response = _current_user_or_error()
    if error_response:
        return error_response
    return _legacy_action_mutation_retired()


@mvp_bp.route("/actions/<int:action_id>/reject", methods=["POST"])
def reject_action(action_id):
    _, error_response = _current_user_or_error()
    if error_response:
        return error_response
    return _legacy_action_mutation_retired()


@mvp_bp.route("/actions/<int:action_id>/cancel", methods=["POST"])
def cancel_action(action_id):
    _, error_response = _current_user_or_error()
    if error_response:
        return error_response
    return _legacy_action_mutation_retired()


@mvp_bp.route("/actions/<int:action_id>/execute-mock", methods=["POST"])
def execute_mock_action(action_id):
    _, error_response = _current_user_or_error()
    if error_response:
        return error_response
    return jsonify({"error": "Not found"}), 404


@mvp_bp.route("/external-connections/stub", methods=["POST"])
def create_external_connection_stub():
    if not _mock_features_enabled():
        return jsonify({"error": "Not found"}), 404

    user, error_response = _current_user_or_error()
    if error_response:
        return error_response

    data = request.get_json() or {}
    if not data.get("platform"):
        return jsonify({"error": "platform is required"}), 400

    connection = ExternalConnection(
        user_id=user.id,
        platform=data["platform"],
        connection_status=data.get("connection_status") or "stub",
        scope=data.get("scope"),
        permission_level=data.get("permission_level") or 1,
        connected_at=datetime.utcnow() if data.get("connection_status") == "connected" else None,
    )
    db.session.add(connection)
    db.session.commit()
    return jsonify({"success": True, "external_connection": connection.to_dict()}), 201


@mvp_bp.route("/external-connections", methods=["GET"])
def list_external_connections():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response

    return jsonify({
        "success": True,
        **_paginate_collection(
            ExternalConnection.query.filter_by(user_id=user.id),
            "external_connections",
            ExternalConnection.created_at.desc(),
            ExternalConnection.id.desc(),
        ),
    })


@mvp_bp.route("/consent", methods=["POST"])
def record_consent():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object"}), 400
    category = data.get("data_category")
    if category is None or category == "":
        return jsonify({"error": "data_category is required"}), 400
    if not isinstance(category, str):
        return jsonify({"error": "data_category must be a string"}), 400
    category = category.strip()
    if not category:
        return jsonify({"error": "data_category is required"}), 400
    if category not in ALL_CATEGORIES:
        return jsonify({"error": "Unknown consent category"}), 400
    consent_given = data.get("consent_given")
    if not isinstance(consent_given, bool):
        return jsonify({"error": "consent_given must be a boolean"}), 400
    if not consent_given and category in REQUIRED_FOR_SERVICE:
        return jsonify({
            "error": (
                f"{category} is required for the service and cannot be revoked"
            )
        }), 400

    text_version = data.get("consent_text_version")
    if text_version is None:
        text_version = "mvp-v1"
    if (
        not isinstance(text_version, str)
        or not text_version.strip()
        or len(text_version.strip()) > 20
    ):
        return jsonify({
            "error": "consent_text_version must be a non-empty string of at most 20 characters"
        }), 400

    consent = record_canonical_consent(
        user.id,
        category,
        consent_given,
        legal_basis=(
            LEGAL_BASIS_CONTRACT
            if consent_given and category in REQUIRED_FOR_SERVICE
            else LEGAL_BASIS_CONSENT
        ),
        text_version=text_version.strip(),
        context={"source": "legacy_mvp_consent_endpoint"},
    )
    db.session.commit()
    return jsonify({"success": True, "consent": consent.to_dict()}), 201


@mvp_bp.route("/consent", methods=["GET"])
def list_consent():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response

    return jsonify({
        "success": True,
        **_paginate_collection(
            DataConsentLog.query.filter_by(user_id=user.id),
            "consent_logs",
            DataConsentLog.consented_at.desc(),
            DataConsentLog.id.desc(),
        ),
    })
