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
    except Exception as exc:
        logger.error(
            '[Cockpit] failed to build cockpit user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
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

    except Exception as exc:
        logger.error(
            '[ProgressSummary] failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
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
    except Exception as exc:
        logger.error(
            '[ScoreFreshness] failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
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
    except Exception as exc:
        logger.error(
            '[LowScore] failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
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
    except Exception as exc:
        logger.error(
            '[FounderMatrix] failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'founder_matrix_failed'}), 500


# ---------------------------------------------------------------------------
# GET /api/v1/venture/strategy  — S4-1 decision cockpit
# ---------------------------------------------------------------------------
@venture_cockpit_bp.route('/venture/strategy', methods=['GET'])
@limiter.limit('120 per hour')
def get_venture_strategy():
    """
    S4-1: Strategy Engine decision cockpit.

    Composes: Venture State + phase deliverables + evidence ledger +
              post-journey decision/roadmap + safety warnings.

    Answers:
      1. What strategic mode are we in?
      2. Why this mode?
      3. What evidence supports it (human-readable sentences)?
      4. What is blocked?
      5. What are the top strategic options (with tradeoffs)?
      6. What action must user approve/do next (canonical action id)?
      7. What changes if new evidence arrives (sensitivity)?

    Response:
      {
        diagnosis: {mode, mode_label, why_mode, current_phase, phase_label, status},
        evidence_sentences: [str],
        blockers: [{title, reason, action_url}],
        options: [{id, title, description, evidence_for, risks, tradeoffs, recommended}],
        next_action: {id, title, why_now, url, action_id, expected_effect},
        sensitivity: {what_changes_if: [str]},
        source_version: 'strategy_v1',
      }
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        from src.services.venture_state_service import VentureStateService
        from src.services.evidence_formatter import EvidenceFormatter
        from src.models.ecosystem import EvidenceLedgerEntry
        from src.models.user_action import UserAction

        formatter = EvidenceFormatter()
        state = VentureStateService().get_or_compute(user.id)

        # ── Diagnosis ──────────────────────────────────────────────────────
        phase_gates    = state.get('phase_gates') or {}
        state_next_action = state.get('next_required_action') or {}
        state_journey_stage = state.get('journey_stage') or 'IN_PROGRESS'
        current_phase  = state.get('current_phase') or 1
        blockers_raw   = state.get('blockers') or []

        # Determine strategic mode
        pj_decision = {}
        recommended_mode = None
        try:
            from src.services.post_journey_decision_service import PostJourneyDecisionService
            pj_decision = PostJourneyDecisionService().compute(user.id, state=state) or {}
            recommended_mode = pj_decision.get('recommended_mode')
        except Exception:
            pass

        # The post-journey decision is canonical once available.  State is
        # still the source for in-journey users and as a compatibility fallback
        # for older decision-service responses.
        validated_phase_count = sum(
            1 for gate in phase_gates.values()
            if isinstance(gate, dict) and gate.get('status') == 'VALIDATED_COMPLETE'
        )
        decision_stage = pj_decision.get('journey_stage')
        # The decision service's error fallback and stale state snapshots can
        # both be POST_JOURNEY-shaped. Never promote an in-progress founder
        # until all seven canonical gates are validated.
        journey_stage = (
            'IN_PROGRESS'
            if validated_phase_count < 7
            else decision_stage or state_next_action.get('journey_stage') or state_journey_stage
        )
        next_action = (
            {**state_next_action, **(pj_decision.get('next_responsible_action') or {})}
            if journey_stage == 'POST_JOURNEY'
            else state_next_action
        )
        is_post_journey = journey_stage == 'POST_JOURNEY'

        if is_post_journey and recommended_mode:
            mode_id = recommended_mode
            mode_label = pj_decision.get('mode_label') or recommended_mode.replace('_', ' ').title()
            mode_default_why = pj_decision.get('mode_description') or 'Mode selected based on your phase outcomes.'
            why_mode = pj_decision.get('mode_reason') or pj_decision.get('mode_description') or mode_default_why
            phase_label = 'Post-Journey Operating Phase'
            diagnosis_status = 'ACTIVE'
        else:
            mode_id = 'IN_JOURNEY'
            mode_label = f'Phase {current_phase} — Validation Journey'
            why_mode = (
                f'You are progressing through Phase {current_phase}. '
                'Strategy is locked until all phases validate. '
                'Each phase gate must be evidence-validated before the next unlocks.'
            )
            phase_label = _phase_label(current_phase)
            diagnosis_status = 'IN_PROGRESS' if not blockers_raw else 'BLOCKED'

        diagnosis = {
            'mode': mode_id,
            'mode_label': mode_label,
            'why_mode': why_mode,
            'current_phase': current_phase,
            'phase_label': phase_label,
            'status': diagnosis_status,
            'journey_stage': journey_stage,
        }

        # ── Evidence sentences (S4-2 formatter) + claim-level evidence (S7-1) ──
        raw_evidence = []
        evidence_with_claims = []

        # From evidence ledger
        try:
            recent_evidence = (
                EvidenceLedgerEntry.query
                .filter_by(user_id=user.id)
                .order_by(EvidenceLedgerEntry.created_at.desc())
                .limit(10)
                .all()
            )
            for e in recent_evidence:
                desc = getattr(e, 'description', None) or getattr(e, 'content', None) or getattr(e, 'title', None)
                raw_evidence.append({
                    'source': 'EVIDENCE_LEDGER',
                    'field': 'description',
                    'value': desc,
                })
                # S7-1: Build claim-annotated evidence item
                from src.services.evidence_impact_service import EvidenceImpactService
                _impact_svc = EvidenceImpactService()
                impact = _impact_svc.compute_impact(
                    evidence_type=getattr(e, 'evidence_type', 'general'),
                    strength=getattr(e, 'strength', 'BELIEF'),
                    phase=getattr(e, 'phase', None),
                    description=desc or '',
                )
                evidence_with_claims.append({
                    'id': e.id,
                    'evidence_type': getattr(e, 'evidence_type', ''),
                    'strength': getattr(e, 'strength', ''),
                    'description': (desc or '')[:200],
                    'phase': getattr(e, 'phase', None),
                    'impact': impact,
                })
        except Exception:
            pass

        # From post-journey decision
        if is_post_journey:
            for item in (pj_decision.get('evidence_basis') or []):
                raw_evidence.append({'source': 'POST_JOURNEY_DECISION', 'field': None, 'value': str(item) if item else None})

        # From phase deliverables (if available in state)
        deliverables = state.get('deliverables_status') or {}
        for phase_key, dl in deliverables.items() if hasattr(deliverables, 'items') else []:
            report_data = dl.get('report_data') if isinstance(dl, dict) else None
            if report_data:
                source_key = f'PHASE_{phase_key.upper()}_REPORT' if not phase_key.startswith('PHASE') else phase_key
                for field, value in (report_data.items() if isinstance(report_data, dict) else []):
                    if value and not isinstance(value, (dict, list)):
                        raw_evidence.append({'source': source_key, 'field': field, 'value': str(value)})

        evidence_sentences = formatter.format_evidence_list(raw_evidence, max_sentences=6)

        # Fallback: add a sentence about evidence count
        if not evidence_sentences:
            try:
                evidence_count = EvidenceLedgerEntry.query.filter_by(user_id=user.id).count()
                if evidence_count > 0:
                    evidence_sentences = [f'{evidence_count} evidence point(s) recorded in your evidence ledger.']
            except Exception:
                pass

        # ── Blockers ───────────────────────────────────────────────────────
        blockers = []
        for b in (blockers_raw or [])[:4]:
            if isinstance(b, str):
                blockers.append({'title': b, 'reason': b, 'action_url': '/action-center'})
            elif isinstance(b, dict):
                blockers.append({
                    'title': b.get('title', b.get('reason', str(b))),
                    'reason': b.get('reason', b.get('description', str(b))),
                    'action_url': b.get('url', '/action-center'),
                })

        # ── Strategic options (at least 2) ─────────────────────────────────
        options = _build_options(
            is_post_journey=is_post_journey,
            pj_decision=pj_decision,
            recommended_mode=recommended_mode,
            current_phase=current_phase,
            evidence_sentences=evidence_sentences,
            blockers=blockers,
            state=state,
        )

        # ── Next action ────────────────────────────────────────────────────
        na = {}
        if next_action and isinstance(next_action, dict):
            na = {
                'id':              next_action.get('id'),
                'type':            next_action.get('type'),
                'title':           next_action.get('title'),
                'why_now':         next_action.get('why_now'),
                'expected_effect': next_action.get('expected_effect'),
                'url':             next_action.get('url', '/action-center'),
                'action_id':       next_action.get('id'),
            }

        # ── Sensitivity (what changes if new evidence arrives) ─────────────
        sensitivity_items = _build_sensitivity(
            is_post_journey=is_post_journey,
            state=state,
            current_phase=current_phase,
            blockers=blockers,
        )

        return jsonify({
            'diagnosis':          diagnosis,
            'evidence_sentences': evidence_sentences,
            'evidence_with_claims': evidence_with_claims,
            'blockers':           blockers,
            'options':            options,
            'next_action':        na if na else None,
            'sensitivity':        {'what_changes_if': sensitivity_items},
            'source_version':     'strategy_v1',
        }), 200

    except Exception as exc:
        logger.error(
            '[Strategy] failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'strategy_build_failed'}), 500


def _phase_label(phase: int) -> str:
    labels = {
        1: 'Phase 1 — Purpose Discovery',
        2: 'Phase 2 — Value Zone',
        3: 'Phase 3 — Market Research',
        4: 'Phase 4 — Value Proposition',
        5: 'Phase 5 — Business Model',
        6: 'Phase 6 — Business Development',
        7: 'Phase 7 — Business Prototype Test',
    }
    return labels.get(phase, f'Phase {phase}')


def _build_options(
    is_post_journey: bool,
    pj_decision: dict,
    recommended_mode: str | None,
    current_phase: int,
    evidence_sentences: list,
    blockers: list,
    state: dict,
) -> list[dict]:
    """Return at least 2 strategic option dicts with tradeoffs."""

    if is_post_journey:
        # Build options from post-journey decision
        all_modes = [
            {
                'id': 'operations',
                'title': 'Operations Mode',
                'description': 'Systematize delivery, build SOPs, reduce time-per-customer.',
                'evidence_for': [s for s in evidence_sentences if 'deliver' in s.lower() or 'bottleneck' in s.lower() or 'operational' in s.lower()][:2]
                                or ['Operational constraints identified in prototype testing.'],
                'risks': ['Slower revenue growth', 'May under-invest in sales/marketing'],
                'tradeoffs': 'Slower growth but higher delivery reliability and margin.',
                'recommended': recommended_mode == 'operations',
            },
            {
                'id': 'growth',
                'title': 'Growth Mode',
                'description': 'Prioritize customer acquisition, referrals, and market penetration.',
                'evidence_for': [s for s in evidence_sentences if 'customer' in s.lower() or 'market' in s.lower() or 'revenue' in s.lower()][:2]
                                or ['Customer demand validated. Market opportunity identified.'],
                'risks': ['Delivery may break under load', 'Higher burn rate', 'Requires strong SOPs first'],
                'tradeoffs': 'Faster revenue growth but higher operational risk.',
                'recommended': recommended_mode == 'growth',
            },
            {
                'id': 'improvement',
                'title': 'Improvement Mode',
                'description': 'Iterate product/service based on customer feedback loops.',
                'evidence_for': ['Customer feedback cycles established.'],
                'risks': ['Feature creep', 'Delayed revenue scale'],
                'tradeoffs': 'Better product-market fit over time, at cost of speed.',
                'recommended': recommended_mode == 'improvement',
            },
            {
                'id': 'stabilization',
                'title': 'Stabilization Mode',
                'description': 'Protect current position, reduce operating risk, build reserves.',
                'evidence_for': ['Risk factors identified requiring consolidation.'],
                'risks': ['Missed growth window', 'Competitor advantage'],
                'tradeoffs': 'Lower risk, lower growth. Appropriate when core is fragile.',
                'recommended': recommended_mode == 'stabilization',
            },
            {
                'id': 'funding',
                'title': 'Funding Mode',
                'description': 'Prepare readiness materials and approach suitable funding partners.',
                'evidence_for': ['Funding readiness is the current post-journey recommendation.'],
                'risks': ['Premature outreach', 'Dilution or repayment pressure'],
                'tradeoffs': 'More capital for execution, with additional external obligations.',
                'recommended': recommended_mode == 'funding',
            },
            {
                'id': 'monitoring',
                'title': 'Monitoring Mode',
                'description': 'Track venture health, runway, and operating signals without growth pressure.',
                'evidence_for': ['The venture is stable and benefits from regular health checks.'],
                'risks': ['Stagnation', 'Delayed response to changing conditions'],
                'tradeoffs': 'Lower operating risk in exchange for slower expansion.',
                'recommended': recommended_mode == 'monitoring',
            },
            {
                'id': 'optimization',
                'title': 'Optimization Mode',
                'description': 'Fix delivery, pricing, or customer fit issues before accelerating.',
                'evidence_for': ['Phase 7 identified issues to resolve before scaling.'],
                'risks': ['Slower growth', 'Extended iteration cycle'],
                'tradeoffs': 'Improve fundamentals before taking on additional demand.',
                'recommended': recommended_mode == 'optimization',
            },
            {
                'id': 'accountability',
                'title': 'Accountability Mode',
                'description': 'Resolve blockers and maintain responsible review checkpoints.',
                'evidence_for': ['A blocker or missing decision requires explicit follow-through.'],
                'risks': ['Execution pause', 'Decision fatigue'],
                'tradeoffs': 'Protects the venture by making constraints visible before resuming.',
                'recommended': recommended_mode == 'accountability',
            },
            {
                'id': 'new_venture',
                'title': 'New Venture Mode',
                'description': 'Use accumulated learning to define a focused pivot or next venture.',
                'evidence_for': ['Current direction needs a structured pivot or closure review.'],
                'risks': ['Repeating prior assumptions', 'Resetting near-term momentum'],
                'tradeoffs': 'Preserves learning while changing direction.',
                'recommended': recommended_mode == 'new_venture',
            },
        ]
        # Sort recommended first, return top 3
        all_modes.sort(key=lambda o: (0 if o['recommended'] else 1))
        return all_modes[:3]

    else:
        # In-journey options: validate vs skip-ahead
        has_blockers = len(blockers) > 0
        options = [
            {
                'id': 'validate_phase',
                'title': f'Validate Phase {current_phase} Fully',
                'description': (
                    f'Complete all evidence requirements for Phase {current_phase} '
                    'before advancing. All gates pass at validation level.'
                ),
                'evidence_for': [
                    'CEO evidence hierarchy requires behavioral/direct evidence to validate.',
                    'Phase gate is deterministic — cannot be overridden by AI.',
                ],
                'risks': ['More time required', 'May require additional customer conversations'],
                'tradeoffs': 'Slower but higher confidence in each phase outcome.',
                'recommended': True,
            },
            {
                'id': 'address_blockers' if has_blockers else 'build_evidence',
                'title': 'Address Blockers First' if has_blockers else 'Build Direct Evidence',
                'description': (
                    'Resolve the current blockers before continuing phase work.'
                    if has_blockers
                    else 'Add direct (not belief/opinion) evidence to strengthen your phase score.'
                ),
                'evidence_for': [
                    b['title'] for b in blockers[:2]
                ] if has_blockers else [
                    'Current evidence is below threshold for phase validation.',
                ],
                'risks': ['Blocking issues will propagate to future phases if not resolved'],
                'tradeoffs': 'Removes obstacles that would otherwise compound later.',
                'recommended': False,
            },
        ]
        return options


def _build_sensitivity(
    is_post_journey: bool,
    state: dict,
    current_phase: int,
    blockers: list,
) -> list[str]:
    """Return 2-4 sensitivity sentences about what changes if new evidence arrives."""

    items = []

    if is_post_journey:
        items.append(
            'If 2+ direct customer evidence points are added → '
            'Operating mode confidence rises and roadmap priorities may reorder.'
        )
        items.append(
            'If delivery time improves by 30% → Growth Mode viability increases '
            'and may become the recommended option.'
        )
        items.append(
            'If a new risk is recorded in the evidence ledger → '
            'Stabilization Mode weight increases and blockers update.'
        )
    else:
        items.append(
            f'If Phase {current_phase} evidence reaches BEHAVIORAL level → '
            'Phase gate validates and the next phase unlocks immediately.'
        )
        if blockers:
            items.append(
                'If current blockers are resolved → '
                'Next required action will shift to phase advancement.'
            )
        items.append(
            'If you add 2+ direct customer conversations → '
            'Evidence quality score rises, reducing validation risk.'
        )

    return items
