"""
Phase 1 API Route ΓÇö /api/v1/phase1/submit
==========================================
Orchestrates the 4-layer Phase 1 evaluation:
  Layer 1: Phase1RuleEngine (fixed rules) ΓÇö always runs first
  Layer 2: FounderReadinessProfile (DB persistence)
  Layer 3: Phase1NarrativeService (AI reasoning) ΓÇö after Layer 1
  Layer 4: PhaseGate management (unlock / lock gates)
"""
import logging
from flask import Blueprint, request, jsonify

from src.models.assessment import db
from src.models.assessment import Assessment
from src.models.founder_profile import FounderReadinessProfile, PhaseGate, initialize_phase_gates
from src.models.user_action import UserAction
from src.services.phase1_rule_engine import Phase1RuleEngine, LEVEL_HARD_STOP, LEVEL_HARD_BLOCK
from src.services.phase1_narrative_service import Phase1NarrativeService
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

phase1_bp = Blueprint('phase1', __name__)
_rule_engine = Phase1RuleEngine()
_narrative_service = Phase1NarrativeService()


def _paginate_history(query, *order_by):
    try:
        page = max(int(request.args.get('page', 1)), 1)
    except (TypeError, ValueError):
        page = 1
    per_page_arg = request.args.get('per_page')
    if per_page_arg is None:
        per_page_arg = request.args.get('limit', 100)
    try:
        per_page = min(max(int(per_page_arg), 1), 100)
    except (TypeError, ValueError):
        per_page = 100

    total = query.count()
    pages = (total + per_page - 1) // per_page
    page = min(page, pages) if pages else 1
    rows = (
        query.order_by(*order_by)
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return rows, {
        'total': total,
        'page': page,
        'per_page': per_page,
        'pages': pages,
        'has_next': page < pages,
        'has_previous': page > 1,
    }


@phase1_bp.route('/phase1/report', methods=['GET'])
@limiter.limit('120 per hour')
def get_phase1_report():
    """
    Return the latest Founder Readiness Profile in the flat shape expected by
    dashboard contradiction checks, plus the full profile payload for richer UI.

    This endpoint is read-only and must not compute a competing source of truth.
    It mirrors the latest FounderReadinessProfile and includes Venture State
    source_version where available.
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify({'error': error}), status_code

    profile = (
        FounderReadinessProfile.query
        .filter_by(user_id=user.id, is_latest=True)
        .order_by(FounderReadinessProfile.version.desc())
        .first()
    )
    if not profile:
        return jsonify({
            'report': None,
            'message': 'Complete Phase 1 to generate a Founder Readiness Profile.',
        }), 200

    payload = profile.to_dict()
    dimensions = payload.get('dimensions', {})

    def score(name):
        return (dimensions.get(name) or {}).get('score')

    def level(name):
        return (dimensions.get(name) or {}).get('level')

    flat = {
        'id': profile.id,
        'version': profile.version,
        'is_latest': profile.is_latest,
        'overall_readiness_level': profile.overall_readiness_level,
        'recommended_route': profile.recommended_route,
        'founder_type': profile.founder_type,
        'detected_scenario': profile.detected_scenario,
        'risk_level': profile.overall_readiness_level,
        'active_blockers': profile.active_blockers or [],
        'compensation_rules_applied': profile.compensation_rules_applied or [],
        'ai_narrative': profile.ai_narrative,
        'ai_confidence': profile.ai_confidence,
        'financial_readiness_score': score('financial_readiness'),
        'financial_readiness_level': level('financial_readiness'),
        'time_capacity_score': score('time_capacity'),
        'time_capacity_level': level('time_capacity'),
        'personal_stability_score': score('personal_stability'),
        'personal_stability_level': level('personal_stability'),
        'motivation_quality_score': score('motivation_quality'),
        'motivation_quality_level': level('motivation_quality'),
        'skills_experience_score': score('skills_experience'),
        'skills_experience_level': level('skills_experience'),
        'founder_idea_fit_score': score('founder_idea_fit'),
        'founder_idea_fit_level': level('founder_idea_fit'),
        'founder_market_fit_score': score('founder_market_fit'),
        'founder_market_fit_level': level('founder_market_fit'),
        'idea_clarity_score': score('idea_clarity'),
        'idea_clarity_level': level('idea_clarity'),
        'market_validity_score': score('market_validity'),
        'market_validity_level': level('market_validity'),
        'business_model_score': score('business_model'),
        'business_model_level': level('business_model'),
        'network_mentorship_score': score('network_mentorship'),
        'network_mentorship_level': level('network_mentorship'),
        'full_profile': payload,
        'source_version': None,
        'founder_matrix': None,
        'created_at': profile.created_at.isoformat() if profile.created_at else None,
        'updated_at': profile.updated_at.isoformat() if profile.updated_at else None,
    }

    try:
        from src.services.venture_state_service import VentureStateService
        state = VentureStateService().get_or_compute(user.id)
        flat['source_version'] = state.get('source_version')
        flat['founder_matrix'] = state.get('founder_matrix')
    except Exception as exc:
        logger.warning(
            "Could not attach Venture State metadata to phase1 report "
            "user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )

    return jsonify(flat), 200


@phase1_bp.route('/phase1/submit', methods=['POST'])
@limiter.limit('120 per hour')
def submit_phase1():
    """
    Evaluate Phase 1 (Self-Discovery) for the authenticated user.

    Request body: JSON dict of assessment responses (see Phase1RuleEngine.evaluate_all docstring)
    Returns: Full evaluation result including AI narrative and phase gate states.
    """
    # --- Auth ---
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify({'error': error}), status_code

    # --- Validate input ---
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Request body must be a JSON object'}), 400

    user_id = user.id

    # --- Layer 1: Rule Engine (pure Python, no DB, no AI) ---
    try:
        result = _rule_engine.evaluate_all(data)
    except Exception as exc:
        logger.error(
            "Phase1RuleEngine failed user_id=%s error_type=%s",
            user_id,
            type(exc).__name__,
        )
        return jsonify({'error': 'Rule engine evaluation failed'}), 500

    # --- Layer 2: Persist to DB ---
    # TASK-04: capture previous profile score BEFORE creating new version
    _prev_financial_score: int = 50
    _had_prev_profile: bool = False
    try:
        _prev = (
            FounderReadinessProfile.query
            .filter_by(user_id=user_id, is_latest=True)
            .first()
        )
        if _prev:
            _prev_financial_score = _prev.financial_readiness_score or 50
            _had_prev_profile = True
    except Exception:
        pass  # Non-fatal — will just not trigger change impact

    try:
        profile = _upsert_profile(user_id, result, data)
    except Exception as exc:
        logger.error(
            "Failed to persist FounderReadinessProfile "
            "user_id=%s error_type=%s",
            user_id,
            type(exc).__name__,
        )
        return jsonify({'error': 'Failed to save assessment profile'}), 500

    # TASK-04: fire change impact trigger when financial score changes materially (CEO §3.5)
    if _had_prev_profile:
        try:
            from src.services.change_impact_trigger import maybe_create_change_impact
            venture_id = getattr(profile, 'venture_id', None)
            maybe_create_change_impact(
                user_id=user_id,
                venture_id=venture_id,
                phase=1,
                old_score=_prev_financial_score,
                new_score=result.financial.score,
                change_description='Financial readiness score changed on Phase 1 re-submission.',
            )
            db.session.commit()
        except Exception:
            db.session.rollback()
            pass  # Non-fatal

    # --- Ensure Assessment record exists and is marked complete ---
    # This allows the frontend to find the assessmentId on revisit
    # and prevents re-submit from resetting progress.
    try:
        assessment = Assessment.query.filter_by(
            user_id=user_id, phase_id='self_discovery'
        ).first()
        if not assessment:
            assessment = Assessment(
                user_id=user_id,
                phase_id='self_discovery',
                phase_name='Self Discovery',
                started_at=profile.created_at,
            )
            db.session.add(assessment)
        assessment.is_completed = True
        assessment.progress_percentage = 100.0
        assessment.completed_at = assessment.completed_at or profile.created_at
        db.session.commit()
    except Exception as exc:
        logger.warning(
            "Could not upsert Phase 1 Assessment record "
            "user_id=%s error_type=%s",
            user_id,
            type(exc).__name__,
        )
        db.session.rollback()

    # --- Layer 4 (gate management) runs before AI to avoid spending tokens on hard-stops ---
    try:
        gates = _update_phase_gates(user_id, result)
    except Exception as exc:
        logger.warning(
            "Phase gate update failed user_id=%s error_type=%s",
            user_id,
            type(exc).__name__,
        )
        gates = {}  # Non-fatal — return what we have

    # --- Action Loop: auto-create first UserAction based on routing ---
    first_action = None
    try:
        if result.overall_level < LEVEL_HARD_STOP:
            first_action = _create_first_action(user_id, result, profile)
    except Exception as exc:
        logger.warning(
            "Action loop failed user_id=%s error_type=%s — skipping",
            user_id,
            type(exc).__name__,
        )

    # --- Layer 3: AI Narrative (after rule engine, may fail gracefully) ---
    try:
        narrative = _narrative_service.generate_narrative(result, data)
    except Exception as exc:
        logger.warning(
            "Narrative service failed user_id=%s error_type=%s — using fallback",
            user_id,
            type(exc).__name__,
        )
        narrative = {
            'founder_readiness_narrative': '',
            'primary_strength': '',
            'primary_risk': '',
            'next_step_explanation': '',
            'what_not_to_do': [],
            'confidence': 'LOW',
            'is_template': True,
        }

    # --- Persist AI narrative back to profile ---
    try:
        if narrative.get('founder_readiness_narrative'):
            profile.ai_narrative = narrative['founder_readiness_narrative']
            db.session.commit()
    except Exception:
        pass  # Non-fatal

    # --- Sprint E2: refresh venture state snapshot (non-blocking) ---
    try:
        from src.routes.venture_state import trigger_state_refresh
        trigger_state_refresh(user_id)
    except Exception:
        pass  # State refresh failure must never break phase submit

    # --- Sprint P4: detect and persist user type from Phase 1 responses ---
    try:
        from src.services.user_type_detection_service import UserTypeDetectionService
        combined_text = ' '.join(str(v) for v in data.values() if isinstance(v, (str, int, float)))
        flags = UserTypeDetectionService().get_adaptive_flags(combined_text)
        UserTypeDetectionService().update_user_type(user, flags['user_type'])
    except Exception:
        pass  # Non-fatal

    # --- TASK-09: build stabilization plan when hard-blocked ---
    stabilization_plan = None
    if result.overall_level >= LEVEL_HARD_BLOCK:
        try:
            from src.services.stabilization_track_service import StabilizationTrackService
            dims = {k: {'score': getattr(getattr(result, k, None), 'score', 50)} for k in (
                'financial', 'time_capacity', 'personal_stability'
            )}
            stabilization_plan = StabilizationTrackService().build_plan(
                blockers=result.active_blockers,
                result_dimensions=dims,
            )
        except Exception:
            logger.warning('[phase1] stabilization plan build failed for user %s', user_id)

    return jsonify(_build_response(profile, result, narrative, gates, first_action, stabilization_plan)), 200


def _upsert_profile(user_id: int, result, raw_responses: dict) -> FounderReadinessProfile:
    """
    Create a new versioned FounderReadinessProfile, marking any existing
    profiles for this user as is_latest=False.
    """
    profile, _created = FounderReadinessProfile.create_latest(
        user_id,
        # Dimension scores
        financial_readiness_score=result.financial.score,
        financial_readiness_level=result.financial.level,
        time_capacity_score=result.time_capacity.score,
        time_capacity_level=result.time_capacity.level,
        personal_stability_score=result.personal_stability.score,
        personal_stability_level=result.personal_stability.level,
        motivation_quality_score=result.motivation_quality.score,
        motivation_quality_level=result.motivation_quality.level,
        skills_experience_score=result.skills_experience.score,
        skills_experience_level=result.skills_experience.level,
        idea_clarity_score=result.idea_clarity.score,
        idea_clarity_level=result.idea_clarity.level,
        founder_idea_fit_score=result.founder_idea_fit.score,
        founder_idea_fit_level=result.founder_idea_fit.level,
        # legal_employment maps to strategic_position column (pre-migration name)
        strategic_position_score=result.legal_employment.score,
        strategic_position_level=result.legal_employment.level,
        # health_energy maps to evidence_quality column (pre-migration name)
        evidence_quality_score=result.health_energy.score,
        evidence_quality_level=result.health_energy.level,
        founder_market_fit_score=result.founder_market_fit.score,
        founder_market_fit_level=result.founder_market_fit.level,
        market_validity_score=result.market_validity.score,
        market_validity_level=result.market_validity.level,
        business_model_score=result.business_model.score,
        business_model_level=result.business_model.level,
        network_mentorship_score=result.network_mentorship.score,
        network_mentorship_level=result.network_mentorship.level,

        # Composite
        overall_readiness_level=result.overall_level,
        recommended_route=result.recommended_route,
        founder_type=result.founder_type,
        active_blockers=result.active_blockers,
        compensation_rules_applied=result.compensation_rules,
        burnout_signal_detected=result.burnout_signal,
        overload_signal_detected=result.overload_signal,
        detected_scenario=result.detected_scenario,
    )
    db.session.commit()
    return profile


def _update_phase_gates(user_id: int, result) -> dict:
    """
    Ensure Phase 1 gate is IN_PROGRESS (or COMPLETED if no blockers),
    and propagate locks to Phase 2-7. Initialises gates if this is the first run.
    """
    # Ensure phase gates exist
    existing_gates = PhaseGate.query.filter_by(user_id=user_id).count()
    if existing_gates == 0:
        initialize_phase_gates(user_id)

    gate1 = PhaseGate.query.filter_by(user_id=user_id, phase_number=1).first()
    if gate1:
        if result.overall_level >= LEVEL_HARD_STOP:
            gate1.status = 'BLOCKED'
            gate1.blocking_reason = (
                'Critical blocker detected. Review the details and resolve before continuing.'
            )
        elif result.overall_level >= LEVEL_HARD_BLOCK:
            gate1.status = 'IN_PROGRESS'
            gate1.blockers = result.active_blockers[:5]
        else:
            gate1.status = 'IN_PROGRESS'
            gate1.blockers = result.active_blockers[:5]

    db.session.commit()

    # Build summary dict for response
    gates = {}
    all_gates = PhaseGate.query.filter_by(user_id=user_id).all()
    for g in all_gates:
        gates[str(g.phase_number)] = g.status

    return gates


def _create_first_action(user_id: int, result, profile: FounderReadinessProfile):
    """
    Sprint 7 ΓÇö Phase 1 ΓåÆ Action Loop.

    After Phase 1 assessment, immediately create the first proposed action
    so the user is never left on an empty state. The action type depends on
    what the rule engine diagnosed:
      - HARD_BLOCK / STABILIZE route ΓåÆ SEARCH_MENTORS (free action, no capital)
      - ACCELERATE / DEEP_TECH       ΓåÆ DRAFT_DOCUMENT (business plan start)
      - Everything else              ΓåÆ SEARCH_MENTORS (default first step)

    We check for dedup ΓÇö if the same action was already proposed today,
    don't create another one.
    """
    from src.services.phase1_rule_engine import ROUTE_ACCELERATE, ROUTE_DEEP_TECH  # local import to avoid circular

    # Pick action type based on routing
    if result.recommended_route in (ROUTE_ACCELERATE, ROUTE_DEEP_TECH):
        action_type = 'DRAFT_DOCUMENT'
        rationale = (
            f"Phase 1 complete. Your profile suggests accelerated readiness "
            f"(route: {result.recommended_route}). Start drafting your business concept document."
        )
        action_data = {
            'document_type': 'business_concept',
            'phase': 1,
            'founder_type': result.founder_type,
            'route': result.recommended_route,
        }
    else:
        action_type = 'SEARCH_MENTORS'
        rationale = (
            f"Phase 1 complete. Next step: find a mentor who has navigated "
            f"your specific situation (route: {result.recommended_route}). "
            f"This costs nothing and can unlock Phase 2."
        )
        action_data = {
            'search_context': {
                'route': result.recommended_route,
                'founder_type': result.founder_type,
                'active_blockers': result.active_blockers[:3],
            }
        }

    # Dedup: skip if same action_type already PROPOSED or APPROVED for this user today
    existing = (
        UserAction.query
        .filter(
            UserAction.user_id == user_id,
            UserAction.action_type == action_type,
            UserAction.approval_status.in_(['PROPOSED', 'APPROVED', 'MANUAL_SEND_REQUIRED']),
        )
        .first()
    )
    if existing:
        logger.info("Action loop: dedup — %s already exists for user %s (id=%s)",
                    action_type, user_id, existing.id)
        return existing

    # P0-2: use UserActionService to go through the proper state machine with audit trail
    from src.services.user_action_service import UserActionService
    _svc = UserActionService()
    try:
        action = _svc.propose_action(
            user_id=user_id,
            action_type=action_type,
            action_data=action_data or {},
            rationale=rationale,
        )
    except ValueError:
        # Duplicate detected by service (content hash) — fetch existing
        content_hash = UserAction.compute_content_hash(action_type, action_data or {})
        action = UserAction.query.filter_by(
            user_id=user_id,
            content_hash=content_hash,
            approval_status='PROPOSED',
        ).first()
        if not action:
            # Fallback: fetch any open action of this type
            action = (
                UserAction.query
                .filter(
                    UserAction.user_id == user_id,
                    UserAction.action_type == action_type,
                    UserAction.approval_status.in_(['PROPOSED', 'APPROVED']),
                )
                .first()
            )
    logger.info("Action loop: created %s (status=%s) for user %s",
                action_type, action.approval_status if action else 'none', user_id)
    return action


def _build_response(profile: FounderReadinessProfile, result, narrative: dict,
                    gates: dict, first_action=None, stabilization_plan=None) -> dict:
    """Assemble the final API response."""
    resp = {
        'profile_id': profile.id,
        'version': profile.version,
        'overall_readiness_level': result.overall_level,
        'recommended_route': result.recommended_route,
        'founder_type': result.founder_type,
        'detected_scenario': result.detected_scenario,
        'active_blockers': result.active_blockers,
        'allowed_actions': result.allowed_actions,
        'blocked_actions': result.blocked_actions,
        'compensation_rules': result.compensation_rules,
        'burnout_signal': result.burnout_signal,
        'overload_signal': result.overload_signal,
        'dimensions': {
            'financial': {'score': result.financial.score, 'level': result.financial.level},
            'time_capacity': {'score': result.time_capacity.score, 'level': result.time_capacity.level},
            'personal_stability': {'score': result.personal_stability.score, 'level': result.personal_stability.level},
            'motivation_quality': {'score': result.motivation_quality.score, 'level': result.motivation_quality.level},
            'skills_experience': {'score': result.skills_experience.score, 'level': result.skills_experience.level},
            'idea_clarity': {'score': result.idea_clarity.score, 'level': result.idea_clarity.level},
            'founder_idea_fit': {'score': result.founder_idea_fit.score, 'level': result.founder_idea_fit.level},
            'legal_employment': {'score': result.legal_employment.score, 'level': result.legal_employment.level},
            'health_energy': {'score': result.health_energy.score, 'level': result.health_energy.level},
        },
        'ai_narrative': {
            'narrative': narrative.get('founder_readiness_narrative', ''),
            'primary_strength': narrative.get('primary_strength', ''),
            'primary_risk': narrative.get('primary_risk', ''),
            'next_step_explanation': narrative.get('next_step_explanation', ''),
            'what_not_to_do': narrative.get('what_not_to_do', []),
            'confidence': narrative.get('confidence', 'LOW'),
            'is_template': narrative.get('is_template', False),
        },
        'first_action': {
            'id':              first_action.id,
            'action_type':     first_action.action_type,
            'approval_status': first_action.approval_status,
            'rationale':       first_action.rationale,
            'action_data':     first_action.action_data,
        } if first_action else None,
    }
    if stabilization_plan is not None:
        resp['stabilization_plan'] = stabilization_plan
    return resp


@phase1_bp.route('/phase1/stabilization-plan', methods=['GET'])
@limiter.limit('120 per hour')
def get_stabilization_plan():
    """
    TASK-09 / S8-1: Return the current user's stabilization plan derived from their
    latest Phase 1 FounderReadinessProfile. Returns 404 if no profile exists.

    S8-1 additions: diagnosis, allowed_actions, blocked_actions,
    runway_months_estimated, low_cost_validation_steps, review_checklist.
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify({'error': error}), status_code

    profile = (
        FounderReadinessProfile.query
        .filter_by(user_id=user.id, is_latest=True)
        .first()
    )
    if not profile:
        return jsonify({'error': 'No Phase 1 assessment found. Complete Phase 1 first.'}), 404

    from src.services.phase1_rule_engine import LEVEL_HARD_BLOCK
    blockers = profile.active_blockers or []
    overall_level = profile.overall_readiness_level or 0

    if overall_level < LEVEL_HARD_BLOCK and not blockers:
        return jsonify({'stabilization_needed': False, 'stabilization_plan': None}), 200

    from src.services.stabilization_track_service import StabilizationTrackService
    dims = {
        'financial': {'score': profile.financial_readiness_score or 50},
        'time_capacity': {'score': profile.time_capacity_score or 50},
        'personal_stability': {'score': profile.personal_stability_score or 50},
    }
    raw_blockers = [{'message': b, 'code': b} if isinstance(b, str) else b for b in blockers]
    plan = StabilizationTrackService().build_plan(
        blockers=raw_blockers,
        result_dimensions=dims,
    )

    # S8-1: Estimate runway months from financial score (proxy until runway recorded explicitly)
    fin_score = profile.financial_readiness_score or 50
    if fin_score >= 80:
        runway_months = 12
    elif fin_score >= 60:
        runway_months = 6
    elif fin_score >= 40:
        runway_months = 3
    elif fin_score >= 20:
        runway_months = 1
    else:
        runway_months = 0

    # S8-1: diagnosis — human-readable route context
    route = profile.recommended_route or 'STABILIZE'
    diagnosis = {
        'route': route,
        'overall_level': overall_level,
        'runway_months_estimated': runway_months,
        'runway_status': (
            'CRITICAL' if runway_months < 1 else
            'LOW' if runway_months < 3 else
            'MODERATE' if runway_months < 6 else
            'ADEQUATE'
        ),
        'active_blocker_count': len(blockers),
        'summary': (
            f'You have approximately {runway_months} month{"s" if runway_months != 1 else ""} '
            f'of runway and {len(blockers)} active blocker{"s" if len(blockers) != 1 else ""}. '
            'Complete stabilization tasks before advancing to venture-building phases.'
        ),
    }

    # S8-1: Allowed safe activities (low-risk, no capital required)
    allowed_actions = [
        {'id': 'learn', 'label': 'Learning and research', 'description': 'Study your market, customer problems, and competitors'},
        {'id': 'network', 'label': 'Networking and mentorship', 'description': 'Connect with mentors and potential advisors — free and high-leverage'},
        {'id': 'journal', 'label': 'Journaling and reflection', 'description': 'Document your ideas, assumptions, and daily observations'},
        {'id': 'low_cost_validate', 'label': 'Low-cost customer conversations', 'description': 'Talk to potential customers at zero cost — no product needed'},
        {'id': 'skills', 'label': 'Skill development', 'description': 'Build skills directly relevant to your venture idea'},
    ]

    # S8-1: Blocked high-risk actions (cannot access until stabilization resolved)
    blocked_actions = [
        {'id': 'paid_ads', 'label': 'Paid advertising', 'reason': 'Requires capital you cannot safely deploy under <3 months runway'},
        {'id': 'hire', 'label': 'Hiring or contractor spend', 'reason': 'Creates fixed obligations when runway is below safe threshold'},
        {'id': 'product_build', 'label': 'Full product build', 'reason': 'Large time and capital commitment — de-risk with conversations first'},
        {'id': 'investment_pitch', 'label': 'Seeking investment', 'reason': 'Investors require stable personal finance signal before committing'},
        {'id': 'legal_entity', 'label': 'Legal entity formation', 'reason': 'Not required until you have validated demand and stable runway'},
    ] if runway_months < 3 else []

    # S8-1: Low-cost validation steps
    low_cost_steps = [
        {'order': 1, 'title': 'Write your riskiest assumption', 'what': 'Identify the one thing that, if wrong, kills your idea', 'cost': 'Free'},
        {'order': 2, 'title': 'Identify 5 potential customers', 'what': 'Find and name specific people who would pay for your solution', 'cost': 'Free'},
        {'order': 3, 'title': 'Have 3 problem-focused conversations', 'what': 'Ask about the pain — do not pitch your solution', 'cost': 'Free'},
        {'order': 4, 'title': 'Write a 1-page concept summary', 'what': 'One page: problem, solution, who it is for, why now', 'cost': 'Free'},
        {'order': 5, 'title': 'Get 3 reactions to your summary', 'what': 'Share with people who would use it — record their honest feedback', 'cost': 'Free'},
    ]

    # S8-1: Review checklist (before re-running Phase 1)
    review_checklist = [
        {'id': 'rc_1', 'item': 'Monthly income exceeds monthly expenses'},
        {'id': 'rc_2', 'item': 'At least 3 months of expenses covered by savings or income'},
        {'id': 'rc_3', 'item': 'No debt currently in arrears or default risk'},
        {'id': 'rc_4', 'item': 'At least 5 hours per week available for venture work'},
        {'id': 'rc_5', 'item': 'Not currently experiencing burnout or significant personal crisis'},
        {'id': 'rc_6', 'item': 'Completed at least one low-cost customer conversation'},
        {'id': 'rc_7', 'item': 'Clear on who specifically would pay for your idea'},
    ]

    return jsonify({
        'stabilization_needed': True,
        'stabilization_plan': plan,
        'diagnosis': diagnosis,
        'allowed_actions': allowed_actions,
        'blocked_actions': blocked_actions,
        'low_cost_validation_steps': low_cost_steps,
        'review_checklist': review_checklist,
        'source_version': 'stabilization_v2',
    }), 200


@phase1_bp.route('/phase1/runway-update', methods=['POST'])
@limiter.limit('60 per hour')
def update_runway():
    """
    S8-1: Allow user to record a new runway estimate (months of financial runway).
    When criteria met (runway >= 3), this refreshes venture state and may
    resolve the stabilization blocker.
    """
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify({'error': error}), status_code

    data = request.get_json(silent=True) or {}
    runway_months = data.get('runway_months')
    if runway_months is None or not isinstance(runway_months, (int, float)) or runway_months < 0:
        return jsonify({'error': 'runway_months must be a non-negative number'}), 400

    profile = (
        FounderReadinessProfile.query
        .filter_by(user_id=user.id, is_latest=True)
        .first()
    )
    if not profile:
        return jsonify({'error': 'No Phase 1 profile found'}), 404

    # Map runway months to a financial score
    if runway_months >= 12:
        new_fin_score = 90
    elif runway_months >= 6:
        new_fin_score = 75
    elif runway_months >= 3:
        new_fin_score = 60
    elif runway_months >= 1:
        new_fin_score = 35
    else:
        new_fin_score = 10

    old_fin_score = profile.financial_readiness_score or 50
    profile.financial_readiness_score = new_fin_score

    # Check if runway update resolves the blocker (>= 3 months = meets minimum threshold)
    blocker_resolved = runway_months >= 3

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({'error': 'Failed to save runway update'}), 500

    # Trigger state refresh (non-blocking)
    try:
        from src.routes.venture_state import trigger_state_refresh
        trigger_state_refresh(user.id)
    except Exception:
        pass

    # If materially changed, fire change impact
    if abs(new_fin_score - old_fin_score) >= 10:
        try:
            from src.services.change_impact_trigger import maybe_create_change_impact
            venture_id = getattr(profile, 'venture_id', None)
            maybe_create_change_impact(
                user_id=user.id,
                venture_id=venture_id,
                phase=1,
                old_score=old_fin_score,
                new_score=new_fin_score,
                change_description=f'User updated runway estimate to {runway_months} months.',
            )
            db.session.commit()
        except Exception:
            db.session.rollback()

    return jsonify({
        'runway_months': runway_months,
        'blocker_resolved': blocker_resolved,
        'new_financial_score': new_fin_score,
        'message': (
            'Runway updated. Re-run your Phase 1 assessment to check if blockers are resolved.'
            if blocker_resolved
            else 'Runway recorded. Complete stabilization tasks and reach 3+ months runway to unlock next phases.'
        ),
    }), 200


# ── TASK-10: Version History ──────────────────────────────────────────────────
@phase1_bp.route('/phase1/history', methods=['GET'])
@limiter.limit('60 per hour')
def get_phase1_history():
    """Return a bounded page of the authenticated user's profile history."""
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code

    profiles, pagination = _paginate_history(
        FounderReadinessProfile.query
        .filter_by(user_id=user.id),
        FounderReadinessProfile.version.desc(),
        FounderReadinessProfile.id.desc(),
    )
    return jsonify({
        'phase': 1,
        'phase_label': 'Self Discovery',
        'deliverable': 'Founder Readiness Profile',
        'versions': [
            {
                'version':         p.version,
                'is_latest':       p.is_latest,
                'overall_level':   p.overall_readiness_level,
                'overall_score':   p.confidence_score,
                'blockers':        p.active_blockers or [],
                'created_at':      p.created_at.isoformat() if p.created_at else None,
            }
            for p in profiles
        ],
        **pagination,
    }), 200
