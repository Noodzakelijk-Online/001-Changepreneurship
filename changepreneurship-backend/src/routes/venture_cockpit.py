"""
Venture Cockpit API — P3-1 + P4-1
===================================
GET /api/v1/venture/cockpit
GET /api/v1/venture/progress-summary  (P3-2)
GET /api/v1/venture/guidance           (P4-1)

CEO-grade 30-second situational awareness view.
All data from canonical backend sources — no frontend-only completion truth.
"""
import logging

from flask import Blueprint, jsonify

from src.services.venture_cockpit_service import VentureCockpitService
from src.services.venture_guidance_service import VentureGuidanceService
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

venture_cockpit_bp = Blueprint('venture_cockpit', __name__)
_cockpit_svc = VentureCockpitService()
_guidance_svc = VentureGuidanceService()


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


# ---------------------------------------------------------------------------
# GET /api/v1/venture/progress-summary  — P3-2
# ---------------------------------------------------------------------------
@venture_cockpit_bp.route('/venture/progress-summary', methods=['GET'])
@limiter.limit('300 per hour')
def get_progress_summary():
    """
    P3-2: Minimal progress/outcome snapshot for the CEO loop.

    Returns a simple activity summary from real data: UserAction + VentureState.
    No fake benchmark precision — benchmark_status is 'insufficient_data' until
    enough actions + outcomes are recorded.

    Response shape:
    {
      "actions_taken": N,
      "waiting_items": N,
      "responses_received": N,
      "outcomes_recorded": N,
      "next_follow_up": "ISO datetime or null",
      "main_blocker": "string or null",
      "latest_learning": "string or null",
      "benchmark_status": "insufficient_data | early_data | sufficient"
    }
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        from src.models.user_action import UserAction
        from src.services.venture_state_service import VentureStateService

        # Actions taken = EXECUTED or OUTCOME_RECORDED (user completed something)
        actions_taken = UserAction.query.filter(
            UserAction.user_id == user.id,
            UserAction.approval_status.in_(['EXECUTED', 'OUTCOME_RECORDED']),
        ).count()

        # Waiting items = MANUAL_SEND_REQUIRED or EXECUTED without outcome yet
        waiting_items = UserAction.query.filter(
            UserAction.user_id == user.id,
            UserAction.approval_status.in_(['MANUAL_SEND_REQUIRED', 'EXECUTED']),
        ).count()

        # Responses received = REPLIED_POSITIVE, REPLIED, MEETING_BOOKED, BOOKED_MEETING
        responses_received = UserAction.query.filter(
            UserAction.user_id == user.id,
            UserAction.outcome_type.in_([
                'REPLIED_POSITIVE', 'REPLIED', 'MEETING_BOOKED', 'BOOKED_MEETING',
                'VALIDATION_SIGNAL_POSITIVE', 'VALIDATED_ASSUMPTION', 'CUSTOMER_INTEREST',
            ]),
        ).count()

        # Outcomes recorded = any action with outcome_type set
        outcomes_recorded = UserAction.query.filter(
            UserAction.user_id == user.id,
            UserAction.approval_status == 'OUTCOME_RECORDED',
        ).count()

        # Next follow-up = earliest next_follow_up_at in outcome_data among waiting actions
        next_follow_up = None
        waiting_actions = UserAction.query.filter(
            UserAction.user_id == user.id,
            UserAction.approval_status.in_(['MANUAL_SEND_REQUIRED', 'EXECUTED']),
        ).all()
        follow_up_dates = [
            a.outcome_data.get('next_follow_up_at')
            for a in waiting_actions
            if isinstance(a.outcome_data, dict) and a.outcome_data.get('next_follow_up_at')
        ]
        if follow_up_dates:
            next_follow_up = min(follow_up_dates)

        # Main blocker = from VentureState.blockers (canonical source)
        main_blocker = None
        try:
            state = VentureStateService().get_or_compute(user.id)
            blockers = state.get('blockers') or []
            if blockers:
                b = blockers[0]
                main_blocker = b.get('description') or b.get('reason') or str(b)
        except Exception:
            pass

        # Latest learning = most recent INSIGHT_COLLECTED or INVALIDATED_ASSUMPTION outcome
        latest_learning = None
        learning_action = UserAction.query.filter(
            UserAction.user_id == user.id,
            UserAction.outcome_type.in_(['INSIGHT_COLLECTED', 'INVALIDATED_ASSUMPTION',
                                         'VALIDATION_SIGNAL_NEGATIVE']),
        ).order_by(UserAction.outcome_recorded_at.desc().nullslast()).first()
        if learning_action:
            latest_learning = learning_action.outcome_summary

        # Benchmark status — honest: insufficient until >5 outcomes recorded
        if outcomes_recorded >= 10:
            benchmark_status = 'sufficient'
        elif outcomes_recorded >= 3:
            benchmark_status = 'early_data'
        else:
            benchmark_status = 'insufficient_data'

        return jsonify({
            'actions_taken': actions_taken,
            'waiting_items': waiting_items,
            'responses_received': responses_received,
            'outcomes_recorded': outcomes_recorded,
            'next_follow_up': next_follow_up,
            'main_blocker': main_blocker,
            'latest_learning': latest_learning,
            'benchmark_status': benchmark_status,
        }), 200

    except Exception:
        logger.exception('[ProgressSummary] failed for user_id=%d', user.id)
        return jsonify({'error': 'progress_summary_failed'}), 500


# ---------------------------------------------------------------------------
# GET /api/v1/venture/guidance  — P4-1
# ---------------------------------------------------------------------------
@venture_cockpit_bp.route('/venture/guidance', methods=['GET'])
@limiter.limit('300 per hour')
def get_venture_guidance():
    """
    P4-1: Deterministic guidance — one next responsible action and full context.

    Composes from VentureStateService, VentureSafetyGuidanceService,
    UserAction model, EvidenceLedger, VOS MetricRecords.

    Response keys:
      current_position, what_changed, next_responsible_action,
      do_not_do_yet, pending_approvals, waiting_items, stale_items,
      outcome_summary, source_state_version, computed_at
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    guidance = _guidance_svc.build(user.id)
    if 'error' in guidance:
        return jsonify(guidance), 500
    return jsonify({'guidance': guidance}), 200


# ---------------------------------------------------------------------------
# GET /api/v1/venture/score-freshness  — P6-1
# ---------------------------------------------------------------------------
@venture_cockpit_bp.route('/venture/score-freshness', methods=['GET'])
@limiter.limit('120 per hour')
def get_score_freshness():
    """
    P6-1: Score freshness summary for all tracked dimensions.

    Response:
      {
        dimensions: [ { dimension, status, score, confidence, freshness_state,
                        last_evidence_at, stale_at, expired_at, trend,
                        reason, consequence, allowed_path, unlock_action,
                        affected_documents, is_sensitive }, ... ],
        has_stale: bool,
        has_expired: bool,
        stale_count: int,
        expired_count: int,
        unknown_count: int,
      }
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        from src.services.score_freshness_service import ScoreFreshnessService
        summary = ScoreFreshnessService().freshness_summary(user.id)
        return jsonify({'score_freshness': summary}), 200
    except Exception:
        logger.exception('[ScoreFreshness] failed for user_id=%d', user.id)
        return jsonify({'error': 'score_freshness_failed'}), 500


# ---------------------------------------------------------------------------
# GET /api/v1/venture/low-score-messages  — P6-2
# ---------------------------------------------------------------------------
@venture_cockpit_bp.route('/venture/low-score-messages', methods=['GET'])
@limiter.limit('120 per hour')
def get_low_score_messages():
    """
    P6-2: Low Score Communication Contract — 6-part messages for all low/blocked dimensions.

    Every item includes: status_label, dimension_name, reason, consequence,
    allowed_path, unlock_action (CEO Section 6.1 six-part format).

    Sensitive dimensions (financial, legal, health) do not show raw score prominently.

    Response:
      {
        messages: [ { status_label, dimension_name, reason, consequence,
                      allowed_path, unlock_action, dimension, score,
                      is_sensitive, show_score_prominently,
                      freshness_state, confidence }, ... ],
        count: int,
      }
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        from src.services.low_score_communication_service import LowScoreCommunicationService
        messages = LowScoreCommunicationService().format_all_low_scores(user.id)
        return jsonify({'messages': messages, 'count': len(messages)}), 200
    except Exception:
        logger.exception('[LowScore] failed for user_id=%d', user.id)
        return jsonify({'error': 'low_score_messages_failed'}), 500


# ---------------------------------------------------------------------------
# GET /api/v1/venture/founder-matrix  — P7-1
# ---------------------------------------------------------------------------
@venture_cockpit_bp.route('/venture/founder-matrix', methods=['GET'])
@limiter.limit('120 per hour')
def get_founder_matrix():
    """
    P7-1: Founder Operating Matrix — overlay classification and guidance modifiers.

    Response:
      {
        founder_matrix: {
          primary_overlay, secondary_overlays, all_overlays, confidence,
          evidence_used, support_style, routing_modifiers, safety_modifiers,
          benchmark_cohort_hints, user_confirmed, overlay_details
        }
      }
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        from src.services.venture_state_service import VentureStateService
        state = VentureStateService().get_or_compute(user.id)
        matrix = state.get('founder_matrix')
        if not matrix:
            state = VentureStateService().compute(user.id)
            matrix = state.get('founder_matrix')
        return jsonify({
            'founder_matrix': matrix,
            'source_state_version': (state.get('source_version') or {}).get('inputs_hash'),
            'source': 'venture_state',
        }), 200
    except Exception:
        logger.exception('[FounderMatrix] failed for user_id=%d', user.id)
        return jsonify({'error': 'founder_matrix_failed'}), 500
