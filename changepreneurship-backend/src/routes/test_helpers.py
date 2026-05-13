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
