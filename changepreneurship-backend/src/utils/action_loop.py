"""
Phase Action Loop Utility — Sprint 18
======================================
After any phase submit (2-7), auto-create the first relevant UserAction
so the user is never left with an empty Action Center.

Usage:
    from src.utils.action_loop import create_phase_action
    from src.models.assessment import db

    action = create_phase_action(user_id=uid, phase_num=3,
                                  is_blocked=True, score=42, db=db)
"""
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Action map: phase_num → {on_success, on_block}
# Each value is (action_type, rationale, action_data)
# ---------------------------------------------------------------------------
_PHASE_ACTION_MAP = {
    2: {
        'on_success': (
            'DRAFT_DOCUMENT',
            (
                'Phase 2 complete — your Clarified Venture Concept is ready. '
                'Next step: design your customer interview guide and run 5 discovery conversations.'
            ),
            {'document_type': 'customer_interview_guide', 'phase': 2},
        ),
        'on_block': (
            'SEARCH_MENTORS',
            (
                'Phase 2 flagged gaps in idea clarity. '
                'Find a mentor who can help sharpen your concept before proceeding to market research.'
            ),
            {'search_context': {'phase': 2, 'reason': 'idea_clarity_gap'}},
        ),
    },
    3: {
        'on_success': (
            'DRAFT_DOCUMENT',
            (
                'Phase 3 complete — market evidence gathered. '
                'Next: define your Business Pillars to turn market insight into a coherent business model.'
            ),
            {'document_type': 'business_pillars_draft', 'phase': 3},
        ),
        'on_block': (
            'VALIDATE_ASSUMPTION',
            (
                'Market evidence is insufficient for a reliable validity score. '
                'Conduct at least 5 direct customer interviews before proceeding. '
                'Real conversations beat desk research every time.'
            ),
            {'required_evidence_type': 'DIRECT', 'required_count': 5, 'phase': 3},
        ),
    },
    4: {
        'on_success': (
            'DRAFT_DOCUMENT',
            (
                'Phase 4 complete — Business Pillars Blueprint generated. '
                'Next: design and run your first concept test with 5+ target users.'
            ),
            {'document_type': 'concept_test_plan', 'phase': 4},
        ),
        'on_block': (
            'SEARCH_MENTORS',
            (
                'Business model coherence score is below threshold. '
                'A structured mentor review of your revenue model, cost structure, and pricing will unblock Phase 5.'
            ),
            {'search_context': {'phase': 4, 'reason': 'business_model_coherence_gap'}},
        ),
    },
    5: {
        'on_success': (
            'DRAFT_DOCUMENT',
            (
                'Phase 5 complete — concept tested. '
                'Next: define your operational structure and business development plan.'
            ),
            {'document_type': 'operations_outline', 'phase': 5},
        ),
        'on_block': (
            'VALIDATE_ASSUMPTION',
            (
                'Adoption signal is weak or uncertain. '
                'Run an additional round of concept tests with 5+ different target users '
                'before committing to business development.'
            ),
            {'required_interviews': 5, 'phase': 5, 'reason': 'weak_adoption_signal'},
        ),
    },
    6: {
        'on_success': (
            'DRAFT_DOCUMENT',
            (
                'Phase 6 complete — Venture Environment generated. '
                'Next: prepare your prototype test plan to validate the full operational concept.'
            ),
            {'document_type': 'prototype_test_plan', 'phase': 6},
        ),
        'on_block': (
            'SEARCH_MENTORS',
            (
                'Operational readiness gaps detected in your Venture Environment. '
                'A mentor with operational experience in your sector can help resolve the blockers before Phase 7.'
            ),
            {'search_context': {'phase': 6, 'reason': 'operational_readiness_gap'}},
        ),
    },
    7: {
        'on_success': (
            'DRAFT_DOCUMENT',
            (
                'Phase 7 complete — prototype tested and scale readiness assessed. '
                'Your venture has completed the Changepreneurship formation journey. '
                'Review your Venture Profile for next growth stage recommendations.'
            ),
            {'document_type': 'scale_plan', 'phase': 7},
        ),
        'on_block': (
            'VALIDATE_ASSUMPTION',
            (
                'Prototype test scale score is below the readiness threshold. '
                'Revisit the weakest sections of your prototype test results and '
                'complete another test iteration before planning scale.'
            ),
            {'phase': 7, 'reason': 'insufficient_scale_readiness'},
        ),
    },
}


def create_phase_action(user_id: int, phase_num: int, is_blocked: bool,
                        score=None, extra_data: dict = None, db=None):
    """
    Create (or return existing) post-phase UserAction.

    :param user_id:    authenticated user id
    :param phase_num:  completed phase number (2-7)
    :param is_blocked: True if the phase result has a blocking/weak signal
    :param score:      optional numeric score to append to rationale
    :param extra_data: optional dict merged into action_data
    :param db:         SQLAlchemy db instance (passed to avoid circular imports)
    :returns:          UserAction instance, or None on error
    """
    # local imports to avoid circular dependency
    from src.models.user_action import UserAction, AUTO_APPROVE
    from src.models.assessment import lock_user_rows_for_update
    from src.services.action_venture_binding import ActionVentureBinding
    from src.services.user_action_service import UserActionService

    if phase_num not in _PHASE_ACTION_MAP:
        logger.warning("action_loop: no mapping for phase %s", phase_num)
        return None

    key = 'on_block' if is_blocked else 'on_success'
    action_type, rationale, action_data = _PHASE_ACTION_MAP[phase_num][key]

    if score is not None:
        rationale = f"{rationale} (Score: {score})"

    if extra_data:
        action_data = {**action_data, **extra_data}

    # Use the actual submitted phase context, not the latest venture at a
    # later read. Serialize and deduplicate in the same identity/hash domain
    # as ordinary proposals, including unresolved historical send receipts.
    lock_user_rows_for_update([user_id])
    action_data = ActionVentureBinding.proposal_data(user_id, action_data)
    UserActionService._require_user_fit_allows(
        user_id, UserAction(action_type=action_type, action_data=action_data, rationale=rationale),
    )
    existing = UserActionService.find_retry_action(user_id, action_type, action_data)
    if existing:
        logger.info(
            "action_loop: dedup — %s already exists for user %s (id=%s)",
            action_type, user_id, existing.id,
        )
        return existing

    now = datetime.utcnow()
    action = UserAction(
        user_id=user_id,
        action_type=action_type,
        action_data=action_data,
        content_hash=UserAction.compute_content_hash(action_type, action_data),
        rationale=rationale,
        approval_status='PROPOSED',
        expires_at=UserActionService.pending_review_deadline(now),
        audit_trail=[{
            'event': 'PROPOSED', 'at': now.isoformat(), 'by': 'system',
            'data': {'source': 'phase_action_loop', 'phase': phase_num},
        }],
    )
    if action_type in AUTO_APPROVE:
        action.transition('APPROVED', actor='system', data={
            'reason': 'phase_action_auto_approve', 'phase': phase_num,
            'venture_binding': ActionVentureBinding.from_data(user_id, action_data).evidence(),
        })

    db.session.add(action)
    db.session.commit()
    logger.info(
        "action_loop: created %s (status=%s) for user %s phase %s",
        action_type, action.approval_status, user_id, phase_num,
    )
    return action
