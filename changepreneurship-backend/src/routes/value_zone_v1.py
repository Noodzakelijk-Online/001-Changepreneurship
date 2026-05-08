"""
Value Zone API v1 — S2 Canonical
==================================
GET  /api/v1/value-zone         — compute (or cache-hit) value zone
POST /api/v1/value-zone/refresh — force recompute, no cache

Response shape from ValueZoneService.compute():
  status, score, headline, dimensions, fit_summary,
  hard_limits, recommended_action, do_not_claim
"""
import logging

from flask import Blueprint, jsonify

from src.services.value_zone_service import ValueZoneService
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

value_zone_v1_bp = Blueprint('value_zone_v1', __name__)
_vz_svc = ValueZoneService()


@value_zone_v1_bp.route('/value-zone', methods=['GET'])
@limiter.limit('120 per hour')
def get_value_zone():
    """Return the computed Value Zone for the authenticated user."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    result = _vz_svc.compute(user.id)
    return jsonify({'success': True, 'data': result}), 200


@value_zone_v1_bp.route('/value-zone/refresh', methods=['POST'])
@limiter.limit('30 per hour')
def refresh_value_zone():
    """Force recompute the Value Zone (no cache)."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    result = _vz_svc.compute(user.id)
    return jsonify({'success': True, 'data': result}), 200
