"""Authenticated API for the framework-powered Venture Builder."""
from flask import Blueprint, jsonify, request

from src.services.venture_architecture_service import VentureArchitectureService
from src.utils.auth import verify_session_token


venture_builder_bp = Blueprint("venture_builder", __name__)


@venture_builder_bp.get("/venture-builder/components")
def get_components():
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code
    return jsonify(VentureArchitectureService.catalogue(user.id, request.args.get("venture_id", type=int))), 200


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
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404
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
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(result), 200
