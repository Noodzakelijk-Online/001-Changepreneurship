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

from flask import Blueprint, jsonify, request

from src.services.venture_state_service import VentureStateService
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter
from src.utils.public_error import public_error_message

logger = logging.getLogger(__name__)

_VENTURE_TREE_CONTEXT_ERRORS = frozenset({
    'Payload must be a JSON object.',
    'business_types must be a list of valid identifiers.',
    'node_pulses must be an object keyed by node_id.',
    'step_checks must be an object keyed by checklist item ID.',
    'Operational notes cannot store medical, religious, political, biometric, or other GDPR Art. 9 sensitive disclosures.',
})

_STEP0_FOUNDER_FIT_ERRORS = frozenset({
    'Payload must be a JSON object.',
    'answers object is required.',
    'Operational notes cannot store medical, religious, political, biometric, or other GDPR Art. 9 sensitive disclosures.',
})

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
        if b.get('type') == 'HARD_BLOCK' or (b.get('level') or 0) >= 4:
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
                missing = gate.get('validation_missing') or gate.get('missing_for_validation') or []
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


# ---------------------------------------------------------------------------
# GET /api/v1/journey/context  &  GET /api/v1/journey/prefill/<phase_id>
# ---------------------------------------------------------------------------

@venture_state_bp.route('/journey/context', methods=['GET'])
@limiter.limit('120 per hour')
def get_journey_context():
    """Return canonical Onboarding + Phases 1-7 dependency graph and context."""
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    from src.services.journey_dependency_graph_service import JourneyDependencyGraphService
    payload = JourneyDependencyGraphService().build_user_context(user.id)
    return jsonify(payload), 200


@venture_state_bp.route('/journey/prefill/<string:phase_id>', methods=['GET'])
@limiter.limit('120 per hour')
def get_journey_prefill(phase_id: str):
    """Return targeted upstream links, prefill drafts, and checks for one phase."""
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    from src.services.journey_dependency_graph_service import (
        CANONICAL_PHASE_IDS,
        JourneyDependencyGraphService,
    )
    if phase_id not in CANONICAL_PHASE_IDS:
        return jsonify({'error': f'Unsupported phase_id: {phase_id}'}), 400

    payload = JourneyDependencyGraphService().build_phase_links(user.id, phase_id)
    return jsonify(payload), 200


@venture_state_bp.route('/venture/tree', methods=['GET'])
@limiter.limit('120 per hour')
def get_venture_tree():
    """Return the unified Dual-Axis Founder + Business Master Tree and active playbooks."""
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    venture_id = request.args.get('venture_id', type=int)
    from src.services.venture_tree_engine import VentureTreeEngine

    payload = VentureTreeEngine().evaluate(user.id, venture_id=venture_id)
    return jsonify(payload), 200


@venture_state_bp.route('/venture/tree/profile-context', methods=['POST'])
@limiter.limit('60 per hour')
def save_venture_tree_profile_context():
    """Persist entry route, business types, and GDPR-safe operational node pulses."""
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'success': False, 'error': 'JSON object payload required'}), 400
    venture_id = data.get('venture_id')
    if venture_id is not None:
        if isinstance(venture_id, bool):
            return jsonify({'error': 'Invalid venture_id'}), 400
        try:
            venture_id = int(venture_id)
        except (TypeError, ValueError):
            return jsonify({'error': 'Invalid venture_id'}), 400

    from src.services.venture_tree_engine import VentureTreeEngine

    try:
        payload = VentureTreeEngine().save_profile_context(
            user.id, data, venture_id=venture_id
        )
        return jsonify(payload), 200
    except ValueError as exc:
        return jsonify({
            'error': public_error_message(
                exc,
                _VENTURE_TREE_CONTEXT_ERRORS,
                'Invalid profile context payload',
            )
        }), 400


@venture_state_bp.route('/venture/playbook/<string:node_id>', methods=['GET'])
@limiter.limit('120 per hour')
def get_venture_node_playbook(node_id: str):
    """Return full EFMD + Entrepreneur.com playbook, formulas, checklists, and links for a node."""
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    from src.data.venture_tree_schema import find_node
    from src.data.venture_playbook_kb import KNOWLEDGE_SOURCES, get_node_playbook

    node = find_node(node_id)
    if node is None:
        return jsonify({'error': f'Unknown venture tree node: {node_id}'}), 404

    playbook = get_node_playbook(node_id)
    return jsonify({
        'node': node,
        'playbook': playbook,
        'sources_catalog': KNOWLEDGE_SOURCES,
    }), 200


@venture_state_bp.route('/venture/blueprint/steps', methods=['GET'])
@limiter.limit('120 per hour')
def get_online_blueprint_steps():
    """Return the 10-step modernized Online Business Launch Blueprint & live progress."""
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    venture_id = request.args.get('venture_id', type=int)
    from src.services.venture_tree_engine import VentureTreeEngine

    payload = VentureTreeEngine().evaluate(user.id, venture_id=venture_id)
    online_warnings = [
        w for w in (payload.get('active_failure_warnings') or [])
        if str(w.get('id', '')).startswith('FP_ONLINE_')
    ]
    return jsonify({
        'online_launch_blueprint': payload.get('online_launch_blueprint', {}),
        'profile_context': payload.get('profile_context', {}),
        'active_online_warnings': online_warnings,
    }), 200


@venture_state_bp.route('/venture/blueprint/chapters', methods=['GET'])
@limiter.limit('120 per hour')
def get_online_blueprint_chapters():
    """Return the complete 19-chapter / 6-part Online Business Encyclopedia index."""
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    from src.data.online_business_chapters_kb import (
        ONLINE_BOOK_PARTS,
        ONLINE_CHAPTER_MODULES,
        get_book_encyclopedia_stats,
    )

    chapters_index = [
        {
            'id': ch['id'],
            'chapter_number': ch['chapter_number'],
            'part_id': ch['part_id'],
            'title_nl': ch['title_nl'],
            'title_en': ch['title_en'],
            'summary_nl': ch['summary_nl'],
            'summary_en': ch['summary_en'],
            'linked_steps': list(ch['linked_steps']),
            'linked_tree_nodes': list(ch['linked_tree_nodes']),
            'rules_count': len(ch['operational_rules_en']),
            'matrices_count': len(ch['decision_matrices']),
            'procedures_count': len(ch['step_by_step_procedures']),
            'sections_count': len(ch['section_coverage_en']),
            'formulas_count': len(ch['formulas_and_benchmarks']),
            'cases_count': len(ch['case_lessons']),
            'warnings_count': len(ch['warnings_en']),
        }
        for ch in ONLINE_CHAPTER_MODULES
    ]
    return jsonify({
        'book_parts': list(ONLINE_BOOK_PARTS),
        'chapters_index': chapters_index,
        'encyclopedia_stats': get_book_encyclopedia_stats(),
    }), 200


@venture_state_bp.route('/venture/blueprint/chapters/<string:chapter_ref>', methods=['GET'])
@limiter.limit('120 per hour')
def get_online_blueprint_chapter_detail(chapter_ref: str):
    """Return full rules, decision matrices, formulas, cases & warnings for one chapter."""
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    from src.data.online_business_blueprint import get_online_blueprint_step
    from src.data.online_business_chapters_kb import get_chapter_module, get_part_for_chapter

    chapter = get_chapter_module(chapter_ref)
    if chapter is None:
        return jsonify({'error': f'Unknown online business blueprint chapter: {chapter_ref}'}), 404

    part = get_part_for_chapter(chapter['part_id'])
    linked_steps_detail = []
    for sid in chapter['linked_steps']:
        step_obj = get_online_blueprint_step(sid)
        if step_obj:
            linked_steps_detail.append({
                'id': step_obj['id'],
                'step_number': step_obj['step_number'],
                'title_nl': step_obj['title_nl'],
                'title_en': step_obj['title_en'],
            })

    return jsonify({
        'chapter': chapter,
        'part': part,
        'linked_steps_detail': linked_steps_detail,
    }), 200


@venture_state_bp.route('/knowledge-graph/context', methods=['GET'])
@limiter.limit('120 per hour')
def get_knowledge_graph_context():
    """Return full Canonical Knowledge & Propagation Graph (CKPG v3.0)."""
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    venture_id = request.args.get('venture_id', type=int)
    from src.services.knowledge_graph_engine import KnowledgeGraphEngine
    payload = KnowledgeGraphEngine().evaluate_graph(user.id, venture_id=venture_id)
    return jsonify(payload), 200


@venture_state_bp.route('/knowledge-graph/node/<path:node_id>', methods=['GET'])
@limiter.limit('120 per hour')
def get_knowledge_graph_node(node_id: str):
    """Return focused upstream/downstream/formula/knowledge packet for one node or fact."""
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    venture_id = request.args.get('venture_id', type=int)
    from src.services.knowledge_graph_engine import KnowledgeGraphEngine
    packet = KnowledgeGraphEngine().get_node_context_packet(user.id, node_id, venture_id=venture_id)
    if packet is None:
        return jsonify({'error': f'Unknown knowledge graph node or fact: {node_id}'}), 404
    return jsonify(packet), 200


@venture_state_bp.route('/knowledge-graph/impact-preview', methods=['POST'])
@limiter.limit('120 per hour')
def preview_knowledge_graph_impact():
    """Simulate hop-1 and hop-2+ downstream propagation before modifying Question X."""
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'success': False, 'error': 'JSON object payload required'}), 400
    source_node_id = str(data.get('source_node_id') or '').strip()
    if not source_node_id:
        return jsonify({'error': 'source_node_id is required'}), 400

    raw_vid = data.get('venture_id')
    venture_id = raw_vid if isinstance(raw_vid, int) and not isinstance(raw_vid, bool) else None
    from src.services.knowledge_graph_engine import KnowledgeGraphEngine
    preview = KnowledgeGraphEngine().preview_change_impact(
        user_id=user.id,
        source_node_id=source_node_id,
        proposed_value=data.get('proposed_value'),
        venture_id=venture_id,
    )
    return jsonify(preview), 200


@venture_state_bp.route('/knowledge-graph/acknowledge-stale', methods=['POST'])
@limiter.limit('120 per hour')
def acknowledge_knowledge_graph_stale():
    """Acknowledge a downstream stale drift alert after review (updates watermark cleanly)."""
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'success': False, 'error': 'JSON object payload required'}), 400
    node_id = str(data.get('node_id') or '').strip()
    if not node_id:
        return jsonify({'error': 'node_id is required'}), 400

    raw_vid = data.get('venture_id')
    venture_id = raw_vid if isinstance(raw_vid, int) and not isinstance(raw_vid, bool) else None
    from src.services.knowledge_graph_engine import KnowledgeGraphEngine
    result = KnowledgeGraphEngine().acknowledge_stale(
        user_id=user.id,
        node_id=node_id,
        venture_id=venture_id,
    )
    return jsonify(result), 200


@venture_state_bp.route('/assessment/answer-coach', methods=['POST'])
@limiter.limit('120 per hour')
def coach_assessment_answer():
    """Active clarity diagnostic, micro-clarifiers, and grounded draft suggestions."""
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'success': False, 'error': 'JSON object payload required'}), 400

    from src.services.answer_coach_service import answer_coach_service
    payload = answer_coach_service.coach_answer(
        user.id,
        phase_id=str(data.get('phase_id') or 'self_discovery'),
        question_id=str(data.get('question_id') or ''),
        question_text=str(data.get('question_text') or ''),
        draft_text=str(data.get('draft_text') or ''),
        locale=str(data.get('locale') or 'en'),
        mode=str(data.get('mode') or 'analyze'),
        clarifier_answers=data.get('clarifier_answers') if isinstance(data.get('clarifier_answers'), dict) else None,
    )
    return jsonify(payload), 200


@venture_state_bp.route('/step0/founder-fit', methods=['GET'])
@limiter.limit('120 per hour')
def get_step0_founder_fit():
    """Return Step 0 Entrepreneurial Readiness state honestly (unassessed if incomplete)."""
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    venture_id = request.args.get('venture_id', type=int)
    from src.services.step0_founder_fit_service import step0_founder_fit_service
    return jsonify(step0_founder_fit_service.get_founder_fit(user.id, venture_id=venture_id)), 200


@venture_state_bp.route('/step0/founder-fit', methods=['POST'])
@limiter.limit('60 per hour')
def save_step0_founder_fit():
    """Validate and save Step 0 Entrepreneurial Readiness check."""
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'JSON body is required'}), 400

    raw_vid = data.get('venture_id')
    venture_id = raw_vid if isinstance(raw_vid, int) and not isinstance(raw_vid, bool) else None
    from src.services.step0_founder_fit_service import step0_founder_fit_service
    try:
        saved = step0_founder_fit_service.save_founder_fit(user.id, data, venture_id=venture_id)
    except ValueError as exc:
        return jsonify({
            'error': public_error_message(
                exc,
                _STEP0_FOUNDER_FIT_ERRORS,
                'Invalid Step 0 founder fit payload',
            )
        }), 400
    return jsonify(saved), 200
