"""Authenticated API for the framework-powered Venture Builder."""
import logging

from flask import Blueprint, jsonify, request

from src.models.assessment import db
from src.services.venture_architecture_service import (
    InvalidVentureIdError,
    VentureArchitectureService,
    VentureNotFoundError,
)
from src.utils.auth import verify_session_token
from src.utils.public_error import public_error_message


venture_builder_bp = Blueprint("venture_builder", __name__)
logger = logging.getLogger(__name__)
_UNKNOWN_COMPONENT_ERRORS = frozenset({"Unknown venture component"})
_COMPONENT_UPDATE_ERRORS = frozenset({
    "Unknown venture component",
    "Invalid applicability",
    "Invalid maturity level",
    "target_date must be an ISO-8601 date or datetime",
    "review_date must be an ISO-8601 date or datetime",
    *(
        f"{section} must be a {expected_type.__name__}"
        for section, expected_type
        in VentureArchitectureService.RECORD_SECTIONS.items()
    ),
})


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
    body = request.get_json(silent=True) or {}
    values = body.get("inputs", {})
    if not isinstance(values, dict):
        return jsonify({"error": "inputs_must_be_an_object"}), 400
    try:
        result = VentureArchitectureService.compose(user.id, component_id, values, body.get("venture_id"))
    except InvalidVentureIdError:
        return _invalid_venture_id()
    except VentureNotFoundError:
        return _venture_not_found()
    except ValueError as exc:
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


@venture_builder_bp.put("/venture-builder/components/<component_id>")
def update_component(component_id):
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code
    body = request.get_json(silent=True) or {}
    try:
        result = VentureArchitectureService.update(user.id, component_id, body, body.get("venture_id"))
    except InvalidVentureIdError:
        return _invalid_venture_id()
    except VentureNotFoundError:
        return _venture_not_found()
    except ValueError as exc:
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
