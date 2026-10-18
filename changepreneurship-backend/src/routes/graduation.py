"""
Graduation & Post-Journey API — Sprint P5
==========================================
Endpoints:
  POST /api/v1/venture/graduate          — evaluate graduation criteria, return pass/fail
  GET  /api/v1/venture/graduation-status — current graduation status for the user
  GET  /api/v1/venture/mode/<mode_key>   — return mode cockpit data for a given operating mode
  POST /api/v1/venture/detect-user-type  — infer + persist user type from provided text
"""
import logging
import math
from datetime import datetime, timezone

from flask import Blueprint, request, jsonify

from src.utils.auth import verify_session_token
from src.utils.limiter import limiter
from src.services.user_type_detection_service import UserTypeDetectionService

logger = logging.getLogger(__name__)

graduation_bp = Blueprint('graduation', __name__)
_utype_svc = UserTypeDetectionService()

# ---------------------------------------------------------------------------
# Graduation criteria (10 per CEO doc §2.4)
# ---------------------------------------------------------------------------
_GRAD_CRITERIA = [
    {
        'id': 'phases_complete',
        'label': 'All 7 phases completed',
        'description': 'All 7 canonical phase gates have VALIDATED_COMPLETE status.',
    },
    {
        'id': 'deliverables_approved',
        'label': 'Core deliverables approved',
        'description': 'Phase 3, 4, 5 deliverables are APPROVED (not DRAFT or STALE).',
    },
    {
        'id': 'direct_evidence',
        'label': 'Direct evidence recorded',
        'description': 'At least 1 DIRECT or BEHAVIORAL evidence item in ledger.',
    },
    {
        'id': 'phase7_decision',
        'label': 'Phase 7 decision is not STOP',
        'description': 'Prototype test result decision is SCALE_CAREFULLY, SEEK_FUNDING, or similar (not STOP).',
    },
    {
        'id': 'blockers_resolved',
        'label': 'No active HARD_BLOCK blockers',
        'description': 'Venture state has zero HARD_BLOCK items.',
    },
    {
        'id': 'action_loop_used',
        'label': 'Action loop used at least once',
        'description': 'At least one action was approved and recorded as OUTCOME_RECORDED.',
    },
    {
        'id': 'evidence_not_stale',
        'label': 'No stale evidence items',
        'description': 'All evidence items are fresh (none past stale_at date).',
    },
    {
        'id': 'financial_runway_set',
        'label': 'Financial runway recorded',
        'description': 'Financial runway data exists for this user.',
    },
    {
        'id': 'venture_record_exists',
        'label': 'Venture concept documented',
        'description': 'Phase 2 venture record exists with problem statement.',
    },
    {
        'id': 'phase3_validity_score',
        'label': 'Market validity score ≥ 40',
        'description': 'Phase 3 Market Validity Report has validity_score >= 40.',
    },
]


def _evaluate_criteria(user) -> list:
    """Evaluate each graduation criterion and return pass/fail per item."""
    results = []
    for crit in _GRAD_CRITERIA:
        passed, detail = _check_criterion(crit['id'], user)
        results.append({
            'id': crit['id'],
            'label': crit['label'],
            'description': crit['description'],
            'passed': passed,
            'detail': detail,
        })
    return results


def _check_criterion(criterion_id: str, user) -> tuple:
    """Return (bool passed, str detail)."""
    try:
        if criterion_id == 'phases_complete':
            from src.services.venture_state_service import VentureStateService, PHASE_IDS
            gates = VentureStateService().compute(user.id).get('phase_gates', {})
            count = sum(gates.get(phase, {}).get('status') == 'VALIDATED_COMPLETE' for phase in PHASE_IDS)
            return count == len(PHASE_IDS), f'{count}/{len(PHASE_IDS)} phases validated'

        if criterion_id == 'deliverables_approved':
            from src.models.market_research import MarketValidityReport
            from src.models.business_pillars import BusinessPillarsBlueprint
            from src.models.concept_testing import ConceptTestResult
            approved = 0
            for ModelClass in [MarketValidityReport, BusinessPillarsBlueprint, ConceptTestResult]:
                rec = ModelClass.query.filter_by(user_id=user.id).order_by(
                    ModelClass.id.desc()
                ).first()
                if rec and getattr(rec, 'deliverable_status', None) == 'APPROVED':
                    approved += 1
            return approved == 3, f'{approved}/3 core deliverables APPROVED'

        if criterion_id == 'direct_evidence':
            from src.models.ecosystem import EvidenceLedgerEntry
            count = EvidenceLedgerEntry.query.filter(
                EvidenceLedgerEntry.user_id == user.id,
                EvidenceLedgerEntry.strength.in_(['DIRECT', 'BEHAVIORAL'])
            ).count()
            return count > 0, f'{count} direct/behavioral evidence items'

        if criterion_id == 'phase7_decision':
            from src.models.prototype_testing import PrototypeTestResult
            rec = PrototypeTestResult.query.filter_by(user_id=user.id).order_by(
                PrototypeTestResult.id.desc()
            ).first()
            if not rec:
                return False, 'Phase 7 not yet completed'
            decision = getattr(rec, 'decision', None)
            operating_decisions = {'FIX_OPERATIONS', 'REVISE_PRICING', 'REVISE_CUSTOMER',
                                   'REVISE_PRODUCT', 'SEEK_FUNDING', 'SCALE_CAREFULLY', 'REMAIN_STABLE'}
            if decision in operating_decisions:
                return True, f'Decision: {decision}'
            return False, f'Decision is {decision or "unknown"} — not graduation-ready'

        if criterion_id == 'blockers_resolved':
            from src.services.venture_state_service import VentureStateService
            snapshot = VentureStateService().compute(user.id)
            blockers = snapshot.get('blockers', [])
            hard = [b for b in blockers if b.get('level', 0) >= 4
                    or b.get('severity') in ('HARD_BLOCK', 'HARD_STOP')
                    or b.get('type') in ('HARD_BLOCK', 'HARD_STOP')]
            return len(hard) == 0, f'{len(hard)} active HARD_BLOCK items'

        if criterion_id == 'action_loop_used':
            from src.models.user_action import UserAction
            count = UserAction.query.filter_by(
                user_id=user.id, approval_status='OUTCOME_RECORDED'
            ).count()
            return count > 0, f'{count} actions with recorded outcomes'

        if criterion_id == 'evidence_not_stale':
            from src.models.ecosystem import EvidenceLedgerEntry
            now = datetime.now(timezone.utc)
            stale = EvidenceLedgerEntry.query.filter(
                EvidenceLedgerEntry.user_id == user.id,
                EvidenceLedgerEntry.stale_at != None,  # noqa: E711
                EvidenceLedgerEntry.stale_at <= now,
            ).count()
            return stale == 0, f'{stale} stale evidence items'

        if criterion_id == 'financial_runway_set':
            from src.models.founder_profile import FounderReadinessProfile
            profile = FounderReadinessProfile.query.filter_by(
                user_id=user.id, is_latest=True
            ).first()
            raw = profile.raw_ai_analysis if profile else None
            snapshot = raw.get('runway_snapshot') if isinstance(raw, dict) else None
            expenses = snapshot.get('monthly_expenses') if isinstance(snapshot, dict) else None
            savings = snapshot.get('current_savings') if isinstance(snapshot, dict) else None
            months = snapshot.get('runway_months') if isinstance(snapshot, dict) else None
            has_runway = (
                all(isinstance(value, (int, float)) and not isinstance(value, bool)
                    and math.isfinite(value) for value in (expenses, savings, months))
                and expenses > 0 and savings >= 0 and months >= 0
            )
            return has_runway, 'Runway data set' if has_runway else 'Runway not configured'

        if criterion_id == 'venture_record_exists':
            from src.models.venture_record import VentureRecord
            rec = VentureRecord.query.filter_by(user_id=user.id).first()
            has_problem = rec and getattr(rec, 'problem_statement', None)
            return bool(has_problem), 'Venture concept documented' if has_problem else 'No venture record yet'

        if criterion_id == 'phase3_validity_score':
            from src.models.market_research import MarketValidityReport
            rec = MarketValidityReport.query.filter_by(user_id=user.id).order_by(
                MarketValidityReport.id.desc()
            ).first()
            if not rec:
                return False, 'No market validity report yet'
            score = getattr(rec, 'validity_score', 0) or 0
            return score >= 40, f'Validity score: {score}/100'

    except Exception as exc:
        logger.error(
            '[P5] Criterion check error criterion_id=%s error_type=%s',
            criterion_id,
            type(exc).__name__,
        )
        return False, 'Could not evaluate'

    return False, 'Unknown criterion'


def _graduation_result(criteria):
    """Supplementary points cannot compensate for mandatory readiness gates."""
    mandatory = {'phases_complete', 'deliverables_approved', 'phase7_decision', 'blockers_resolved'}
    passed_ids = {item['id'] for item in criteria if item['passed']}
    missing = sorted(mandatory - passed_ids)
    failed_checks = any(item['detail'] == 'Could not evaluate' for item in criteria)
    return len(passed_ids) >= 7 and not missing and not failed_checks, missing


# ---------------------------------------------------------------------------
# POST /api/v1/venture/graduate
# ---------------------------------------------------------------------------
@graduation_bp.route('/venture/graduate', methods=['POST'])
@limiter.limit('10 per hour')
def check_graduation():
    """Evaluate graduation criteria and return pass/fail per criterion."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    criteria = _evaluate_criteria(user)
    passed_count = sum(1 for c in criteria if c['passed'])
    total = len(criteria)
    graduated, missing = _graduation_result(criteria)

    return jsonify({
        'graduated': graduated,
        'passed': passed_count,
        'total': total,
        'criteria': criteria,
        'unmet_required_criteria': missing,
        'message': (
            'Congratulations! You have met graduation requirements.'
            if graduated
            else 'Resolve required readiness checks and meet at least 7 criteria before graduation.'
        ),
    }), 200


# ---------------------------------------------------------------------------
# GET /api/v1/venture/graduation-status
# ---------------------------------------------------------------------------
@graduation_bp.route('/venture/graduation-status', methods=['GET'])
@limiter.limit('60 per hour')
def get_graduation_status():
    """Quick check — how many criteria pass without full evaluation."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    criteria = _evaluate_criteria(user)
    passed = sum(1 for c in criteria if c['passed'])
    graduated, missing = _graduation_result(criteria)
    return jsonify({
        'passed': passed,
        'total': len(criteria),
        'graduated': graduated,
        'unmet_required_criteria': missing,
        'criteria_summary': [{'id': c['id'], 'passed': c['passed']} for c in criteria],
    }), 200


# ---------------------------------------------------------------------------
# GET /api/v1/venture/mode/<mode_key>
# ---------------------------------------------------------------------------
_MODE_DATA = {
    'continue': {
        'title': 'Continue Building',
        'description': 'Your venture is validated and moving forward. Build systems, iterate on delivery, and expand.',
        'focus_areas': [
            'Complete your 90-day operational plan',
            'Document core delivery processes',
            'Identify first 3 key hires or contractors',
            'Set monthly KPIs for customer acquisition and retention',
        ],
        'recommended_actions': [
            {'type': 'DOCUMENT_OPS', 'message': 'Document delivery pipeline', 'url': '/venture-profile'},
            {'type': 'CREATE_90_DAY_OPERATING_PLAN', 'message': 'Define 90-day operating metrics', 'url': '/post-journey'},
            {'type': 'CUSTOMER_SUCCESS', 'message': 'Build customer success workflow', 'url': '/action-center'},
        ],
    },
    'pivot': {
        'title': 'Strategic Pivot',
        'description': 'Significant direction change required. Use your accumulated insights as a foundation.',
        'focus_areas': [
            'Document exactly what did not work and why',
            'Identify which Phase 1-3 insights still apply',
            'Re-enter Phase 2 (Idea Discovery) with new hypothesis',
            'Validate new direction with at least 3 customer interviews',
        ],
        'recommended_actions': [
            {'type': 'DEFINE_PIVOT_HYPOTHESIS', 'message': 'Document pivot reasons', 'url': '/post-journey'},
            {'type': 'RESTART_PHASE_2', 'message': 'Re-enter Idea Discovery', 'url': '/assessment/idea-discovery'},
            {'type': 'NEW_INTERVIEWS', 'message': 'Schedule customer interviews', 'url': '/action-center'},
        ],
    },
    'pause': {
        'title': 'Planned Pause',
        'description': 'A structured pause protects the venture long-term. Document everything before stepping back.',
        'focus_areas': [
            'Document current venture state and open threads',
            'Set a specific return date',
            'Identify who monitors the venture while paused',
            'Archive all deliverables and evidence',
        ],
        'recommended_actions': [
            {'type': 'DOCUMENT_STATE', 'message': 'Document pause state', 'url': '/venture-profile'},
            {'type': 'EXPORT_DELIVERABLES', 'message': 'Export all deliverables', 'url': '/venture-profile'},
            {'type': 'SET_RETURN_DATE', 'message': 'Schedule your return check-in', 'url': '/action-center'},
        ],
    },
    'stop': {
        'title': 'Venture Closure',
        'description': 'Structured wind-down. Your learnings are the most valuable output.',
        'focus_areas': [
            'Export all deliverables and AI insights',
            'Document the core learnings for your next venture',
            'Complete any outstanding customer commitments',
            'Consider what skills and insights transfer to your next opportunity',
        ],
        'recommended_actions': [
            {'type': 'EXPORT_ALL', 'message': 'Export your venture report', 'url': '/venture-profile'},
            {'type': 'REVIEW_CLOSURE_OR_PIVOT', 'message': 'Review key learnings and closure path', 'url': '/post-journey'},
            {'type': 'MENTOR_CONVERSATION', 'message': 'Debrief with a mentor', 'url': '/action-center'},
        ],
    },
    'scale': {
        'title': 'Scale Mode',
        'description': 'You have proven your model. Now build for scale without breaking what works.',
        'focus_areas': [
            'Map and systematise all core processes before hiring',
            'Build financial model for the next 12 months',
            'Prepare investor-ready materials',
            'Define team structure and first 3 key hires',
        ],
        'recommended_actions': [
            {'type': 'PREPARE_PITCH', 'message': 'Prepare investor materials', 'url': '/action-center'},
            {'type': 'REVIEW_FUNDING_READINESS', 'message': 'Review funding readiness', 'url': '/post-journey'},
            {'type': 'FIND_INVESTORS', 'message': 'Find funding-focused mentors', 'url': '/action-center'},
        ],
    },
    'optimization': {
        'title': 'Optimization Mode',
        'description': 'Fix operational inefficiencies before scaling. Address pricing, delivery, and margin issues.',
        'focus_areas': [
            'Audit and fix the top operational bottleneck from Phase 7',
            'Review pricing logic and gross margin',
            'Run customer interviews on friction points',
            'Evaluate whether operations are now stable enough for growth',
        ],
        'recommended_actions': [
            {'type': 'DOCUMENT_OPERATING_PROCEDURES', 'message': 'Audit operational bottleneck', 'url': '/post-journey'},
            {'type': 'RECORD_OUTCOME', 'message': 'Run customer friction interviews', 'url': '/action-center'},
            {'type': 'APPROVE_OPERATING_MODE', 'message': 'Evaluate growth readiness', 'url': '/post-journey'},
        ],
    },
    'monitoring': {
        'title': 'Monitoring Mode',
        'description': 'Maintain venture health with regular KPI reviews and runway checks.',
        'focus_areas': [
            'Define 3-5 monthly monitoring KPIs with baselines',
            'Review runway and monthly burn rate',
            'Run a 30-day retrospective on KPI performance',
            'Decide whether to maintain, optimize, or grow after 90 days',
        ],
        'recommended_actions': [
            {'type': 'SCHEDULE_ACCOUNTABILITY_CHECKIN', 'message': 'Set up monthly KPI monitoring', 'url': '/action-center'},
            {'type': 'RECORD_OUTCOME', 'message': 'Review financial runway', 'url': '/post-journey'},
            {'type': 'APPROVE_OPERATING_MODE', 'message': 'Plan next operating decision', 'url': '/post-journey'},
        ],
    },
}


@graduation_bp.route('/venture/mode/<mode_key>', methods=['GET'])
@limiter.limit('120 per hour')
def get_mode_data(mode_key: str):
    """Return cockpit data for a post-journey operating mode."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    mode = _MODE_DATA.get(mode_key)
    if not mode:
        return jsonify({'error': f'Unknown mode: {mode_key}. Valid: {list(_MODE_DATA.keys())}'}), 404

    return jsonify({
        'mode_key': mode_key,
        **mode,
    }), 200


# ---------------------------------------------------------------------------
# POST /api/v1/venture/detect-user-type
# ---------------------------------------------------------------------------
@graduation_bp.route('/venture/detect-user-type', methods=['POST'])
@limiter.limit('20 per hour')
def detect_user_type():
    """
    Infer user type from provided text (onboarding or Phase 1 responses).
    Persists result to user.user_type.
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data = request.get_json(silent=True) or {}
    text = data.get('text', '')
    if not text:
        # Fall back to Phase 1 responses
        try:
            from src.models.assessment import AssessmentResponse, AssessmentSession
            phase = AssessmentSession.query.filter_by(user_id=user.id).first()
            if phase:
                responses = AssessmentResponse.query.filter_by(
                    session_id=phase.id
                ).all()
                text = ' '.join(
                    str(getattr(r, 'response_text', '') or getattr(r, 'response_data', '') or '')
                    for r in responses
                )
        except Exception:
            text = ''

    flags = _utype_svc.get_adaptive_flags(text)
    _utype_svc.update_user_type(user, flags['user_type'])

    return jsonify({
        'user_type': flags['user_type'],
        'adaptive_flags': flags,
        'user_id': user.id,
    }), 200
