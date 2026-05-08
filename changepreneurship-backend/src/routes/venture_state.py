"""
Venture State API — Sprint E2
==============================
GET  /api/v1/venture/state         — returns cached or freshly computed venture state
POST /api/v1/venture/state/refresh — force-recomputes and returns fresh state

This is the single backend authority for all venture state.
Frontend must read gate decisions, blocker status, and next action from here.
Local state / static fallbacks are prohibited (Sprint E5 will enforce this).
"""
import logging

from flask import Blueprint, jsonify

from src.services.venture_state_service import VentureStateService
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

venture_state_bp = Blueprint('venture_state', __name__)
_state_svc = VentureStateService()


# ---------------------------------------------------------------------------
# Helper — callable from other routes to trigger async state refresh
# ---------------------------------------------------------------------------
def trigger_state_refresh(user_id: int) -> None:
    """
    Fire-and-forget venture state refresh.
    Call this from any route that changes phase data or evidence.
    Errors are swallowed — the refresh is best-effort so it never breaks a caller.
    """
    try:
        _state_svc.compute(user_id)
    except Exception:
        logger.exception('[VentureState] background refresh failed user_id=%d', user_id)


# ---------------------------------------------------------------------------
# GET /api/v1/venture/state
# ---------------------------------------------------------------------------
@venture_state_bp.route('/venture/state', methods=['GET'])
@limiter.limit('300 per hour')
def get_venture_state():
    """
    Returns the complete venture state.
    Uses cached snapshot if fresh (<5 min), otherwise recomputes.

    Response shape:
    {
      "user_id": 5,
      "venture_id": 3,
      "current_phase": 4,
      "current_phase_id": "business_pillars",
      "venture_mode": "CONTINUE",
      "user_type": null,
      "completed_phases": [1, 2, 3],
      "phase_gates": {
        "self_discovery": { "order": 1, "status": "COMPLETED", "locked": false, ... },
        ...
      },
      "deliverables": {
        "phase_1": { "exists": true, "status": "APPROVED", "confidence_score": null },
        ...
      },
      "blockers": [],
      "stale_evidence": [],
      "missing_evidence": [],
      "evidence_summary": { "total": 2, "strong_count": 0, "has_direct_evidence": false },
      "next_required_action": { "type": "CONTINUE_PHASE", "phase": 4, "message": "..." },
      "routing_decision": "CONTINUE",
      "venture_summary": { "id": 3, "name": "...", "status": "VALIDATED" },
      "computed_at": "2026-05-14T10:00:00",
      "_cache_hit": true
    }
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    try:
        state = _state_svc.get_or_compute(user.id)
        return jsonify({'venture_state': state}), 200
    except Exception:
        logger.exception('[VentureState] GET failed for user_id=%d', user.id)
        return jsonify({'error': 'Failed to load venture state'}), 500


# ---------------------------------------------------------------------------
# POST /api/v1/venture/state/refresh
# ---------------------------------------------------------------------------
@venture_state_bp.route('/venture/state/refresh', methods=['POST'])
@limiter.limit('120 per hour')
def refresh_venture_state():
    """
    Force-recomputes the venture state and returns fresh data.
    Called automatically by:
      - Phase submit routes (phase1..phase7)
      - Evidence add routes
      - Action outcome routes (Sprint E6)
    Can also be called explicitly by the frontend after any state-changing operation.
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    try:
        state = _state_svc.compute(user.id)  # always recomputes
        return jsonify({'venture_state': state, 'refreshed': True}), 200
    except Exception:
        logger.exception('[VentureState] refresh failed for user_id=%d', user.id)
        return jsonify({'error': 'Failed to refresh venture state'}), 500
