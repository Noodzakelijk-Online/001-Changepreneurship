"""
Test helper endpoints — ONLY registered when ENABLE_TEST_HELPERS=true.

These endpoints exist solely to create deterministic E2E test fixtures.
They are NEVER enabled in real production deployments (Render/Caddy env).
"""
import logging
from datetime import datetime

from flask import Blueprint, jsonify, request

from src.utils.auth import verify_session_token
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

test_helpers_bp = Blueprint('test_helpers', __name__)


# ---------------------------------------------------------------------------
# POST /api/v1/test/seed-action-lifecycle
# ---------------------------------------------------------------------------
@test_helpers_bp.route('/test/seed-action-lifecycle', methods=['POST'])
@limiter.limit('1000 per hour')
def seed_action_lifecycle():
    """
    P0-4: Create a deterministic action lifecycle fixture for E2E tests.

    Cancels all open actions for the authenticated user, then creates:
      - One fresh PROPOSED action (VALIDATION_OUTREACH)
      - One EXECUTED action (for history/evidence tests)

    Returns:
      { proposed_action_id, executed_action_id, proposed_action, executed_action }
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    from src.models.user_action import UserAction, VALID_TRANSITIONS
    from src.models.assessment import db

    _OPEN = ('PROPOSED', 'APPROVED', 'EXECUTING', 'MANUAL_SEND_REQUIRED', 'CONNECTION_REQUIRED', 'STALE')

    # 1. Cancel all open actions to give a clean slate
    open_actions = UserAction.query.filter(
        UserAction.user_id == user.id,
        UserAction.approval_status.in_(_OPEN),
    ).all()
    for a in open_actions:
        if a.can_transition_to('CANCELLED'):
            a.transition('CANCELLED', actor='test_seed', data={'reason': 'seed_reset'})
    if open_actions:
        db.session.commit()

    # 2. Create a fresh PROPOSED action
    proposed = UserAction(
        user_id=user.id,
        action_type='VALIDATION_OUTREACH',
        action_data={
            'recipient_email': 'e2e-recipient@example.test',
            'subject': 'E2E validation outreach',
            'message_body': 'Would you be available for a validation interview?',
        },
        title='E2E seed: Validate Phase 1 — talk to customers',
        phase_id='market_research',
        source='venture_state',
        source_version='e2e_seed_v1',
        rationale='Deterministic E2E test fixture — validate core assumption with real customers.',
        approval_status='PROPOSED',
        proposed_at=datetime.utcnow(),
    )
    db.session.add(proposed)
    db.session.flush()

    # 3. Create an EXECUTED action (bypassing normal state machine for test purposes)
    executed = UserAction(
        user_id=user.id,
        action_type='VALIDATION_OUTREACH',
        title='E2E seed: Already-executed validation outreach',
        phase_id='market_research',
        source='venture_state',
        source_version='e2e_seed_v0',
        rationale='Deterministic E2E test fixture — pre-executed action for outcome tests.',
        approval_status='EXECUTED',
        proposed_at=datetime.utcnow(),
        approved_at=datetime.utcnow(),
        executed_at=datetime.utcnow(),
        executor_type='E2E_SEED',
        execution_is_mock=True,
        result_data={
            'artifact_type': 'E2E_SEED_ARTIFACT',
            'message': 'Seeded executed action for E2E lifecycle tests.',
            'execution_mode': 'SEED',
        },
    )
    db.session.add(executed)
    db.session.commit()

    logger.info(
        '[TestHelpers] seed-action-lifecycle: user_id=%d proposed=%d executed=%d',
        user.id, proposed.id, executed.id,
    )

    return jsonify({
        'proposed_action_id': proposed.id,
        'executed_action_id': executed.id,
        'proposed_action': proposed.to_dict(),
        'executed_action': executed.to_dict(),
    }), 201


# ---------------------------------------------------------------------------
# POST /api/v1/test/seed-sandbox-lifecycle  — P2-2
# ---------------------------------------------------------------------------
@test_helpers_bp.route('/test/seed-sandbox-lifecycle', methods=['POST'])
@limiter.limit('1000 per hour')
def seed_sandbox_lifecycle():
    """
    P2-2: Create a SANDBOX_OUTREACH action in PROPOSED state for sandbox executor tests.

    Returns: { sandbox_action_id, sandbox_action }
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    from src.models.user_action import UserAction
    from src.models.assessment import db

    _OPEN = ('PROPOSED', 'APPROVED', 'EXECUTING', 'MANUAL_SEND_REQUIRED', 'CONNECTION_REQUIRED', 'STALE')

    # Cancel all open SANDBOX_OUTREACH actions for clean slate
    open_sandbox = UserAction.query.filter(
        UserAction.user_id == user.id,
        UserAction.action_type == 'SANDBOX_OUTREACH',
        UserAction.approval_status.in_(_OPEN),
    ).all()
    for a in open_sandbox:
        if a.can_transition_to('CANCELLED'):
            a.transition('CANCELLED', actor='test_seed', data={'reason': 'sandbox_seed_reset'})
    if open_sandbox:
        db.session.commit()

    action = UserAction(
        user_id=user.id,
        action_type='SANDBOX_OUTREACH',
        title='E2E seed: Sandbox outreach — live executor test',
        phase_id='market_research',
        source='venture_state',
        source_version='e2e_sandbox_v1',
        rationale='P2-2 sandbox executor E2E test fixture.',
        approval_status='PROPOSED',
        proposed_at=datetime.utcnow(),
        action_data={'target': 'sandbox', 'content': 'Sandbox outreach test payload'},
    )
    db.session.add(action)
    db.session.commit()

    logger.info('[TestHelpers] seed-sandbox-lifecycle: user_id=%d action_id=%d', user.id, action.id)

    return jsonify({
        'sandbox_action_id': action.id,
        'sandbox_action': action.to_dict(),
    }), 201


# ---------------------------------------------------------------------------
# POST /api/v1/test/post-journey-scenario
# ---------------------------------------------------------------------------
@test_helpers_bp.route('/test/post-journey-scenario', methods=['POST'])
@limiter.limit('1000 per hour')
def post_journey_scenario():
    """
    Build deterministic post-journey decision scenarios for E2E tests.

    This does not write production data. It feeds canonical-shaped venture state
    and a normalized Phase 7 report into the real PostJourneyDecisionService so
    tests can prove every terminal route is richer than "review AI insights".
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    from src.services.post_journey_decision_service import PostJourneyDecisionService

    payload = request.get_json(silent=True) or {}
    scenario = (payload.get('scenario') or '').strip().lower()
    valid = {
        'early',
        'stop',
        'fix_operations',
        'funding_ready',
        'funding_prep_required',
        'scale_carefully',
    }
    if scenario not in valid:
        return jsonify({
            'error': 'invalid_scenario',
            'valid_scenarios': sorted(valid),
        }), 400

    state = _post_journey_state(validated=(scenario != 'early'))
    report = None

    if scenario == 'early':
        # Only the first two phases are validated; the service must refuse to
        # produce a post-journey operating mode.
        phase_gates = state['phase_gates']
        for idx, phase_id in enumerate(_PHASE_IDS, start=1):
            if idx <= 2:
                phase_gates[phase_id]['status'] = 'VALIDATED_COMPLETE'
                phase_gates[phase_id]['validated'] = True
            else:
                phase_gates[phase_id]['status'] = 'BLOCKED'
                phase_gates[phase_id]['validated'] = False
    elif scenario == 'stop':
        report = _phase7_fixture(
            decision='STOP',
            scale_score=24,
            what_worked=['Customer conversations were completed before further build spend.'],
            what_broke=[
                'Customers did not show willingness to pay for the proposed workflow.',
                'Delivery economics stayed negative after prototype testing.',
            ],
            must_change=['Close this version or pivot to a smaller validated problem.'],
        )
    elif scenario == 'fix_operations':
        report = _phase7_fixture(
            decision='FIX_OPERATIONS',
            scale_score=58,
            what_worked=['Users understood the core value and completed the pilot workflow.'],
            what_broke=[
                'Manual onboarding created delivery delays.',
                'Support process depends entirely on the founder.',
            ],
            must_change=['Document delivery workflow before adding more customers.'],
        )
    elif scenario == 'funding_ready':
        state['evidence_summary'] = {'total': 8, 'direct_count': 3, 'behavioral_count': 2}
        report = _phase7_fixture(
            decision='SEEK_FUNDING',
            scale_score=82,
            what_worked=[
                'Paid pilot converted from discovery call to signed LOI.',
                'Retention intent remained high after prototype test.',
            ],
            what_broke=['Hiring plan still needs operational owner definition.'],
            must_change=['Prepare investor-ready export package before outreach.'],
        )
    elif scenario == 'funding_prep_required':
        state['evidence_summary'] = {'total': 4, 'direct_count': 1, 'behavioral_count': 1}
        report = _phase7_fixture(
            decision='SEEK_FUNDING',
            scale_score=64,
            what_worked=['Pitch narrative tested well with friendly reviewers.'],
            what_broke=['Direct market evidence is still too thin for external funding outreach.'],
            must_change=['Collect more direct or behavioral traction before investor conversations.'],
        )
    else:
        report = _phase7_fixture(
            decision='SCALE_CAREFULLY',
            scale_score=78,
            what_worked=['Prototype delivered measurable value in the target segment.'],
            what_broke=['Repeatable delivery process is not fully documented.'],
            must_change=['Systematize delivery before accelerating acquisition.'],
        )

    service = PostJourneyDecisionService()
    decision = service.compute(
        user.id,
        state=state,
        phase7_report_override=report,
    )

    return jsonify({
        'scenario': scenario,
        'decision': decision,
        'roadmap': decision.get('next_30_60_90'),
    }), 200


_PHASE_IDS = [
    'self_discovery',
    'idea_discovery',
    'market_research',
    'business_pillars',
    'concept_testing',
    'business_development',
    'prototype_testing',
]


def _post_journey_state(validated=True):
    gates = {}
    for idx, phase_id in enumerate(_PHASE_IDS, start=1):
        gates[phase_id] = {
            'phase_id': phase_id,
            'name': f'Phase {idx}',
            'status': 'VALIDATED_COMPLETE' if validated else 'BLOCKED',
            'validated': bool(validated),
            'completed_at': datetime.utcnow().isoformat() if validated else None,
        }

    deliverables = {
        'founder_readiness_profile': {'exists': True, 'status': 'APPROVED', 'confidence_score': 86},
        'clarified_venture_concept': {'exists': True, 'status': 'APPROVED', 'confidence_score': 84},
        'market_validity_report': {'exists': True, 'status': 'APPROVED', 'confidence_score': 82},
        'business_pillars_blueprint': {'exists': True, 'status': 'APPROVED', 'confidence_score': 80},
        'concept_test_result': {'exists': True, 'status': 'APPROVED', 'confidence_score': 78},
        'business_development_plan': {'exists': True, 'status': 'APPROVED', 'confidence_score': 79},
        'business_prototype_test_report': {'exists': validated, 'status': 'APPROVED' if validated else 'MISSING', 'confidence_score': 76},
    }

    return {
        'phase_gates': gates,
        'validated_complete_count': 7 if validated else 0,
        'blockers': [],
        'stale_evidence': [],
        'evidence_summary': {'total': 6, 'direct_count': 2, 'behavioral_count': 1},
        'venture_summary': {
            'venture_name': 'E2E Scenario Venture',
            'target_customer': 'Founder-led service businesses',
            'core_problem': 'Fragmented operating workflow',
            'value_proposition': 'One operating cockpit for validated next actions.',
        },
        'deliverables': deliverables,
        'founder_matrix': {
            'primary_overlay': 'side_hustle_founder',
            'confidence': 'HIGH',
            'recommended_route': 'structured execution with weekly review',
            'operating_recommendation': 'Keep scope narrow and evidence-based.',
            'safety_modifiers': [],
            'overlay_details': {
                'side_hustle_founder': {
                    'label': 'Side-Hustle Founder',
                    'description': 'Can execute, but must protect time capacity and focus.',
                },
            },
        },
        'source_version': {'schema_version': 'test_post_journey_state_v1'},
    }


def _phase7_fixture(decision, scale_score, what_worked, what_broke, must_change):
    return {
        'artifact_type': 'BUSINESS_PROTOTYPE_TEST_REPORT',
        'title': 'E2E Business Prototype Test Report',
        'decision': decision,
        'scale_score': scale_score,
        'scale_readiness': 'READY' if scale_score >= 75 else ('WATCH' if scale_score >= 55 else 'NOT_READY'),
        'ready_to_scale': scale_score >= 75,
        'prototype_or_pilot_summary': 'Deterministic E2E scenario built from normalized Phase 7 report data.',
        'traction_evidence': [
            'Signed LOI from target customer',
            'Paid pilot or behavioral commitment captured',
        ],
        'sales_or_customer_response': 'Customers gave clear response during prototype testing.',
        'operational_lessons': [
            'Delivery must be documented before scaling.',
            'Founder capacity is the main execution constraint.',
        ],
        'financial_reality_check': 'Unit economics need review before aggressive spend.',
        'founder_execution_analysis': 'Founder can execute with a constrained operating rhythm.',
        'what_worked': what_worked,
        'what_broke': what_broke,
        'what_must_change': must_change,
        'recommended_next_mode': decision,
        'next_90_day_plan': [
            'Turn Phase 7 findings into a 30/60/90 plan.',
            'Create approval-gated actions in Action Center.',
        ],
        'evidence_basis': [
            'Normalized Phase 7 report',
            'Evidence ledger summary',
            'Founder matrix constraints',
        ],
        'blockers': [],
        'confidence': 'HIGH' if scale_score >= 70 else 'MEDIUM',
        'insights': [
            'Post-journey route must be driven by prototype evidence.',
            'No automated external outreach without explicit user approval.',
        ],
        'generated_at': datetime.utcnow().isoformat(),
        'id': f'e2e_{decision.lower()}',
        'result_data': {
            'decision': decision,
            'scale_readiness': 'READY' if scale_score >= 75 else 'WATCH',
            'what_worked': what_worked,
            'what_broke': what_broke,
            'what_must_change': must_change,
        },
    }
