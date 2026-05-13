"""
Venture Cockpit API — P3-1
===========================
GET /api/v1/venture/cockpit

CEO-grade 30-second situational awareness view.
All data from canonical backend sources — no frontend-only completion truth.
"""
import logging

from flask import Blueprint, jsonify

from src.services.venture_cockpit_service import VentureCockpitService
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

venture_cockpit_bp = Blueprint('venture_cockpit', __name__)
_cockpit_svc = VentureCockpitService()


@venture_cockpit_bp.route('/venture/cockpit', methods=['GET'])
@limiter.limit('300 per hour')
def get_venture_cockpit():
    """
    P3-1: CEO-grade venture cockpit.

    Returns structured view with:
      - current phase/mode
      - validated vs draft phase counts
      - top 3 blockers
      - next responsible action
      - evidence quality summary
      - stale deliverables
      - external-ready deliverables
      - do-not-do-yet warnings

    All data comes from VentureStateService + EvidenceLedgerEntry + UserAction.
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        cockpit = _cockpit_svc.build(user.id)
        return jsonify({'cockpit': cockpit}), 200
    except Exception:
        logger.exception('[Cockpit] failed to build cockpit for user_id=%d', user.id)
        return jsonify({'error': 'cockpit_build_failed', 'message': 'Failed to build cockpit'}), 500
