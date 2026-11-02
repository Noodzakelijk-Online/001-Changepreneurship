"""Owner-only read access to the Changepreneurship project resource catalogue."""

from flask import Blueprint, current_app, jsonify, make_response

from src.utils.auth import verify_session_token
from src.utils.limiter import limiter
from src.services.project_resources import (
    CatalogueUnavailable,
    load_resource_catalogue,
    resource_user_allowed,
)

project_resources_bp = Blueprint("project_resources", __name__)

@project_resources_bp.get("/project-resources")
@limiter.limit("30 per minute")
def list_project_resources():
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    if not user or not resource_user_allowed(user.id):
        return jsonify({"error": "Project resource access is not available for this account"}), 403

    try:
        resources = load_resource_catalogue()
    except CatalogueUnavailable:
        current_app.logger.warning("Private project resource catalogue is unavailable or invalid")
        return jsonify({"error": "Project resource catalogue is not configured"}), 503

    response = make_response(jsonify({"resources": resources}), 200)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Vary"] = "Cookie, Authorization"
    return response
