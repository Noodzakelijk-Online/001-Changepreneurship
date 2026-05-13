"""
Meaningful Activity Metrics API — P7-1
Venture Safety Guidance API — P7-2
=======================================
GET /api/v1/metrics/activity     — user's meaningful event metrics
GET /api/v1/metrics/benchmark    — platform aggregate benchmark (privacy-safe)
GET /api/v1/venture/safety       — "what not to do yet" deterministic warnings
"""
import logging

from flask import Blueprint, jsonify

from src.utils.auth import verify_session_token
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

metrics_bp = Blueprint('metrics', __name__)


@metrics_bp.route('/metrics/activity', methods=['GET'])
@limiter.limit('120 per hour')
def get_activity_metrics():
    """
    P7-1: Return meaningful activity metrics for the authenticated user.

    Metrics:
      - time_to_first_meaningful_action_ms
      - action_approval_rate, action_execution_rate
      - outcome_recorded_rate, evidence_from_outcome_rate
      - phase_validated_count, deliverable_approved_count
      - export_created_count, blocker_resolved_count
      - events_summary: { event_type: count }
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.services.meaningful_activity_service import meaningful_activity_service
    metrics = meaningful_activity_service.get_user_metrics(user.id)
    return jsonify({'metrics': metrics}), 200


@metrics_bp.route('/metrics/benchmark', methods=['GET'])
@limiter.limit('30 per hour')
def get_benchmark_metrics():
    """
    P7-1: Return platform benchmark aggregates — privacy-safe.

    Only returns data when ≥5 users contribute.
    Never exposes individual user_ids.

    Returns:
      { available, contributing_users, platform_action_approval_rate,
        platform_action_execution_rate, min_sample, privacy_note, computed_at }
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.services.meaningful_activity_service import meaningful_activity_service
    benchmark = meaningful_activity_service.get_benchmark_summary()
    return jsonify({'benchmark': benchmark}), 200


@metrics_bp.route('/venture/safety', methods=['GET'])
@limiter.limit('300 per hour')
def get_venture_safety():
    """
    P7-2: Return deterministic "what not to do yet" safety warnings.

    Warnings are computed from venture state, evidence, phase gates, and action history.
    Never AI-generated. Never overrideable by AI.

    Returns:
      { warnings: [ { code, severity, reason, blocks, unlock_condition } ], count, computed_at }
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.services.venture_safety_guidance_service import VentureSafetyGuidanceService
    warnings = VentureSafetyGuidanceService().get_warnings(user.id)
    return jsonify({'safety': warnings}), 200
