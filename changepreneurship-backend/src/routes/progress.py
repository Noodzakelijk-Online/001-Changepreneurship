"""
Progress API ΓÇö Sprint 6 (S6-04)
=================================
Endpoints:
  GET  /api/v1/progress/dashboard      ΓÇö full dashboard aggregation
  GET  /api/v1/progress/phases         ΓÇö 7-phase status list
  GET  /api/v1/progress/current-phase  ΓÇö current/active phase
  GET  /api/v1/progress/next-action    ΓÇö recommended next step
  GET  /api/v1/progress/blockers       ΓÇö active blockers
  POST /api/v1/benchmark/outcome       ΓÇö record anonymised outcome
  GET  /api/v1/benchmark/insight       ΓÇö get benchmark message
"""
import logging

from flask import Blueprint, request, jsonify

from src.services.progress_dashboard_service import ProgressDashboardService
from src.services.venture_state_service import VentureStateService
from src.services.benchmark_intelligence_service import (
    BenchmarkIntelligenceService, ALL_METRIC_TYPES,
)
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

progress_bp = Blueprint('progress', __name__)

_dashboard_svc  = ProgressDashboardService()
_venture_state  = VentureStateService()
_benchmark_svc  = BenchmarkIntelligenceService()


def _benchmark_profile_context(user_id):
    """Load cohort dimensions from this user's saved venture/profile only."""
    try:
        from src.models.venture_record import VentureRecord
        from src.models.founder_profile import FounderReadinessProfile

        venture = VentureRecord.query.filter_by(user_id=user_id, is_active=True).first()
        profile = FounderReadinessProfile.query.filter_by(user_id=user_id).first()
        return {
            'founder_type': getattr(profile, 'founder_type', None) or 'UNKNOWN',
            'venture_type': getattr(venture, 'venture_type', None) or 'UNKNOWN',
            'sector': getattr(venture, 'sector', None) or None,
        }
    except Exception as exc:
        logger.warning(
            '[Progress] Benchmark profile context unavailable user_id=%d error_type=%s',
            user_id,
            type(exc).__name__,
        )
        return {'founder_type': 'UNKNOWN', 'venture_type': 'UNKNOWN', 'sector': None}


# ---------------------------------------------------------------------------
# GET /api/v1/progress/dashboard
# ---------------------------------------------------------------------------
def get_dashboard():
    """Full user progress dashboard."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    try:
        data = _dashboard_svc.get_user_dashboard(user.id)
        return jsonify({'dashboard': data}), 200
    except Exception as exc:
        logger.error(
            '[Progress] get_dashboard user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'Failed to load dashboard'}), 500


# ---------------------------------------------------------------------------
# GET /api/v1/progress/phases
# ---------------------------------------------------------------------------
@progress_bp.route('/progress/phases', methods=['GET'])
@limiter.limit('600 per hour')
def get_phases():
    """7-phase status list — proxies /venture/state (single source of truth)."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    try:
        state = _venture_state.get_or_compute(user.id)
        gates = state.get('phase_gates', {})
        # Reshape to legacy {phases: [...]} format for backward compat
        phases = []
        for phase_id, gate in gates.items():
            phases.append({
                'id': phase_id,
                'status': gate.get('status', 'NOT_STARTED'),
                'progress_percentage': gate.get('progress_percentage', 0),
                'locked': gate.get('locked', False),
                'completed_at': gate.get('completed_at'),
            })
        phases.sort(key=lambda p: gate.get('order', 99) if (gate := gates.get(p['id'])) else 99)
        # T2: canonical status — count only VALIDATED_COMPLETE (not DRAFT_COMPLETE) as completed
        completed = sum(1 for p in phases if p['status'] == 'VALIDATED_COMPLETE')
        draft = sum(1 for p in phases if p['status'] == 'DRAFT_COMPLETE')
        return jsonify({'phases': phases, 'stats': {'completed': completed, 'draft': draft, 'total': len(phases)}}), 200
    except Exception as exc:
        logger.error(
            '[Progress] get_phases user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'Failed to load phases'}), 500


# ---------------------------------------------------------------------------
# GET /api/v1/progress/current-phase
# ---------------------------------------------------------------------------
def get_current_phase():
    """Returns the current/active phase summary — proxies VentureState (single source of truth)."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    try:
        # T1-fix: use current_phase_id (string phase id) not current_phase (int order number)
        state = _venture_state.get_or_compute(user.id)
        gates = state.get('phase_gates', {})
        current_phase_id = state.get('current_phase_id')
        if current_phase_id and current_phase_id in gates:
            gate = gates[current_phase_id]
            summary = {
                'id': current_phase_id,
                'name': gate.get('name', current_phase_id),
                'order': gate.get('order', state.get('current_phase_num')),
                'status': gate.get('status', 'NOT_STARTED'),
                'canonical_status': gate.get('status', 'NOT_STARTED'),
                'progress_percentage': gate.get('progress_percentage', 0),
                'locked': gate.get('locked', False),
            }
        else:
            summary = {'id': None, 'status': 'UNKNOWN', 'canonical_status': 'UNKNOWN'}
        return jsonify({'current_phase': summary}), 200
    except Exception as exc:
        logger.error(
            '[Progress] get_current_phase user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'Failed to load current phase'}), 500


# ---------------------------------------------------------------------------
# GET /api/v1/progress/next-action
# ---------------------------------------------------------------------------
@progress_bp.route('/progress/next-action', methods=['GET'])
@limiter.limit('30 per hour')
def get_next_action():
    """Recommended next step — proxies VentureState (single source of truth)."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    try:
        # T2-fix: VentureState stores it as 'next_required_action' (not 'next_action')
        state = _venture_state.get_or_compute(user.id)
        vs_action = state.get('next_required_action') or {}
        # Reshape to legacy {next_action: {phase_id, action, reason, priority}} shape
        action = {
            'phase_id': vs_action.get('phase_id', vs_action.get('phase')),
            'action': vs_action.get('message', 'Review your progress and identify next steps'),
            'reason': vs_action.get('type', ''),
            'priority': vs_action.get('priority', 'NORMAL'),
            'url': vs_action.get('url'),
            'type': vs_action.get('type'),
        }
        return jsonify({'next_action': action}), 200
    except Exception as exc:
        logger.error(
            '[Progress] get_next_action user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'Failed to compute next action'}), 500


# ---------------------------------------------------------------------------
# GET /api/v1/progress/blockers
# ---------------------------------------------------------------------------
@progress_bp.route('/progress/blockers', methods=['GET'])
@limiter.limit('60 per hour')
def get_blockers():
    """Active blockers — proxies VentureState (single source of truth)."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    try:
        # T2-fix: read from VentureStateService — canonical blockers list
        state = _venture_state.get_or_compute(user.id)
        blockers = state.get('blockers', [])
        return jsonify({'blockers': blockers, 'count': len(blockers)}), 200
    except Exception as exc:
        logger.error(
            '[Progress] get_blockers user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'Failed to load blockers'}), 500


# ---------------------------------------------------------------------------
# POST /api/v1/benchmark/outcome
# ---------------------------------------------------------------------------
def record_benchmark_outcome():
    """
    Record an anonymised benchmark outcome.
    Body: {metric_type, metric_value, phase_id}. Cohort dimensions are loaded
    from the authenticated user's saved venture and founder profile.
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Request body must be a JSON object'}), 400

    metric_type  = data.get('metric_type', '')
    metric_value = data.get('metric_value', {})
    phase_id     = data.get('phase_id', 'UNKNOWN')
    cohort = _benchmark_profile_context(user.id)

    if metric_type not in ALL_METRIC_TYPES:
        return jsonify({
            'error': 'Invalid metric_type',
            'valid_types': sorted(ALL_METRIC_TYPES),
        }), 400

    if not isinstance(metric_value, dict):
        return jsonify({'error': 'metric_value must be an object'}), 400

    recorded = _benchmark_svc.record_outcome(
        user_id      = user.id,
        metric_type  = metric_type,
        metric_value = metric_value,
        founder_type = cohort['founder_type'],
        venture_type = cohort['venture_type'],
        phase_id     = phase_id,
        sector       = cohort['sector'],
    )

    if recorded:
        return jsonify({'recorded': True, 'message': 'Outcome recorded anonymously'}), 201
    return jsonify({'recorded': False, 'message': 'Opted out or invalid metric ΓÇö not recorded'}), 200


# ---------------------------------------------------------------------------
# GET /api/v1/benchmark/insight
# ---------------------------------------------------------------------------
@progress_bp.route('/benchmark/insight', methods=['GET'])
@limiter.limit('60 per hour')
def get_benchmark_insight():
    """
    Returns a benchmark insight message for the user's current context.
    Query params: metric_type, founder_type, venture_type, phase_id
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    metric_type  = request.args.get('metric_type', '')
    phase_id     = request.args.get('phase_id', 'UNKNOWN')
    cohort = _benchmark_profile_context(user.id)

    if metric_type not in ALL_METRIC_TYPES:
        return jsonify({
            'error': 'Invalid metric_type',
            'valid_types': sorted(ALL_METRIC_TYPES),
        }), 400

    message = _benchmark_svc.get_personalized_benchmark_message(
        user_id      = user.id,
        metric_type  = metric_type,
        founder_type = cohort['founder_type'],
        venture_type = cohort['venture_type'],
        phase_id     = phase_id,
        sector       = cohort['sector'],
    )

    return jsonify({
        'message':      message,
        'has_data':     message is not None,
        'metric_type':  metric_type,
        'phase_id':     phase_id,
    }), 200
