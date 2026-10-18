"""Read-only company resource access, distinct from founder workspace roles."""
from flask import Blueprint, jsonify

from src.services.project_resources import (
    CatalogueUnavailable, load_resource_catalogue, resource_user_allowed,
)
from src.utils.auth import verify_session_token


project_resources_bp = Blueprint('project_resources', __name__)


@project_resources_bp.after_request
def prevent_resource_caching(response):
    response.headers['Cache-Control'] = 'private, no-store'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Referrer-Policy'] = 'no-referrer'
    return response


@project_resources_bp.route('/project-resources', methods=['GET'])
def get_project_resources():
    user, _session, error, status = verify_session_token()
    if error:
        return jsonify(error), status
    if not resource_user_allowed(user.id):
        return jsonify({'error': 'Resource access is restricted'}), 403
    try:
        resources = load_resource_catalogue()
    except CatalogueUnavailable:
        return jsonify({'error': 'Resource catalogue is unavailable'}), 503
    return jsonify({'resources': resources, 'total': len(resources)})
