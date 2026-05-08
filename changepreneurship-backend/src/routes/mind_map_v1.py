"""
Mind Map API v1 — S2 Canonical
================================
GET  /api/v1/mind-map         — compute (or cache-hit) venture dependency graph
POST /api/v1/mind-map/refresh — force recompute, no cache

Response shape from MindMapService.compute():
  venture_id, computed_at, source_version, summary,
  nodes, edges, recent_changes, recommended_action
"""
import logging

from flask import Blueprint, jsonify

from src.services.mind_map_service import MindMapService
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

mind_map_v1_bp = Blueprint('mind_map_v1', __name__)
_mm_svc = MindMapService()


@mind_map_v1_bp.route('/mind-map', methods=['GET'])
@limiter.limit('120 per hour')
def get_mind_map():
    """Return the venture dependency graph for the authenticated user."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    result = _mm_svc.compute(user.id)
    return jsonify({'success': True, 'data': result}), 200


@mind_map_v1_bp.route('/mind-map/refresh', methods=['POST'])
@limiter.limit('30 per hour')
def refresh_mind_map():
    """Force recompute the venture dependency graph (no cache)."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    result = _mm_svc.compute(user.id)
    return jsonify({'success': True, 'data': result}), 200
