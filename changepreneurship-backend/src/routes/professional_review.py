"""
Professional Review API — S8-2
================================
GET  /api/v1/professional-review       — Check if venture idea triggers review
POST /api/v1/professional-review/check — Check arbitrary text for regulated domains

CEO policy: AI must not give legal/tax conclusions.
Platform blocks external-ready output until professional review or redesign.
"""
import logging

from flask import Blueprint, jsonify, request

from src.utils.auth import verify_session_token
from src.utils.limiter import limiter
from src.services.professional_review_service import ProfessionalReviewService

logger = logging.getLogger(__name__)

professional_review_bp = Blueprint('professional_review', __name__)
_review_svc = ProfessionalReviewService()


@professional_review_bp.route('/professional-review', methods=['GET'])
@limiter.limit('120 per hour')
def get_professional_review():
    """
    S8-2: Check if the authenticated user's venture idea is in a regulated domain.
    Derives text from the latest Phase 1 profile and/or venture profile.

    Returns:
      - is_regulated (bool)
      - domain / domain_label
      - block_reason — why external-ready output is blocked
      - review_pack — tasks to complete before external-ready
      - compliance_notes — domain-specific warnings
      - cannot_claim — things AI/platform must never assert
      - external_ready_blocked (bool) — convenience flag for frontend
    """
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify({'error': error}), status_code

    # Gather idea text from available sources (non-fatal if missing)
    text_parts = []
    try:
        from src.models import FounderReadinessProfile
        profile = (
            FounderReadinessProfile.query
            .filter_by(user_id=user.id, is_latest=True)
            .first()
        )
        if profile and profile.active_blockers:
            text_parts.extend(
                b if isinstance(b, str) else b.get('message', '') for b in profile.active_blockers
            )
    except Exception:
        pass

    try:
        from src.models import VentureProfile
        vp = VentureProfile.query.filter_by(user_id=user.id).first()
        if vp:
            for field in ('idea_description', 'problem_statement', 'sector', 'venture_name'):
                val = getattr(vp, field, None)
                if isinstance(val, str) and val:
                    text_parts.append(val)
    except Exception:
        pass

    combined = ' '.join(text_parts)
    result = _review_svc.detect(combined)

    return jsonify({
        **result,
        'external_ready_blocked': result['is_regulated'],
        'source_version': 'professional_review_v1',
    }), 200


@professional_review_bp.route('/professional-review/check', methods=['POST'])
@limiter.limit('60 per hour')
def check_text_for_review():
    """
    S8-2: Check arbitrary text (idea description) for regulated domains.
    Used when user enters/updates their idea description.

    Request body: { "text": str }
    """
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify({'error': error}), status_code

    data = request.get_json(silent=True) or {}
    text = data.get('text', '')
    if not isinstance(text, str) or not text.strip():
        return jsonify({'error': 'text is required'}), 400

    result = _review_svc.detect(text)

    return jsonify({
        **result,
        'external_ready_blocked': result['is_regulated'],
        'source_version': 'professional_review_v1',
    }), 200
