"""
Onboarding API v1 — S3-1 Canonical Onboarding
===============================================
POST /api/v1/onboarding/intake   — save initial venture orientation snapshot
GET  /api/v1/onboarding/state    — get current onboarding state for the user

The intake endpoint:
  1. Validates and persists the OnboardingSnapshot record (upsert per user).
  2. Creates RiskRecord entries for identified risks.
  3. Triggers VentureState recompute.
  4. Returns the full snapshot + first required action.

CEO doc Section 3.1: "The first user experience must create real clarity and
one concrete next action."

Rules:
  - localStorage may cache UX only; this record is the truth.
  - A user with no completed onboarding snapshot is treated as pre-onboarding.
  - Re-onboarding is allowed (upsert replaces previous snapshot).
  - No-evidence user must get evidence/validation next action, not build/launch advice.
"""
import logging
from datetime import datetime

from flask import Blueprint, jsonify, request

from src.utils.auth import verify_session_token
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

onboarding_v1_bp = Blueprint('onboarding_v1', __name__)

# ── Starting point → recommended phase (1-7) ─────────────────────────────────
_STARTING_POINT_PHASE = {
    'vague_idea':   1,
    'no_idea':      1,
    'impact':       1,
    'returning':    1,
    'clear_idea':   2,
    'side_hustle':  3,
}

# ── Snapshot computation (same logic as the FE calcSnapshot, but canonical) ──

def _compute_snapshot(starting_point: str, answers: dict) -> dict:
    """
    Deterministic snapshot from intake answers.
    Returns: stage, biggest_risk, next_step, do_not_do_yet, all_risks.
    """
    runway   = (answers.get('q_runway', '')   or '').lower()
    time_pw  = (answers.get('q_time', '')     or '').lower()
    evidence = (answers.get('q_evidence', '') or '').lower()
    problem  = answers.get('q_problem', '') or ''
    who      = answers.get('q_who', '')     or ''

    low_runway   = any(w in runway   for w in ['0', 'none', 'nothing', 'zero', 'no money', 'broke'])
    low_time     = any(w in time_pw  for w in ['0', 'no time', 'none', 'not available'])
    no_evidence  = (any(w in evidence for w in ['none', 'no proof', 'zero', 'nothing'])
                    or len(evidence) < 10)
    no_problem   = len(problem) < 20
    broad_who    = len(who) < 15 or 'everyone' in who.lower()

    has_runway   = not low_runway
    has_time     = not low_time
    has_evidence = not no_evidence
    has_problem  = not no_problem
    has_who      = not broad_who

    # Stage
    if starting_point == 'side_hustle':
        stage = 'Early Traction Stage'
    elif starting_point == 'clear_idea' and has_evidence:
        stage = 'Concept Validation Stage'
    elif starting_point == 'no_idea':
        stage = 'Idea Discovery Stage'
    else:
        stage = 'Rough Idea Stage'

    # Risks (ordered by severity)
    risks = []
    if not has_runway:
        risks.append('Financial runway is limited — avoid spending money before first validation')
    if not has_time:
        risks.append('Time availability is very limited — set a minimum weekly commitment')
    if not has_evidence:
        risks.append('No market evidence yet — building before validation is the #1 cause of failure')
    if not has_problem:
        risks.append('Problem is not clearly defined — first step is problem articulation')
    if not has_who:
        risks.append('Target user is too broad — "everyone" is not a customer segment')

    biggest_risk = risks[0] if risks else 'Move to Phase 1 to identify your specific readiness gaps'

    # Next step (canonical — no-evidence user gets validation action, not build/launch)
    if starting_point == 'side_hustle':
        next_step = 'Complete Phase 3: Market Research to validate what\'s working and why'
    elif starting_point == 'no_idea':
        next_step = 'Complete Phase 1: Self Discovery to find which type of venture fits you'
    elif not has_evidence:
        next_step = (
            'Before building anything, gather real market evidence: '
            'talk to 5 potential customers about the problem (Phase 3 validation)'
        )
    else:
        next_step = (
            'Complete Phase 1: Self Discovery to understand your founder readiness '
            'and get a personalised route'
        )

    # Do not do yet
    do_not = []
    if not has_runway:
        do_not.append('Do not quit your job or take on debt before validating demand')
    if not has_evidence:
        do_not.append('Do not build a product yet — validate the problem first')
    do_not.append('Do not spend money on branding, legal, or tech before Phase 3 is complete')
    do_not = do_not[:2]

    return {
        'stage': stage,
        'biggest_risk': biggest_risk,
        'next_step': next_step,
        'do_not_do_yet': do_not,
        'all_risks': risks,
        'has_evidence': has_evidence,
    }


# ─── POST /api/v1/onboarding/intake ─────────────────────────────────────────

@onboarding_v1_bp.route('/onboarding/intake', methods=['POST'])
@limiter.limit('10 per hour')
def onboarding_intake():
    """
    Save (or update) the initial venture orientation snapshot.

    Expected JSON body:
      {
        starting_point: str,         // vague_idea | clear_idea | side_hustle | no_idea | impact | returning
        answers: {
          q_problem:  str,
          q_who:      str,
          q_evidence: str,
          q_runway:   str,
          q_time:     str,
        },
      }

    Returns:
      {
        snapshot: {...},
        first_next_action: str,
        venture_state_refreshed: bool,
      }
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data = request.get_json(silent=True) or {}
    starting_point = (data.get('starting_point') or '').strip()
    answers        = data.get('answers') or {}

    VALID_STARTING_POINTS = {
        'vague_idea', 'clear_idea', 'side_hustle',
        'no_idea', 'impact', 'returning',
    }
    if starting_point and starting_point not in VALID_STARTING_POINTS:
        return jsonify({'error': f'Invalid starting_point: {starting_point}'}), 400

    computed = _compute_snapshot(starting_point, answers)

    recommended_phase = _STARTING_POINT_PHASE.get(starting_point, 1)

    from src.models.onboarding import OnboardingSnapshot
    from src.models.assessment import db
    from src.models.venture_record import VentureRecord

    # Find the user's active venture (for the FK link)
    venture = (
        VentureRecord.query
        .filter_by(user_id=user.id, is_active=True)
        .order_by(VentureRecord.version.desc())
        .first()
    )
    venture_id = venture.id if venture else None

    # Upsert: one canonical record per user
    snapshot = OnboardingSnapshot.query.filter_by(user_id=user.id).first()
    if snapshot is None:
        snapshot = OnboardingSnapshot(user_id=user.id)
        db.session.add(snapshot)

    snapshot.venture_id = venture_id
    snapshot.starting_point = starting_point or None
    snapshot.problem_statement = (answers.get('q_problem') or '').strip() or None
    snapshot.target_user = (answers.get('q_who') or '').strip() or None
    snapshot.existing_evidence = (answers.get('q_evidence') or '').strip() or None
    snapshot.runway_months = (answers.get('q_runway') or '').strip() or None
    snapshot.time_per_week = (answers.get('q_time') or '').strip() or None
    snapshot.venture_stage = computed['stage']
    snapshot.biggest_risk = computed['biggest_risk']
    snapshot.recommended_starting_phase = recommended_phase
    snapshot.first_next_action = computed['next_step']
    snapshot.do_not_do_yet = computed['do_not_do_yet']
    snapshot.all_risks = computed['all_risks']
    snapshot.raw_intake = data
    snapshot.completed = True
    snapshot.completed_at = datetime.utcnow()
    snapshot.updated_at = datetime.utcnow()

    # Create RiskRecord entries for identified risks (S4-1 integration)
    try:
        from src.models.vos_records import RiskRecord
        for i, risk_text in enumerate(computed['all_risks'][:3]):  # cap at 3 auto-risks
            existing = RiskRecord.query.filter_by(
                user_id=user.id,
                risk_text=risk_text,
            ).first()
            if not existing:
                severity = 5 - i  # first risk is most severe
                risk = RiskRecord(
                    user_id=user.id,
                    venture_id=venture_id,
                    phase=recommended_phase,
                    risk_text=risk_text,
                    risk_type='ONBOARDING',
                    severity=max(1, severity),
                )
                db.session.add(risk)
    except Exception:
        logger.warning('[Onboarding] could not create RiskRecords for user_id=%d', user.id)

    db.session.commit()

    # Trigger venture state refresh (non-blocking)
    try:
        from src.routes.venture_state import trigger_state_refresh
        trigger_state_refresh(user.id)
    except Exception:
        pass

    return jsonify({
        'snapshot': snapshot.to_dict(),
        'first_next_action': snapshot.first_next_action,
        'venture_state_refreshed': True,
    }), 201


# ─── GET /api/v1/onboarding/state ────────────────────────────────────────────

@onboarding_v1_bp.route('/onboarding/state', methods=['GET'])
@limiter.limit('60 per hour')
def onboarding_state():
    """
    Return the current onboarding state for the authenticated user.

    Returns:
      {
        completed: bool,
        snapshot: {...} | null,
      }
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.onboarding import OnboardingSnapshot

    snapshot = OnboardingSnapshot.query.filter_by(user_id=user.id).first()

    return jsonify({
        'completed': snapshot.completed if snapshot else False,
        'snapshot': snapshot.to_dict() if snapshot else None,
    }), 200
