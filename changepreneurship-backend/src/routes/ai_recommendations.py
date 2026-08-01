"""
AI Recommendations API Routes
Provides endpoints for personalized AI-driven recommendations.

These legacy endpoints are deliberately deterministic. Provider-backed insights
are available from ``/api/ai/insights-report``, which enforces consent and
usage billing before data leaves the platform.

Security: all routes require authentication via verify_session_token().
          Users may only access their own recommendations.
"""
import logging

from flask import Blueprint, request, jsonify

from ..services.ai_recommendations_service import AIRecommendationsEngine
from ..utils.auth import verify_session_token

logger = logging.getLogger(__name__)
ai_recommendations_bp = Blueprint('ai_recommendations', __name__)


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _deterministic_recommendations(user_id: int) -> dict:
    """Return local assessment-derived guidance without external processing."""
    data = AIRecommendationsEngine().generate_recommendations(user_id)
    data['generation'] = {
        'mode': 'deterministic',
        'external_processing': False,
        'provider_insights_url': '/api/ai/insights-report',
    }
    return data


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@ai_recommendations_bp.route('/api/ai/recommendations/<int:user_id>', methods=['GET'])
def get_recommendations(user_id):
    """
    Get local, assessment-derived recommendations for the current user.

    This legacy route does not call an external provider. Use
    ``/api/ai/insights-report`` for consented, metered provider insights.
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    if user.id != user_id:
        return jsonify({'success': False, 'error': 'Access denied'}), 403

    try:
        return jsonify({'success': True, 'data': _deterministic_recommendations(user.id)}), 200
    except Exception as exc:
        logger.error(
            '[Recommendations] local generation failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'success': False, 'error': 'Unable to generate recommendations'}), 500


@ai_recommendations_bp.route('/api/ai/recommendations/strengths/<int:user_id>', methods=['GET'])
def get_user_strengths(user_id):
    """
    Get local, assessment-derived strengths for a user.
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    if user.id != user_id:
        return jsonify({'success': False, 'error': 'Access denied'}), 403

    try:
        data = _deterministic_recommendations(user.id)
        return jsonify({'success': True, 'data': {
            'strengths': data['strengths'],
            'founder_profile': data['founder_profile'],
            'ai_confidence': data['ai_confidence'],
            'generation': data['generation'],
        }}), 200
    except Exception as exc:
        logger.error(
            '[Strengths] local generation failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'success': False, 'error': 'Unable to generate strengths'}), 500


@ai_recommendations_bp.route('/api/ai/recommendations/action-plan/<int:user_id>', methods=['GET'])
def get_action_plan(user_id):
    """
    Get a local, assessment-derived action plan.
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    if user.id != user_id:
        return jsonify({'success': False, 'error': 'Access denied'}), 403

    try:
        data = _deterministic_recommendations(user.id)
        return jsonify({
            'success': True,
            'data': {
                'gaps': data['gaps'],
                'next_steps': data['next_steps'],
                'recommendations': data['recommendations'],
                'success_probability': data['success_probability'],
                'generation': data['generation'],
            },
        }), 200
    except Exception as exc:
        logger.error(
            '[ActionPlan] local generation failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'success': False, 'error': 'Unable to generate action plan'}), 500
