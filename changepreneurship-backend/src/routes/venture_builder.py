"""Authenticated API for the framework-powered Venture Builder."""
import logging

from flask import Blueprint, jsonify, request
from sqlalchemy.orm.exc import StaleDataError
from sqlalchemy.exc import IntegrityError

from src.models.assessment import db
from src.services.venture_architecture_service import (
    ComponentConflictError,
    InvalidComponentVersionError,
    UnknownComponentError,
    InvalidVentureIdError,
    VentureArchitectureService,
    VentureNotFoundError,
)
from src.utils.auth import verify_session_token
from src.utils.public_error import public_error_message
from src.services.venture_kernel import FoundationConflictError
from src.services.foundation_evidence import EvidenceLinkConflict
from src.services.venture_goals import GoalRegisterError
from src.services.venture_discovery import DiscoveryRegisterError
from src.services.component_relations import ComponentRelationsError, ComponentRelationConflict


venture_builder_bp = Blueprint("venture_builder", __name__)
logger = logging.getLogger(__name__)
_UNKNOWN_COMPONENT_ERRORS = frozenset({"Unknown venture component"})
_COMPONENT_UPDATE_ERRORS = frozenset({
    "Unknown venture component",
    "Invalid applicability",
    "Invalid maturity level",
    "Explain in current_state why this component is not applicable",
    "Foundation reports must be updated through the foundation review",
    "target_date must be an ISO-8601 date or datetime",
    "review_date must be an ISO-8601 date or datetime",
    *(
        f"{section} must be a {expected_type.__name__}"
        for section, expected_type
        in VentureArchitectureService.RECORD_SECTIONS.items()
    ),
})


@venture_builder_bp.after_request
def _private_component_history(response):
    # All these owner-scoped responses contain venture facts or reviewable
    # linked snapshots. Include denied auth, validation and unexpected failures.
    response.headers['Cache-Control'] = 'private, no-store'
    response.headers['Referrer-Policy'] = 'no-referrer'
    return response


def _venture_builder_failure(user_id: int, operation: str, error: Exception):
    db.session.rollback()
    logger.error(
        "Venture Builder operation failed user_id=%s operation=%s error_type=%s",
        user_id,
        operation,
        type(error).__name__,
    )
    return jsonify({
        "error": "Venture Builder operation failed",
        "error_code": "VENTURE_BUILDER_OPERATION_FAILED",
    }), 500


def _venture_not_found():
    return jsonify({
        "error": "Venture not found",
        "error_code": "VENTURE_NOT_FOUND",
    }), 404


def _invalid_venture_id():
    return jsonify({
        "error": "Invalid venture ID",
        "error_code": "INVALID_VENTURE_ID",
    }), 400


def _component_conflict():
    db.session.rollback()
    return jsonify({"error": "Venture facts changed. Reload and review your changes before saving.",
                    "error_code": "VENTURE_COMPONENT_CONFLICT", "conflict_kind": "component"}), 409


def _linked_evidence_conflict():
    db.session.rollback()
    # A linked source can change without changing the component's saved version.
    # Let the caller distinguish explicit source review from an unsafe rebase;
    # the next submission still has to pass the unchanged record-version check.
    return jsonify({
        "error": "A linked source, market, offering, value promise, customer group, problem or component changed. Refresh the choices, review the current content and select it again before retrying.",
        "error_code": "VENTURE_COMPONENT_CONFLICT", "conflict_kind": "linked_evidence",
    }), 409


def _goal_rejected():
    db.session.rollback()
    return jsonify({'error': 'Check the goal fields, relationships and selected sources.',
                    'error_code': 'INVALID_GOAL_REGISTER'}), 400


def _discovery_rejected():
    db.session.rollback()
    return jsonify({'error': 'Check the discovery fields, relationships and selected sources.',
                    'error_code': 'INVALID_DISCOVERY_REGISTER'}), 400


def _invalid_component_version():
    db.session.rollback()
    return jsonify({"error": "Provide the saved component version before making changes.",
                    "error_code": "INVALID_COMPONENT_VERSION"}), 400


@venture_builder_bp.get("/venture-builder/foundations")
def get_foundations():
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code
    try:
        return jsonify(VentureArchitectureService.foundations(user.id, request.args.get("venture_id"), request.args.get('evidence_after'))), 200
    except InvalidVentureIdError:
        return _invalid_venture_id()
    except VentureNotFoundError:
        return _venture_not_found()
    except StaleDataError:
        return _component_conflict()
    except ValueError:
        db.session.rollback()
        return jsonify({'error': 'Invalid evidence cursor', 'error_code': 'INVALID_EVIDENCE_CURSOR'}), 400
    except Exception as exc:
        return _venture_builder_failure(user.id, "foundations", exc)


@venture_builder_bp.put("/venture-builder/foundations/<criterion_id>")
def put_foundation(criterion_id):
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify({"error": "Foundation request must be an object", "error_code": "INVALID_FOUNDATION_REPORT"}), 400
    try:
        return jsonify(VentureArchitectureService.update_foundation(user.id, criterion_id, body, body.get("venture_id"))), 200
    except InvalidVentureIdError:
        return _invalid_venture_id()
    except VentureNotFoundError:
        return _venture_not_found()
    except (FoundationConflictError, StaleDataError):
        return _component_conflict()
    except EvidenceLinkConflict:
        db.session.rollback()
        return jsonify({'error': 'Selected evidence changed. Reload and review the current source before saving.',
                        'error_code': 'FOUNDATION_EVIDENCE_CONFLICT'}), 409
    except ValueError as exc:
        db.session.rollback()
        # All validation messages are fixed source-authored text; never include
        # supplied report values or internal exception details in the response.
        return jsonify({"error": "Check the report fields, dates and current review version.",
                        "error_code": "INVALID_FOUNDATION_REPORT"}), 400
    except Exception as exc:
        return _venture_builder_failure(user.id, "foundation_update", exc)


@venture_builder_bp.get('/venture-builder/graph')
def get_component_graph():
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code
    try:
        return jsonify(VentureArchitectureService.graph(user.id, request.args.get('venture_id'))), 200
    except InvalidVentureIdError:
        return _invalid_venture_id()
    except VentureNotFoundError:
        return _venture_not_found()
    except ComponentRelationsError:
        db.session.rollback()
        return jsonify({'error': 'Component connections require a preserving review.',
                        'error_code': 'COMPONENT_CONNECTIONS_UNAVAILABLE'}), 409
    except Exception as exc:
        return _venture_builder_failure(user.id, 'graph', exc)


@venture_builder_bp.get("/venture-builder/components")
def get_components():
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code
    try:
        catalogue = VentureArchitectureService.catalogue(
            user.id,
            request.args.get("venture_id"),
        )
    except InvalidVentureIdError:
        return _invalid_venture_id()
    except VentureNotFoundError:
        return _venture_not_found()
    except Exception as exc:
        return _venture_builder_failure(user.id, "catalogue", exc)
    return jsonify(catalogue), 200


@venture_builder_bp.post("/venture-builder/components/<component_id>/compose")
def compose_component(component_id):
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify({"error": "Component request must be an object", "error_code": "INVALID_COMPONENT_REQUEST"}), 400
    values = body.get("inputs", {})
    if not isinstance(values, dict):
        return jsonify({"error": "inputs_must_be_an_object"}), 400
    try:
        result = VentureArchitectureService.compose(user.id, component_id, values, body.get("venture_id"), base_version=body.get("base_version"))
    except InvalidVentureIdError:
        return _invalid_venture_id()
    except VentureNotFoundError:
        return _venture_not_found()
    except InvalidComponentVersionError:
        return _invalid_component_version()
    except (ComponentConflictError, StaleDataError):
        return _component_conflict()
    except EvidenceLinkConflict:
        return _linked_evidence_conflict()
    except GoalRegisterError:
        return _goal_rejected()
    except DiscoveryRegisterError:
        return _discovery_rejected()
    except ValueError as exc:
        db.session.rollback()
        logger.warning(
            "Venture component compose rejected user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )
        return jsonify({
            "error": public_error_message(
                exc,
                _UNKNOWN_COMPONENT_ERRORS,
                "Venture component could not be composed",
            ),
            "error_code": "VENTURE_COMPONENT_NOT_FOUND",
        }), 404
    except Exception as exc:
        return _venture_builder_failure(user.id, "compose", exc)
    result["user_id"] = user.id
    return jsonify(result), 200


@venture_builder_bp.get('/venture-builder/components/<component_id>/history')
def get_component_history(component_id):
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code
    try:
        return jsonify(VentureArchitectureService.history(
            user.id, component_id, request.args.get('venture_id'))), 200
    except InvalidVentureIdError:
        return _invalid_venture_id()
    except VentureNotFoundError:
        return _venture_not_found()
    except UnknownComponentError:
        return jsonify({'error': 'Unknown venture component',
                        'error_code': 'VENTURE_COMPONENT_NOT_FOUND'}), 404
    except Exception as exc:
        return _venture_builder_failure(user.id, 'history', exc)


@venture_builder_bp.get('/venture-builder/components/<component_id>/connections')
def get_component_connections(component_id):
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code
    try:
        return jsonify(VentureArchitectureService.connections(
            user.id, component_id, request.args.get('venture_id'))), 200
    except InvalidVentureIdError:
        return _invalid_venture_id()
    except VentureNotFoundError:
        return _venture_not_found()
    except UnknownComponentError:
        return jsonify({'error': 'Unknown venture component', 'error_code': 'VENTURE_COMPONENT_NOT_FOUND'}), 404
    except ComponentRelationsError:
        return jsonify({'error': 'Component connections require a preserving review.',
                        'error_code': 'INVALID_COMPONENT_CONNECTIONS'}), 400
    except Exception as exc:
        return _venture_builder_failure(user.id, 'connections', exc)


@venture_builder_bp.put('/venture-builder/components/<component_id>/connections')
def put_component_connections(component_id):
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code
    body = request.get_json(silent=True)
    try:
        if not isinstance(body, dict):
            raise ComponentRelationsError('Request must be an object')
        return jsonify(VentureArchitectureService.update_connections(
            user.id, component_id, body, body.get('venture_id'))), 200
    except InvalidVentureIdError:
        db.session.rollback()
        return _invalid_venture_id()
    except VentureNotFoundError:
        db.session.rollback()
        return _venture_not_found()
    except InvalidComponentVersionError:
        return _invalid_component_version()
    except (ComponentConflictError, StaleDataError, IntegrityError):
        return _component_conflict()
    except ComponentRelationConflict:
        return _linked_evidence_conflict()
    except UnknownComponentError:
        db.session.rollback()
        return jsonify({'error': 'Unknown venture component', 'error_code': 'VENTURE_COMPONENT_NOT_FOUND'}), 404
    except ComponentRelationsError:
        db.session.rollback()
        return jsonify({'error': 'Check connection types, targets, explanation and review dates.',
                        'error_code': 'INVALID_COMPONENT_CONNECTIONS'}), 400
    except Exception as exc:
        return _venture_builder_failure(user.id, 'connections_update', exc)


@venture_builder_bp.put("/venture-builder/components/<component_id>/coverage")
def update_component_coverage(component_id):
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code
    body = request.get_json(silent=True)
    try:
        if not isinstance(body, dict):
            raise ValueError("Coverage request must be an object")
        return jsonify(VentureArchitectureService.update_coverage(
            user.id, component_id, body, body.get("venture_id"),
        )), 200
    except InvalidVentureIdError:
        db.session.rollback()
        return _invalid_venture_id()
    except VentureNotFoundError:
        db.session.rollback()
        return _venture_not_found()
    except (ComponentConflictError, StaleDataError):
        return _component_conflict()
    except UnknownComponentError:
        db.session.rollback()
        return jsonify({"error": "Unknown venture component", "error_code": "VENTURE_COMPONENT_NOT_FOUND"}), 404
    except ValueError:
        db.session.rollback()
        return jsonify({"error": "Check the component status, owner, explanation and current version.",
                        "error_code": "INVALID_COMPONENT_COVERAGE"}), 400
    except Exception as exc:
        return _venture_builder_failure(user.id, "coverage_update", exc)


@venture_builder_bp.put("/venture-builder/components/<component_id>")
def update_component(component_id):
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify({"error": "Component request must be an object", "error_code": "INVALID_COMPONENT_REQUEST"}), 400
    try:
        result = VentureArchitectureService.update(user.id, component_id, body, body.get("venture_id"), base_version=body.get("base_version"))
    except InvalidVentureIdError:
        return _invalid_venture_id()
    except VentureNotFoundError:
        return _venture_not_found()
    except InvalidComponentVersionError:
        return _invalid_component_version()
    except (ComponentConflictError, StaleDataError):
        return _component_conflict()
    except EvidenceLinkConflict:
        return _linked_evidence_conflict()
    except GoalRegisterError:
        return _goal_rejected()
    except DiscoveryRegisterError:
        return _discovery_rejected()
    except ValueError as exc:
        db.session.rollback()
        logger.warning(
            "Venture component update rejected user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )
        return jsonify({
            "error": public_error_message(
                exc,
                _COMPONENT_UPDATE_ERRORS,
                "Invalid venture component update",
            ),
            "error_code": "INVALID_VENTURE_COMPONENT_UPDATE",
        }), 400
    except Exception as exc:
        return _venture_builder_failure(user.id, "update", exc)
    return jsonify(result), 200
