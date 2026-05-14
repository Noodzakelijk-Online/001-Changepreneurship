"""
Post-Journey API — P0
======================
Endpoints:
  GET  /api/v1/post-journey/decision         — post-journey status and operating mode decision
  GET  /api/v1/post-journey/roadmap          — 30/60/90-day roadmap for the recommended mode
  GET  /api/v1/post-journey/export-package   — full export bundle (P7 of plan)
  GET  /api/v1/post-journey/modes            — list of all available operating modes

CEO §2.4: Completion is a graduation into an operating mode, not a dead end.
"""
import logging

from flask import Blueprint, jsonify, request

from src.utils.auth import verify_session_token
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

post_journey_bp = Blueprint('post_journey', __name__)

# ---------------------------------------------------------------------------
# GET /api/v1/post-journey/decision
# ---------------------------------------------------------------------------
@post_journey_bp.route('/post-journey/decision', methods=['GET'])
@limiter.limit('120 per hour')
def get_post_journey_decision():
    """
    Returns post-journey graduation status, recommended operating mode,
    and next responsible action.

    200 response when journey is post-journey.
    200 with journey_stage=IN_PROGRESS when phases not complete.
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        from src.services.post_journey_decision_service import PostJourneyDecisionService
        decision = PostJourneyDecisionService().compute(user.id)
        return jsonify(decision), 200
    except Exception:
        logger.exception('[PostJourney] decision failed for user_id=%d', user.id)
        return jsonify({'error': 'post_journey_decision_failed'}), 500


# ---------------------------------------------------------------------------
# GET /api/v1/post-journey/roadmap?mode=operations
# ---------------------------------------------------------------------------
@post_journey_bp.route('/post-journey/roadmap', methods=['GET'])
@limiter.limit('600 per hour')
def get_post_journey_roadmap():
    """
    Returns 30/60/90-day roadmap for a given operating mode.
    Query param: mode (default: from decision service)
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    mode_id = request.args.get('mode', None)

    try:
        # Get decision to determine mode if not specified
        from src.services.post_journey_decision_service import PostJourneyDecisionService
        from src.services.post_journey_roadmap_service import PostJourneyRoadmapService
        from src.services.venture_state_service import VentureStateService

        state = VentureStateService().get_or_compute(user.id)
        decision_service = PostJourneyDecisionService()
        decision = decision_service.compute(user.id, state=state)
        phase7_report = decision.get('business_prototype_test_report') or decision_service.get_phase7_report(user.id)

        if mode_id is None:
            mode_id = decision.get('recommended_mode', 'operations')

        roadmap = PostJourneyRoadmapService().build(
            user_id=user.id,
            mode_id=mode_id,
            state=state,
            phase7_report=phase7_report,
        )

        return jsonify({
            'decision_summary': {
                'graduation_status':  decision.get('graduation_status'),
                'graduation_label':   decision.get('graduation_label'),
                'recommended_mode':   decision.get('recommended_mode'),
                'mode_label':         decision.get('mode_label'),
                'phase7_decision':    decision.get('phase7_decision'),
            },
            'roadmap': roadmap,
        }), 200
    except Exception:
        logger.exception('[PostJourney] roadmap failed for user_id=%d', user.id)
        return jsonify({'error': 'post_journey_roadmap_failed'}), 500


# ---------------------------------------------------------------------------
# GET /api/v1/post-journey/modes
# ---------------------------------------------------------------------------
@post_journey_bp.route('/post-journey/modes', methods=['GET'])
@limiter.limit('120 per hour')
def get_post_journey_modes():
    """
    Returns the full list of operating modes a graduated founder can switch into.
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    from src.services.post_journey_decision_service import (
        _STATUS_TO_MODE, GRADUATION_STATUS_LABELS
    )

    modes = [
        {
            'mode_id': v['mode_id'],
            'mode_label': v['mode_label'],
            'description': v['description'],
            'primary_url': v['primary_url'],
        }
        for v in _STATUS_TO_MODE.values()
    ]

    # Deduplicate by mode_id (some statuses share a mode)
    seen = set()
    unique_modes = []
    for m in modes:
        if m['mode_id'] not in seen:
            seen.add(m['mode_id'])
            unique_modes.append(m)

    return jsonify({'modes': unique_modes}), 200


# ---------------------------------------------------------------------------
# GET /api/v1/post-journey/export-package
# ---------------------------------------------------------------------------
@post_journey_bp.route('/post-journey/export-package', methods=['GET'])
@limiter.limit('20 per hour')
def get_export_package():
    """
    P7: Returns a complete export bundle containing:
      - venture_summary
      - phase_gates summary
      - phase 7 report
      - post-journey decision
      - roadmap
      - founder matrix
      - evidence summary
      - deliverables summary

    Intended for: mentor sharing, board prep, investor review.
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        from src.services.venture_state_service import VentureStateService
        from src.services.post_journey_decision_service import PostJourneyDecisionService
        from src.services.post_journey_roadmap_service import PostJourneyRoadmapService

        state = VentureStateService().get_or_compute(user.id)
        decision_service = PostJourneyDecisionService()
        decision = decision_service.compute(user.id, state=state)
        mode_id = decision.get('recommended_mode', 'operations')
        phase7_report = decision.get('business_prototype_test_report') or decision_service.get_phase7_report(user.id)
        roadmap = PostJourneyRoadmapService().build(user.id, mode_id, state=state, phase7_report=phase7_report)

        # Build clean phase gates summary for export
        phase_gates = state.get('phase_gates', {})
        gates_summary = {
            pid: {
                'name': g.get('name'),
                'status': g.get('status'),
                'validated': g.get('validated'),
                'completed_at': g.get('completed_at'),
            }
            for pid, g in phase_gates.items()
        }

        # Deliverables summary with export readiness labels.
        deliverables = {
            dk: {
                'exists': dv.get('exists'),
                'status': dv.get('effective_status') or dv.get('status'),
                'confidence_score': dv.get('confidence_score'),
                'readiness_label': _artifact_readiness(dv, state, decision),
            }
            for dk, dv in (state.get('deliverables') or {}).items()
        }
        artifacts = _build_export_artifacts(state, decision, roadmap, phase7_report, deliverables)

        founder_matrix = state.get('founder_matrix', {})
        founder_matrix_summary = {
            'primary_overlay': founder_matrix.get('primary_overlay'),
            'confidence': founder_matrix.get('confidence'),
            'recommended_route': founder_matrix.get('recommended_route'),
            'operating_recommendation': founder_matrix.get('operating_recommendation'),
            'overlay_details': founder_matrix.get('overlay_details'),
        }

        from datetime import datetime
        return jsonify({
            'export_type': 'post_journey_package',
            'generated_at': datetime.utcnow().isoformat(),
            'user_id': user.id,
            'venture_summary': state.get('venture_summary'),
            'phase_gates_summary': gates_summary,
            'validated_count': state.get('validated_complete_count', 0),
            'evidence_summary': state.get('evidence_summary'),
            'deliverables_summary': deliverables,
            'artifacts': artifacts,
            'business_prototype_test_report': phase7_report,
            'export_readiness': _export_readiness(artifacts),
            'founder_matrix_summary': founder_matrix_summary,
            'post_journey_decision': decision,
            'roadmap': roadmap,
            'source_version': state.get('source_version'),
        }), 200

    except Exception:
        logger.exception('[PostJourney] export-package failed for user_id=%d', user.id)
        return jsonify({'error': 'export_package_failed'}), 500


def _artifact_readiness(deliverable: dict, state: dict, decision: dict) -> str:
    status = deliverable.get('effective_status') or deliverable.get('status')
    evidence = state.get('evidence_summary') or {}
    direct = (evidence.get('direct_count') or 0) + (evidence.get('behavioral_count') or 0)
    has_blocker = any((b.get('level') or 0) >= 4 for b in (state.get('blockers') or []))

    if has_blocker:
        return 'BLOCKED'
    if status in ('STALE', 'INVALIDATED'):
        return 'STALE'
    if not deliverable.get('exists') or status in (None, 'MISSING'):
        return 'BLOCKED'
    if status == 'APPROVED' and direct >= 2 and decision.get('journey_stage') == 'POST_JOURNEY':
        return 'EXTERNAL_READY'
    if status in ('APPROVED', 'DRAFT'):
        return 'INTERNAL_ONLY'
    return 'NEEDS_REVIEW'


def _build_export_artifacts(
    state: dict,
    decision: dict,
    roadmap: dict,
    phase7_report: dict,
    deliverables: dict,
) -> list:
    def artifact(artifact_id, title, readiness, source, warnings=None):
        return {
            'artifact_id': artifact_id,
            'title': title,
            'readiness_label': readiness,
            'source': source,
            'warnings': warnings or [],
        }

    readiness = decision.get('readiness') or {}
    phase7_ready = 'EXTERNAL_READY' if phase7_report and readiness.get('export') == 'EXTERNAL_READY' else 'INTERNAL_ONLY'
    if not phase7_report:
        phase7_ready = 'BLOCKED'

    return [
        artifact('venture_snapshot', 'Venture Snapshot', 'INTERNAL_ONLY', 'venture_state'),
        artifact('founder_readiness_summary', 'Founder Readiness Summary', 'INTERNAL_ONLY', 'founder_matrix'),
        artifact('clarified_venture_concept', 'Clarified Venture Concept', deliverables.get('venture_concept', {}).get('readiness_label', 'NEEDS_REVIEW'), 'deliverables'),
        artifact('market_validity_report', 'Market Validity Report', deliverables.get('market_validity_report', {}).get('readiness_label', 'NEEDS_REVIEW'), 'deliverables'),
        artifact('business_pillars_blueprint', 'Business Pillars Blueprint', deliverables.get('business_pillars_blueprint', {}).get('readiness_label', 'NEEDS_REVIEW'), 'deliverables'),
        artifact('concept_test_result', 'Concept Test Result', deliverables.get('concept_test_result', {}).get('readiness_label', 'NEEDS_REVIEW'), 'deliverables'),
        artifact('venture_environment', 'Venture Environment', deliverables.get('venture_environment', {}).get('readiness_label', 'NEEDS_REVIEW'), 'deliverables'),
        artifact('business_prototype_test_report', 'Business Prototype Test Report', phase7_ready, 'phase7_report'),
        artifact('risk_register', 'Risk Register', 'INTERNAL_ONLY', 'venture_state.risk_basis', decision.get('risk_basis') or []),
        artifact('roadmap_30_60_90', '30/60/90 Roadmap', 'INTERNAL_ONLY' if roadmap else 'BLOCKED', 'post_journey_roadmap'),
        artifact('evidence_ledger_summary', 'Evidence Ledger Summary', 'INTERNAL_ONLY', 'evidence_summary'),
        artifact('graduation_verdict', 'Graduation Verdict', 'INTERNAL_ONLY', 'post_journey_decision'),
    ]


def _export_readiness(artifacts: list) -> dict:
    counts = {}
    for item in artifacts:
        label = item.get('readiness_label', 'NEEDS_REVIEW')
        counts[label] = counts.get(label, 0) + 1
    return {
        'counts': counts,
        'has_external_ready': counts.get('EXTERNAL_READY', 0) > 0,
        'has_blockers': counts.get('BLOCKED', 0) > 0,
        'allowed_labels': ['EXTERNAL_READY', 'INTERNAL_ONLY', 'NEEDS_REVIEW', 'STALE', 'BLOCKED'],
    }
