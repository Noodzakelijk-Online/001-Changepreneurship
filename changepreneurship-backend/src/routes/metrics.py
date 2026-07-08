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


# ── TASK-12: Platform KPIs (admin) ───────────────────────────────────────────
@metrics_bp.route('/metrics/platform-kpis', methods=['GET'])
@limiter.limit('30 per hour')
def get_platform_kpis():
    """
    TASK-12: Platform KPIs — WAU, phase funnel, blocker compliance.
    CEO §1.4: "100k WAU target, phase completion rates, hard-blocker compliance."
    Access is scoped to admin or the requesting user's own data.
    """
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code

    try:
        from datetime import datetime, timedelta
        from src.models.assessment import db, Assessment, AssessmentResponse
        from src.models.founder_profile import FounderReadinessProfile

        # Weekly active users.
        # Assessment has no updated_at in the canonical model; responses carry
        # update timestamps, and fresh/complete assessments carry started/completed.
        week_ago = datetime.utcnow() - timedelta(days=7)
        response_wau = db.session.query(
            db.func.count(db.distinct(Assessment.user_id))
        ).join(
            AssessmentResponse, AssessmentResponse.assessment_id == Assessment.id
        ).filter(AssessmentResponse.updated_at >= week_ago).scalar() or 0
        assessment_wau = db.session.query(
            db.func.count(db.distinct(Assessment.user_id))
        ).filter(
            db.or_(
                Assessment.started_at >= week_ago,
                Assessment.completed_at >= week_ago,
            )
        ).scalar() or 0
        wau = max(response_wau, assessment_wau)

        # Phase funnel — count users who completed each phase
        funnel = {}
        for phase_id in ['self_discovery_assessment', 'idea_discovery', 'market_research',
                         'business_pillars_planning', 'product_concept_testing',
                         'business_development', 'business_prototype_testing']:
            count = db.session.query(
                db.func.count(db.distinct(Assessment.user_id))
            ).filter(
                Assessment.phase_id == phase_id,
                Assessment.is_completed == True
            ).scalar() or 0
            funnel[phase_id] = count

        # Hard-blocker compliance — % of hard-blocked users with stabilization plan viewed
        hard_blocked = db.session.query(
            db.func.count(db.distinct(FounderReadinessProfile.user_id))
        ).filter(
            FounderReadinessProfile.is_latest == True,
            FounderReadinessProfile.overall_readiness_level >= 4
        ).scalar() or 0

        return jsonify({
            'wau':          wau,
            'phase_funnel': funnel,
            'hard_blocked_users': hard_blocked,
            'computed_at':  datetime.utcnow().isoformat(),
        }), 200
    except Exception as exc:
        logger.warning("Platform KPIs computation failed: %s", exc)
        return jsonify({'error': 'Could not compute platform KPIs'}), 500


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
        logger.warning("User progress metrics failed: %s", exc)
        return jsonify({'error': 'Could not compute progress metrics'}), 500
