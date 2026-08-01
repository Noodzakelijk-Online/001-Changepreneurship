"""
Venture State API — Sprint E2
==============================
GET  /api/v1/venture/state         — returns cached or freshly computed venture state
POST /api/v1/venture/state/refresh — force-recomputes and returns fresh state

This is the single backend authority for all venture state.
Frontend must read gate decisions, blocker status, and next action from here.
Local state / static fallbacks are prohibited (Sprint E5 will enforce this).
"""
import logging

from flask import Blueprint, jsonify

from src.services.venture_state_service import VentureStateService
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

venture_state_bp = Blueprint('venture_state', __name__)
_state_svc = VentureStateService()


# ---------------------------------------------------------------------------
# Helper — callable from other routes to trigger async state refresh
# ---------------------------------------------------------------------------
def trigger_state_refresh(user_id: int) -> None:
    """
    Fire-and-forget venture state refresh.
    Call this from any route that changes phase data or evidence.
    Errors are swallowed — the refresh is best-effort so it never breaks a caller.
    """
    try:
        _state_svc.compute(user_id)
    except Exception as exc:
        logger.error(
            '[VentureState] background refresh failed user_id=%d error_type=%s',
            user_id,
            type(exc).__name__,
        )


# ---------------------------------------------------------------------------
# GET /api/v1/venture/state
# ---------------------------------------------------------------------------
@venture_state_bp.route('/venture/state', methods=['GET'])
@limiter.limit('300 per hour')
def get_venture_state():
    """
    Returns the complete canonical venture state (schema v3).
    Uses cached snapshot if fresh (<5 min), otherwise recomputes.

    Response shape (T2+T3 canonical):
    {
      "venture_state": {
        "user_id": 5,
        "venture_id": 3,
        "current_phase": 4,
        "current_phase_id": "business_pillars",
        "venture_mode": "CONTINUE",
        "user_type": null,
        // T2: VALIDATED_COMPLETE only — never ambiguous
        "validated_complete_phases": [1, 2],
        "draft_complete_phases": [3],
        // legacy compat — also VALIDATED only (not DRAFT)
        "completed_phases": [1, 2],
        // T3: unambiguous summary block
        "phase_summary": {
          "validated_complete_count": 2,
          "draft_complete_count": 1,
          "blocked_count": 0,
          "stale_count": 0,
          "in_progress_count": 1,
          "not_started_count": 3,
          "current_phase": 4,
          "current_phase_id": "business_pillars",
          "next_recommended_phase": 3
        },
        "phase_gates": {
          "market_research": { "order": 3, "status": "DRAFT_COMPLETE", "locked": false, ... },
          ...
        },
        "deliverables": {
          "phase_3": {
            "exists": true, "status": "STALE", "effective_status": "STALE",
            "stale_reasons": ["..."], "current_state_version": "abc123"
          }
        },
        "blockers": [],
        "stale_evidence": [],
        "missing_evidence": [],
        "evidence_summary": {
          "total": 2, "direct_count": 1, "behavioral_count": 0,
          "ai_research_count": 1, "stale_count": 0,
          "has_direct_evidence": true, "missing_required": []
        },
        "next_required_action": { "type": "VALIDATE_PHASE", "phase": 3, "message": "..." },
        "routing_decision": "CONTINUE",
        "venture_summary": { "id": 3, "name": "...", "status": "VALIDATED" },
        "source_version": {
          "computed_at": "2026-05-14T10:00:00",
          "schema_version": "v3-canonical",
          "inputs_hash": "a1b2c3d4e5f6"
        },
        "computed_at": "2026-05-14T10:00:00",
        "_cache_hit": true
      }
    }
    Note: completed_phases == validated_complete_phases. DRAFT_COMPLETE is NEVER
    counted as completed. Use phase_summary.draft_complete_count for draft count.
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    try:
        state = _state_svc.get_or_compute(user.id)
        # Canonical contract is the wrapped `venture_state` object. The
        # top-level fields below are read-only compatibility aliases for older
        # clients/tests; they are copied from the same canonical state, never
        # recomputed here.
        return jsonify({
            'venture_state': state,
            'phase_gates': state.get('phase_gates', {}),
            'phase_summary': state.get('phase_summary', {}),
            'not_ready_for': state.get('not_ready_for', []),
            'validated_complete_phases': state.get('validated_complete_phases', []),
            'draft_complete_phases': state.get('draft_complete_phases', []),
            'completed_phases': state.get('completed_phases', []),
            'source_version': state.get('source_version', {}),
        }), 200
    except Exception as exc:
        logger.error(
            '[VentureState] GET failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'Failed to load venture state'}), 500


# ---------------------------------------------------------------------------
# POST /api/v1/venture/state/refresh
# ---------------------------------------------------------------------------
@venture_state_bp.route('/venture/state/refresh', methods=['POST'])
@limiter.limit('2000 per hour' if __import__('os').getenv('ENABLE_TEST_HELPERS','false').lower() in ('1','true','yes') else '120 per hour')
def refresh_venture_state():
    """
    Force-recomputes the venture state and returns fresh data.
    Called automatically by:
      - Phase submit routes (phase1..phase7)
      - Evidence add routes
      - Action outcome routes (Sprint E6)
    Can also be called explicitly by the frontend after any state-changing operation.
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    try:
        state = _state_svc.compute(user.id)  # always recomputes
        return jsonify({'venture_state': state, 'refreshed': True}), 200
    except Exception as exc:
        logger.error(
            '[VentureState] refresh failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'Failed to refresh venture state'}), 500


# ---------------------------------------------------------------------------
# GET /api/v1/venture/state/actions   — T6: canonical actions from state
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# POST /api/v1/venture/state/sync  — T4: sync assessment→canonical artifacts
# ---------------------------------------------------------------------------
@venture_state_bp.route('/venture/state/sync', methods=['POST'])
@limiter.limit('60 per hour')
def sync_canonical_artifacts():
    """
    T4: AssessmentToCanonicalArtifactSyncService — sync all assessment responses
    into canonical artifacts (FounderReadinessProfile, VentureRecord, etc.)
    for any phase whose artifact is missing or has empty canonical fields.

    This endpoint is idempotent and safe to call after any assessment completion.
    It is especially needed for users who completed assessments with old frontend QIDs
    that didn't match the bridge QID mapping (e.g. 'problem-experiences' vs 'problem-statement').

    After sync, it force-recomputes venture state so the caller sees updated gate statuses.

    Response: { "sync_results": {...}, "venture_state": {...} }
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    sync_results = None
    sync_exception = False
    try:
        from src.services.assessment_to_canonical_artifact_sync import AssessmentToCanonicalArtifactSyncService
        sync_svc = AssessmentToCanonicalArtifactSyncService()
        sync_results = sync_svc.sync_all(user.id)
    except Exception as exc:
        logger.error(
            '[VentureState] sync_canonical_artifacts failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        sync_exception = True

    if sync_exception:
        # Hard failure — return 500 so tests and callers can detect it
        return jsonify({
            'success': False,
            'error': 'sync_service_failed',
            'message': 'Assessment artifact sync raised an unhandled exception. Check server logs.',
        }), 500

    # Check if any individual phase sync raised an exception (they return {'error': 'exception'})
    has_phase_error = any(
        isinstance(v, dict) and v.get('error') == 'exception'
        for v in sync_results.values()
    )

    # Always refresh state after sync
    try:
        state = _state_svc.compute(user.id)
    except Exception as exc:
        logger.error(
            '[VentureState] state refresh after sync failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({
            'success': False,
            'error': 'state_refresh_failed',
            'sync_results': sync_results,
        }), 207

    return jsonify({
        'success': not has_phase_error,
        'sync_results': sync_results,
        'venture_state': state,
    }), 200 if not has_phase_error else 207


@venture_state_bp.route('/venture/state/actions', methods=['GET'])
@limiter.limit('300 per hour')
def get_state_derived_actions():
    """
    T6: Returns a prioritized list of actions derived from the canonical state.
    This is the single source of truth for what the founder should do next.

    Unlike /api/v1/actions/pending (UserAction state machine, for executed actions),
    this endpoint derives actions LIVE from venture state — no DB persistence needed.

    Response:
    {
      "actions": [
        {
          "id": "regenerate-phase_3-deliverable",
          "type": "REPAIR_DELIVERABLE",
          "priority": "HIGH",
          "phase_id": "market_research",
          "phase_order": 3,
          "title": "Regenerate Market Report",
          "description": "...",
          "url": "/venture-profile#phase_3",
          "reason": "Deliverable is STALE because ..."
        }
      ],
      "count": 1,
      "derived_from_state_version": "a1b2c3d4"
    }
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    try:
        state = _state_svc.get_or_compute(user.id)
        actions = _derive_actions_from_state(state)
        return jsonify({
            'actions': actions,
            'count': len(actions),
            'derived_from_state_version': state.get('source_version', {}).get('inputs_hash'),
        }), 200
    except Exception as exc:
        logger.error(
            '[VentureState] state/actions failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'Failed to derive actions from state'}), 500


def _derive_actions_from_state(state: dict) -> list:
    """
    T6: Pure function — derives action items from canonical venture state.
    Priority: CRITICAL (hard blockers) > HIGH (stale/repair) > MEDIUM (progress) > LOW (improve).
    """
    actions = []
    phase_gates = state.get('phase_gates', {})
    deliverables = state.get('deliverables', {})
    blockers = state.get('blockers', [])
    stale_evidence = state.get('stale_evidence', [])
    missing_evidence = state.get('missing_evidence', [])
    next_action = state.get('next_required_action', {}) or {}
    phase_summary = state.get('phase_summary', {})

    _PHASE_LABELS = {
        'self_discovery': (1, 'Readiness Profile'),
        'idea_discovery': (2, 'Idea & Market Fit'),
        'market_research': (3, 'Market Validity'),
        'business_pillars': (4, 'Business Pillars'),
        'product_concept_testing': (5, 'Product Testing'),
        'business_development': (6, 'Business Development'),
        'business_prototype_testing': (7, 'Prototype Testing'),
    }

    # 1. CRITICAL — hard blockers
    for b in blockers:
        if b.get('type') == 'HARD_BLOCK':
            actions.append({
                'id': f"hard-block-{b.get('dimension', 'unknown')}",
                'type': 'RESOLVE_BLOCKER',
                'priority': 'CRITICAL',
                'phase_id': None,
                'phase_order': None,
                'title': f"Resolve blocker: {b.get('dimension', 'unknown').replace('_', ' ').title()}",
                'description': b.get('message', ''),
                'url': b.get('url') or '/evidence-ledger',
                'reason': b.get('unlock_condition', ''),
            })

    # 2. HIGH — stale deliverables needing regeneration
    for dk, dv in deliverables.items():
        if dv.get('effective_status') == 'STALE' or (dv.get('exists') and dv.get('stale_reasons')):
            phase_num = int(dk.split('_')[-1]) if '_' in dk else 0
            gate_id = _phase_key_to_gate_id(dk)
            _, label = _PHASE_LABELS.get(gate_id, (phase_num, f'Phase {phase_num}'))
            for reason in (dv.get('stale_reasons') or ['Deliverable may be outdated.']):
                actions.append({
                    'id': f"repair-{dk}",
                    'type': 'REPAIR_DELIVERABLE',
                    'priority': 'HIGH',
                    'phase_id': gate_id,
                    'phase_order': phase_num,
                    'title': f'Regenerate {label} Report',
                    'description': reason,
                    'url': f'/venture-profile#{dk}',
                    'reason': reason,
                    'related_deliverable': dk,
                })
                break  # one action per deliverable

    # 3. HIGH — phases in DRAFT_COMPLETE needing validation evidence
    draft_count = phase_summary.get('draft_complete_count', 0)
    if draft_count > 0:
        for pid, gate in phase_gates.items():
            if gate.get('status') == 'DRAFT_COMPLETE':
                order, label = _PHASE_LABELS.get(pid, (gate.get('order', 0), pid))
                missing = gate.get('missing_for_validation', [])
                actions.append({
                    'id': f"validate-{pid}",
                    'type': 'VALIDATE_PHASE',
                    'priority': 'HIGH',
                    'phase_id': pid,
                    'phase_order': order,
                    'title': f'Validate Phase {order}: {label}',
                    'description': (
                        f"Phase {order} is in DRAFT state. "
                        + (f"Missing: {', '.join(missing)}" if missing else
                           'Add direct evidence to fully validate this phase.')
                    ),
                    'url': f'/evidence-ledger',
                    'reason': 'Phase has answers but lacks validation evidence.',
                })

    # 4. MEDIUM — stale evidence needing refresh
    if stale_evidence:
        actions.append({
            'id': 'refresh-stale-evidence',
            'type': 'REFRESH_EVIDENCE',
            'priority': 'MEDIUM',
            'phase_id': None,
            'phase_order': None,
            'title': f'Refresh {len(stale_evidence)} stale evidence item(s)',
            'description': 'Some evidence items have passed their freshness deadline and may no longer reflect current market reality.',
            'url': '/evidence-ledger?filter=stale',
            'reason': 'Stale evidence weakens validation scores.',
        })

    # 5. MEDIUM — missing required evidence
    if missing_evidence:
        for miss in missing_evidence[:3]:  # max 3 per-phase actions
            phase_num = miss.get('phase')
            gate_id = _phase_order_to_gate_id(phase_num)
            _, label = _PHASE_LABELS.get(gate_id, (phase_num, f'Phase {phase_num}'))
            needs_direct = (miss.get('required_direct', 0) > miss.get('current_direct_count', 0))
            actions.append({
                'id': f"add-evidence-phase-{phase_num}",
                'type': 'ADD_DIRECT_EVIDENCE' if needs_direct else 'ADD_EVIDENCE',
                'priority': 'MEDIUM',
                'phase_id': gate_id,
                'phase_order': phase_num,
                'title': f'Add evidence for Phase {phase_num}: {label}',
                'description': miss.get('message', 'Direct evidence needed to validate this phase.'),
                'url': '/evidence-ledger',
                'reason': 'Phase cannot be validated without direct evidence.',
                'related_evidence': 'DIRECT' if needs_direct else 'ANY',
            })

    # 6. LOW — backend's computed next action (general guidance)
    if next_action and next_action.get('message'):
        # Only add if not already covered above
        existing_types = {a['type'] for a in actions}
        na_type = next_action.get('type', 'CONTINUE_PHASE')
        if na_type not in existing_types:
            actions.append({
                'id': f"next-{na_type.lower()}",
                'type': na_type,
                'priority': 'LOW',
                'phase_id': None,
                'phase_order': next_action.get('phase'),
                'title': next_action.get('message', 'Continue your venture journey'),
                'description': '',
                'url': next_action.get('url', '/assessment'),
                'reason': 'Recommended next step from venture state engine.',
            })

    # Deduplicate by id
    seen = set()
    unique = []
    for a in actions:
        if a['id'] not in seen:
            seen.add(a['id'])
            unique.append(a)

    # Sort: CRITICAL > HIGH > MEDIUM > LOW
    _order = {'CRITICAL': 0, 'HIGH': 1, 'MEDIUM': 2, 'LOW': 3}
    unique.sort(key=lambda a: _order.get(a['priority'], 99))

    # T4: enrich every action with canonical source metadata
    _state_hash = (state.get('source_version') or {}).get('inputs_hash', '')
    for action in unique:
        action['source'] = 'venture_state'
        action['derived_from_state_version'] = _state_hash
        # related_* fields — use phase_id already set per action type
        action.setdefault('related_phase', action.get('phase_id'))
        action.setdefault('related_deliverable', None)
        action.setdefault('related_evidence', None)

    return unique


def _phase_key_to_gate_id(phase_key: str) -> str:
    _MAP = {
        'phase_1': 'self_discovery',
        'phase_2': 'idea_discovery',
        'phase_3': 'market_research',
        'phase_4': 'business_pillars',
        'phase_5': 'product_concept_testing',
        'phase_6': 'business_development',
        'phase_7': 'business_prototype_testing',
    }
    return _MAP.get(phase_key, phase_key)


def _phase_order_to_gate_id(order) -> str:
    _MAP = {
        1: 'self_discovery', 2: 'idea_discovery', 3: 'market_research',
        4: 'business_pillars', 5: 'product_concept_testing',
        6: 'business_development', 7: 'business_prototype_testing',
    }
    return _MAP.get(order, f'phase_{order}')
