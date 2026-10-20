"""
Meaningful Activity Metrics API — P7-1
Venture Safety Guidance API — P7-2
=======================================
GET /api/v1/metrics/activity     — user's meaningful event metrics
GET /api/v1/metrics/benchmark    — privacy-safe platform benchmark summary
GET /api/v1/venture/safety       — "what not to do yet" deterministic warnings
GET /api/v1/metrics/platform-longitudinal-outcomes — allowlisted suppressed aggregate KPIs
"""
import logging
import os

from flask import Blueprint, current_app, jsonify

from src.utils.auth import verify_session_token
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

metrics_bp = Blueprint('metrics', __name__)


def _profile_readiness_score(profile) -> int | None:
    """Return a 0-100 founder readiness score from the profile dimensions."""
    if not profile:
        return None

    if getattr(profile, 'confidence_score', None) is not None:
        return profile.confidence_score

    scores = [
        getattr(profile, name, None)
        for name in (
            'financial_readiness_score',
            'time_capacity_score',
            'personal_stability_score',
            'motivation_quality_score',
            'skills_experience_score',
            'founder_idea_fit_score',
            'founder_market_fit_score',
            'idea_clarity_score',
            'market_validity_score',
            'business_model_score',
            'legal_employment_score',
            'health_energy_score',
            'network_mentorship_score',
        )
    ]
    numeric_scores = [s for s in scores if isinstance(s, (int, float))]
    if numeric_scores:
        return round(sum(numeric_scores) / len(numeric_scores))

    level = getattr(profile, 'overall_readiness_level', None)
    if isinstance(level, int):
        return max(0, min(100, 100 - level * 20))

    return None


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
    """Return minimum-sample aggregates without exposing individual users."""
    _user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.services.meaningful_activity_service import meaningful_activity_service

    return jsonify({
        'benchmark': meaningful_activity_service.get_benchmark_summary(),
    }), 200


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


# ── TASK-12: Platform KPIs (retired pending an admin authorization model) ────
@metrics_bp.route('/metrics/platform-kpis', methods=['GET'])
@limiter.limit('30 per hour')
def get_platform_kpis():
    """Retire platform-wide diagnostics until a real admin role exists."""
    _user, _s, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code
    return jsonify({'error': 'Platform diagnostics require an administrator role.'}), 403


def _configured_mao_report_user_ids() -> set[int]:
    """Read the fail-closed owner allowlist; this app has no general admin role."""
    configured = current_app.config.get('MAO_REPORT_USER_IDS')
    if configured is None:
        configured = os.getenv('MAO_REPORT_USER_IDS', '')
    if isinstance(configured, (list, tuple, set)):
        values = configured
    else:
        values = str(configured or '').split(',')
    allowed = set()
    for value in values:
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            continue
        if parsed > 0:
            allowed.add(parsed)
    return allowed


def _configured_longitudinal_report_user_ids() -> set[int]:
    """Read the fail-closed allowlist for sensitive longitudinal aggregates."""
    configured = current_app.config.get('LONGITUDINAL_OUTCOME_REPORT_USER_IDS')
    if configured is None:
        configured = os.getenv('LONGITUDINAL_OUTCOME_REPORT_USER_IDS', '')
    values = configured if isinstance(configured, (list, tuple, set)) else str(configured or '').split(',')
    allowed = set()
    for value in values:
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            continue
        if parsed > 0:
            allowed.add(parsed)
    return allowed


@metrics_bp.route('/metrics/platform-mao', methods=['GET'])
@limiter.limit('30 per hour')
def get_platform_mao():
    """Return aggregate MAO data only to explicitly configured report owners."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    if user.id not in _configured_mao_report_user_ids():
        return jsonify({
            'error': 'Platform MAO reporting is not enabled for this account.',
            'success': False,
        }), 403

    from src.services.meaningful_action_outcome_metrics import (
        MeaningfulActionOutcomeMetricsService,
    )

    return jsonify({
        'meaningful_action_outcome': MeaningfulActionOutcomeMetricsService().calculate(),
    }), 200


@metrics_bp.route('/metrics/platform-longitudinal-outcomes', methods=['GET'])
@limiter.limit('30 per hour')
def get_platform_longitudinal_outcomes():
    """Return only consent-scoped, small-cell-suppressed impact metrics."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    if user.id not in _configured_longitudinal_report_user_ids():
        return jsonify({
            'error': 'Longitudinal outcome reporting is not enabled for this account.',
            'success': False,
        }), 403

    from src.services.longitudinal_outcome_metrics import LongitudinalOutcomeMetricsService

    return jsonify({
        'longitudinal_outcomes': LongitudinalOutcomeMetricsService().calculate(),
    }), 200


# ── TASK-12 / S10-1: User progress metrics ───────────────────────────────────
@metrics_bp.route('/metrics/user-progress', methods=['GET'])
@limiter.limit('60 per hour')
def get_user_progress():
    """
    TASK-12 / S10-1: Return personal progress metrics — readiness delta, meaningful actions.
    CEO §2.5: "Meaningful activity tracking."

    S10-1: Now includes full MeaningfulActivityService metrics +
    external_ready_output_count, re_entry_after_inactivity flag.
    """
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code

    try:
        from datetime import datetime, timedelta
        from src.models.founder_profile import FounderReadinessProfile, PhaseGate
        from src.models.user_action import UserAction
        from src.services.meaningful_activity_service import meaningful_activity_service

        # Full MeaningfulActivityService metrics
        activity_metrics = meaningful_activity_service.get_user_metrics(user.id)

        # Latest vs previous profile readiness score
        profiles = (
            FounderReadinessProfile.query
            .filter_by(user_id=user.id)
            .order_by(FounderReadinessProfile.version.desc())
            .limit(2)
            .all()
        )
        current_readiness = _profile_readiness_score(profiles[0]) if profiles else None
        readiness_delta = None
        if len(profiles) >= 2:
            previous_readiness = _profile_readiness_score(profiles[1])
            if current_readiness is not None and previous_readiness is not None:
                readiness_delta = current_readiness - previous_readiness

        # Meaningful actions in last 30 days
        month_ago = datetime.utcnow() - timedelta(days=30)
        actions_30d = UserAction.query.filter(
            UserAction.user_id == user.id,
            UserAction.proposed_at >= month_ago,
        ).count()
        approved_30d = UserAction.query.filter(
            UserAction.user_id == user.id,
            UserAction.proposed_at >= month_ago,
            UserAction.approval_status.in_([
                'APPROVED', 'EXECUTING', 'MANUAL_SEND_REQUIRED',
                'CONNECTION_REQUIRED', 'DRAFT_ONLY', 'EXECUTED', 'OUTCOME_RECORDED',
            ]),
        ).count()

        # S10-1: Validated phase count from phase gates
        validated_phase_count = PhaseGate.query.filter_by(
            user_id=user.id, status='VALIDATED_COMPLETE'
        ).count()

        # S10-1: External-ready deliverables (approved deliverables)
        try:
            from src.models.deliverable import PhaseDeliverable
            external_ready_count = PhaseDeliverable.query.filter_by(
                user_id=user.id, approval_status='APPROVED'
            ).count()
        except Exception:
            external_ready_count = 0

        # S10-1: Re-entry after inactivity — true if last action was >14 days ago
        # and user has recent activity in last 7 days
        re_entry_after_inactivity = False
        try:
            two_weeks_ago = datetime.utcnow() - timedelta(days=14)
            one_week_ago = datetime.utcnow() - timedelta(days=7)
            had_gap = UserAction.query.filter(
                UserAction.user_id == user.id,
                UserAction.proposed_at < two_weeks_ago,
            ).count() > 0
            recent_activity = UserAction.query.filter(
                UserAction.user_id == user.id,
                UserAction.proposed_at >= one_week_ago,
            ).count() > 0
            re_entry_after_inactivity = had_gap and recent_activity
        except Exception:
            pass

        return jsonify({
            'current_readiness_score':   current_readiness,
            'readiness_delta_vs_prev':   readiness_delta,
            'actions_proposed_30d':      actions_30d,
            'actions_approved_30d':      approved_30d,
            'approval_rate':             round(approved_30d / actions_30d, 2) if actions_30d else None,
            # S10-1 additions
            'validated_phase_count':     validated_phase_count,
            'external_ready_count':      external_ready_count,
            're_entry_after_inactivity': re_entry_after_inactivity,
            'activity': activity_metrics,
            'computed_at':               datetime.utcnow().isoformat(),
        }), 200
    except Exception as exc:
        logger.warning(
            "User progress metrics failed error_type=%s",
            type(exc).__name__,
        )
        return jsonify({'error': 'Could not compute progress metrics'}), 500
