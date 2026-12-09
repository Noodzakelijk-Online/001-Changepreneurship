"""
VentureStateService — Sprint E2
================================
Single source of truth for the complete venture state.

This service replaces all scattered state computations:
  - progress_dashboard_service._get_phase_statuses()   → phase_gates
  - path_decision_engine.evaluate_routing()             → routing_decision, blockers
  - multiple local-state decisions in the frontend      → eliminated

GET /api/v1/venture/state reads from this service.
POST /api/v1/venture/state/refresh force-recomputes and caches.

Architecture:
  compute(user_id) → VentureStateSnapshot (DB cache) → returned as dict

Dependencies (read-only; persistence is limited to the cache and derived
cross-phase invalidation audit events):
  Assessment, AssessmentResponse, VentureRecord,
  FounderReadinessProfile, MarketValidityReport, BusinessPillarsBlueprint,
  ConceptTestResult, VentureEnvironment, PrototypeTestResult,
  UserAction, BlockerEvent
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from src.models.assessment import (
    db,
    Assessment,
    AssessmentResponse,
    lock_user_rows_for_update,
)
from src.models.user_action import UserAction, BlockerEvent
from src.services.venture_priority_order import priority_for_dimension
from src.models.venture_record import VentureRecord, EVIDENCE_STRENGTH_ORDER
from src.models.ecosystem import (
    EvidenceLedgerEntry,
    PhaseInvalidationLog,
    VentureStateSnapshot,
)
logger = logging.getLogger(__name__)

POST_JOURNEY_FALLBACK_LINK = {'url': '/post-journey'}

# ---------------------------------------------------------------------------
# Phase definitions (mirrors progress_dashboard_service)
# ---------------------------------------------------------------------------
PHASES = [
    {'id': 'self_discovery',             'order': 1, 'name': 'Self Discovery Assessment'},
    {'id': 'idea_discovery',             'order': 2, 'name': 'Idea Discovery Assessment'},
    {'id': 'market_research',            'order': 3, 'name': 'Market Research'},
    {'id': 'business_pillars',           'order': 4, 'name': 'Business Pillars Planning'},
    {'id': 'product_concept_testing',    'order': 5, 'name': 'Product Concept Testing'},
    {'id': 'business_development',       'order': 6, 'name': 'Business Development'},
    {'id': 'business_prototype_testing', 'order': 7, 'name': 'Business Prototype Testing'},
]
PHASE_IDS = [p['id'] for p in PHASES]

# Evidence strength constants (index = numeric weight)
STRENGTH_DIRECT_IDX = EVIDENCE_STRENGTH_ORDER.index('DIRECT')      # 5
STRENGTH_BEHAVIORAL_IDX = EVIDENCE_STRENGTH_ORDER.index('BEHAVIORAL')  # 6

# Minimum evidence strength index required to unlock Phase 4
# CEO rule: Phase 4 requires ≥1 DIRECT or BEHAVIORAL evidence from Phase 3
PHASE4_MIN_EVIDENCE_STRENGTH = STRENGTH_DIRECT_IDX


class VentureStateService:
    """
    Computes and caches the complete venture state for a user.

    Usage:
        svc = VentureStateService()
        state = svc.get_or_compute(user_id)     # returns cached snapshot if fresh
        state = svc.compute(user_id)             # always recomputes + caches
    """

    # Cache TTL in seconds. State is refreshed automatically on form submits;
    # this TTL is only for stale-read protection on pure GET requests.
    CACHE_TTL_SECONDS = 300  # 5 minutes

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get_or_compute(self, user_id: int) -> Dict[str, Any]:
        """Return cached snapshot if fresh enough, otherwise recompute."""
        snapshot = VentureStateSnapshot.query.filter_by(user_id=user_id).first()
        if snapshot and self._is_fresh(snapshot):
            state = snapshot.snapshot_data or {}
            state['_cache_hit'] = True
            return state
        return self.compute(user_id)

    def compute(self, user_id: int) -> Dict[str, Any]:
        """
        Full recompute of venture state. Writes to VentureStateSnapshot.
        Called:
          - on GET /api/v1/venture/state (if cache miss)
          - on POST /api/v1/venture/state/refresh (always)
          - after every phase submit (via route hooks)
          - after every evidence add (via route hooks)
        """
        try:
            # Refreshes are derived from mutable owner state. Serialize the
            # build and snapshot write on the stable owner row so a slower
            # refresh cannot overwrite a newer submission's state.
            lock_user_rows_for_update({user_id})
            state = self._build_state(user_id)
            self._persist_snapshot(user_id, state)
            state['_cache_hit'] = False
            return state
        except Exception as exc:
            logger.error(
                '[VentureState] compute failed user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            return self._empty_state(user_id)

    def compute_phase_gates_for_authorization(
        self,
        user_id: int,
    ) -> Dict[str, Any]:
        """Compute current gates without syncing artifacts or committing.

        Write authorization calls this while holding the user's owner-row lock.
        Keeping the read in the caller's transaction makes the gate verdict and
        the subsequent owner mutation one serializable critical section.
        """
        try:
            phase_gates, _venture_id = self._compute_phase_gates(
                user_id,
                sync_canonical_artifacts=False,
                raise_on_evaluator_error=True,
                enforce_current_blocks=True,
                validate_evaluator_contract=True,
            )
            return {'phase_gates': phase_gates}
        except Exception as exc:
            logger.error(
                '[VentureState] authorization gate computation failed '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            return {
                'phase_gates': {},
                '_error': 'Authorization gate computation failed',
            }

    # ------------------------------------------------------------------
    # Internal: state assembly
    # ------------------------------------------------------------------

    def _build_state(self, user_id: int) -> Dict[str, Any]:
        # Phase statuses
        phase_gates, venture_id = self._compute_phase_gates(user_id)

        # Current phase
        current_phase_num, current_phase_id = self._determine_current_phase(phase_gates)

        # Active blockers (from BlockerEvent table)
        blockers = self._get_blockers(user_id)

        # Evidence summary
        evidence_summary = self._get_evidence_summary(user_id, venture_id)

        # P7-1/QF: Founder Operating Matrix is part of canonical Venture State.
        # Downstream APIs must read this object from Venture State, not recompute
        # a competing founder truth.
        founder_matrix = self._compute_founder_matrix(user_id)

        # Stale evidence items
        stale_evidence = self._get_stale_evidence(user_id, venture_id)

        # Deliverable statuses
        deliverables = self._get_deliverable_statuses(user_id, venture_id)

        # Venture mode
        venture_mode = self._determine_venture_mode(phase_gates, blockers, user_id, venture_id)

        # M1-4 / M1-3: Deterministic live math & contradiction reality checks (0 credits)
        reality_checks = self._compute_reality_checks(user_id, venture_id)

        # Next required action
        next_action = self._compute_next_action(
            user_id, phase_gates, blockers, evidence_summary, current_phase_num,
            reality_checks=reality_checks,
        )
        next_action = self._apply_founder_matrix_to_next_action(next_action, founder_matrix)

        # Routing decision (from PathDecisionEngine where available)
        routing_decision = self._get_routing_decision(user_id, phase_gates, blockers)

        # Venture summary
        venture_summary = self._get_venture_summary(user_id)

        # User type
        user_type = self._get_user_type(user_id)

        # Missing evidence per phase (Sprint E3: use EvidenceAnalysisService)
        try:
            from src.services.evidence_analysis_service import EvidenceAnalysisService
            missing_evidence = EvidenceAnalysisService().get_missing_per_phase(user_id)
        except Exception:
            missing_evidence = self._compute_missing_evidence(user_id, venture_id, phase_gates)

        # T3-fix: populate evidence_summary.missing_required from computed gaps.
        # Shape: {phase, phase_id, required, current_count, reason, action_type}
        _PHASE_ORDER_TO_ID = {
            p['order']: p['id'] for p in PHASES
        }
        evidence_summary['missing_required'] = [
            {
                'phase': m.get('phase'),
                'phase_id': m.get('phase_id') or _PHASE_ORDER_TO_ID.get(m.get('phase'), f"phase_{m.get('phase')}"),
                'required': (
                    f"min_direct={m.get('required_direct', 0)} min_any={m.get('required_any', m.get('required', 0))}"
                ),
                'current_count': m.get('current_evidence_count', m.get('current_count', 0)),
                'direct_count': m.get('current_direct_count', 0),
                'gap_any': m.get('any_gap', 0),
                'gap_direct': m.get('direct_gap', 0),
                'reason': m.get('phase_label', m.get('message', f"Phase {m.get('phase')} gap")),
                'action_type': 'ADD_DIRECT_EVIDENCE' if (m.get('required_direct', 0) > m.get('current_direct_count', 0)) else 'ADD_EVIDENCE',
                'block_level': m.get('block_level', 'SOFT'),
            }
            for m in (missing_evidence or [])
        ]

        # T2: ONLY VALIDATED_COMPLETE counts as truly completed.
        # DRAFT_COMPLETE = form done but evidence/validation missing — separate field.
        validated_complete_phases = [
            p['order'] for p in PHASES
            if phase_gates.get(p['id'], {}).get('status') == 'VALIDATED_COMPLETE'
        ]
        draft_complete_phases = [
            p['order'] for p in PHASES
            if phase_gates.get(p['id'], {}).get('status') == 'DRAFT_COMPLETE'
        ]
        blocked_phases = [
            p['order'] for p in PHASES
            if phase_gates.get(p['id'], {}).get('status') == 'BLOCKED'
        ]
        stale_phases = [
            p['order'] for p in PHASES
            if phase_gates.get(p['id'], {}).get('status') == 'STALE'
        ]

        # T3: phase_summary — unambiguous counts for frontend
        phase_summary = {
            'total': len(PHASES),
            'validated_complete_count': len(validated_complete_phases),
            'draft_complete_count': len(draft_complete_phases),
            'blocked_count': len(blocked_phases),
            'stale_count': len(stale_phases),
            'in_progress_count': sum(
                1 for p in PHASES
                if phase_gates.get(p['id'], {}).get('status') == 'IN_PROGRESS'
            ),
            'not_started_count': sum(
                1 for p in PHASES
                if phase_gates.get(p['id'], {}).get('status') == 'NOT_STARTED'
            ),
            'current_phase': current_phase_num,
            'current_phase_id': current_phase_id,
            'next_recommended_phase': self._next_recommended_phase(phase_gates, user_id=user_id),
        }

        # T3: source_version — lets frontend know what state snapshot it is rendering
        import hashlib, json as _json
        _state_hash_data = _json.dumps({
            'user_id': user_id,
            'validated_phases': validated_complete_phases,
            'draft_phases': draft_complete_phases,
            'evidence_total': evidence_summary.get('total', 0),
            'reality_blocking': reality_checks.get('blocking_count', 0),
            'computed_at': datetime.utcnow().strftime('%Y-%m-%dT%H:%M'),
        }, sort_keys=True)
        source_version = {
            'computed_at': datetime.utcnow().isoformat(),
            'schema_version': 'v3-canonical',
            'inputs_hash': hashlib.sha256(_state_hash_data.encode()).hexdigest()[:16],
        }

        # T7: Enrich deliverables with stale_reasons and state version
        enriched_deliverables = self._enrich_deliverables(
            deliverables, phase_gates, evidence_summary, source_version, user_id,
            reality_checks=reality_checks,
        )

        not_ready_for = self._compute_not_ready_for(
            phase_gates=phase_gates,
            validated_complete_phases=validated_complete_phases,
            evidence_summary=evidence_summary,
            current_phase_num=current_phase_num,
            founder_matrix=founder_matrix,
            reality_checks=reality_checks,
        )

        return {
            'user_id': user_id,
            'venture_id': venture_id,
            'current_phase': current_phase_num,
            'current_phase_num': current_phase_num,
            'current_phase_id': current_phase_id,
            'venture_mode': venture_mode,
            'user_type': user_type,
            'founder_matrix': founder_matrix,  # P7-1
            'founder_matrix_source': 'venture_state',
            'reality_checks': reality_checks,
            # T2: canonical split — never ambiguous
            'validated_complete_phases': validated_complete_phases,
            'draft_complete_phases': draft_complete_phases,
            # Legacy compat: completed_phases now means ONLY validated (T2 fix)
            'completed_phases': validated_complete_phases,
            'validated_complete_count': len(validated_complete_phases),
            'draft_complete_count': len(draft_complete_phases),
            'phase_summary': phase_summary,    # T3
            'phase_gates': phase_gates,
            'deliverables': enriched_deliverables,  # T7
            'blockers': blockers,
            'stale_evidence': stale_evidence,
            'missing_evidence': missing_evidence,
            'evidence_summary': evidence_summary,
            'next_required_action': next_action,
            # S1-2: canonical alias — all pages must read from this key
            'next_responsible_action': next_action,
            'not_ready_for': not_ready_for,
            'routing_decision': routing_decision,
            'venture_summary': venture_summary,
            'source_version': source_version,  # T3
            'computed_at': datetime.utcnow().isoformat(),
        }

    # ------------------------------------------------------------------
    # Phase gates
    # ------------------------------------------------------------------

    def _compute_phase_gates(
        self,
        user_id: int,
        *,
        sync_canonical_artifacts: bool = True,
        raise_on_evaluator_error: bool = False,
        enforce_current_blocks: bool = False,
        validate_evaluator_contract: bool = False,
    ) -> Tuple[Dict[str, Any], Optional[int]]:
        """
        Returns (phase_gates_dict, active_venture_id).

        phase_gates = {
          'self_discovery': {
            'order': 1,
            'name': '...',
            'status': 'VALIDATED_COMPLETE',
            'locked': False,
            'lock_reason': None,
            'unlock_conditions': [],
            'progress_percentage': 100.0,
            'assessment_id': 12,
            'completed_at': '...',
          },
          ...
        }
        """
        # Self-heal legacy assessment completions before gate evaluation.
        # Older frontend flows could mark Phase 1 as 100% complete without
        # creating the canonical FounderReadinessProfile. Without this sync,
        # Phase 1 remains DRAFT_COMPLETE and Phase 2 stays locked forever.
        if sync_canonical_artifacts:
            try:
                from src.services.assessment_to_canonical_artifact_sync import (
                    AssessmentToCanonicalArtifactSyncService,
                )
                AssessmentToCanonicalArtifactSyncService().sync_all(user_id)
            except Exception:
                logger.warning(
                    '[VentureState] canonical artifact sync failed before '
                    'gate evaluation'
                )

        assessments = Assessment.query.filter_by(user_id=user_id).all()
        assessment_map = {a.phase_id: a for a in assessments}

        venture = (
            VentureRecord.query
            .filter_by(user_id=user_id, is_active=True)
            .order_by(VentureRecord.version.desc())
            .first()
        )
        venture_id = venture.id if venture else None

        # S1: evidence-based gate verdicts for all phases 1-7.
        try:
            from src.services.phase_gate_evaluator import PhaseGateEvaluator
            gate_verdicts = PhaseGateEvaluator().evaluate_all(user_id, venture_id)
        except Exception:
            logger.warning('[VentureState] PhaseGateEvaluator failed, using empty verdicts')
            if raise_on_evaluator_error:
                raise
            gate_verdicts = {}

        if validate_evaluator_contract:
            if not isinstance(gate_verdicts, dict):
                raise ValueError('Gate evaluator returned a non-object result')
            for phase_order in range(1, 8):
                if phase_order not in gate_verdicts:
                    raise ValueError(
                        f'Gate evaluator omitted phase {phase_order}'
                    )
                phase_verdict = gate_verdicts[phase_order]
                if not isinstance(phase_verdict, dict):
                    raise ValueError(
                        f'Gate evaluator returned an invalid phase '
                        f'{phase_order} verdict'
                    )
                if type(phase_verdict.get('blocked')) is not bool:
                    raise ValueError(
                        f'Gate evaluator returned invalid blocked state for '
                        f'phase {phase_order}'
                    )
                if (
                    'validated' not in phase_verdict
                    or (
                        phase_verdict['validated'] is not None
                        and type(phase_verdict['validated']) is not bool
                    )
                ):
                    raise ValueError(
                        f'Gate evaluator returned invalid validated state for '
                        f'phase {phase_order}'
                    )
                if (
                    'evaluation_error' in phase_verdict
                    and type(phase_verdict['evaluation_error']) is not bool
                ):
                    raise ValueError(
                        f'Gate evaluator returned invalid evaluation error '
                        f'state for phase {phase_order}'
                    )

        gates: Dict[str, Any] = {}
        prev_completed = True  # Phase 1 is always unlocked

        for phase in PHASES:
            pid = phase['id']
            order = phase['order']
            assessment = assessment_map.get(pid)
            verdict = gate_verdicts.get(order, {})

            # --- Sequential prerequisite lock ---
            locked = not prev_completed
            lock_reason: Optional[str] = None
            unlock_conditions: List[str] = []

            if locked:
                prev_phase = PHASES[order - 2] if order >= 2 else None
                lock_reason = (
                    f"Complete {prev_phase['name']} first"
                    if prev_phase else 'Prerequisite not met'
                )
                unlock_conditions = [lock_reason]

            # --- Evidence/deliverable hard block (override sequential for phases with a verdict) ---
            # Guard: never retroactively lock a phase the user has already completed.
            form_complete = (
                assessment is not None
                and (assessment.is_completed or (assessment.progress_percentage or 0) >= 100)
            )

            # P0-5: Gate evaluation error forces BLOCKED — must override form_complete.
            # A system error must never silently become DRAFT_COMPLETE or VALIDATED_COMPLETE.
            if verdict.get('evaluation_error') and not locked:
                locked = True
                lock_reason = verdict.get('reason') or 'Gate could not be evaluated safely'
                unlock_conditions = verdict.get('unlock_conditions', [
                    'Gate evaluation error — contact support or retry'
                ])

            elif (
                verdict.get('blocked')
                and not locked
                and (enforce_current_blocks or not form_complete)
            ):
                locked = True
                lock_reason = verdict.get('reason')
                unlock_conditions = verdict.get('unlock_conditions', [])

            # --- Status resolution ---
            if locked:
                status = 'BLOCKED'
                compat_status = 'LOCKED'
                progress = 0.0
                completed_at = None
            elif assessment is None:
                status = 'NOT_STARTED'
                compat_status = 'NOT_STARTED'
                progress = 0.0
                completed_at = None
            elif form_complete:
                # Form is 100% done — determine if VALIDATED_COMPLETE or DRAFT_COMPLETE
                validated = verdict.get('validated')
                if validated is True:
                    # Evidence/content requirements fully met
                    status = 'VALIDATED_COMPLETE'
                    compat_status = 'COMPLETED'
                elif validated is False:
                    # Form done but missing evidence/content requirement
                    status = 'DRAFT_COMPLETE'
                    compat_status = 'DRAFT_COMPLETE'
                else:
                    # _open() / None = no content gate for this phase → VALIDATED_COMPLETE
                    status = 'VALIDATED_COMPLETE'
                    compat_status = 'COMPLETED'
                progress = 100.0
                completed_at = (
                    assessment.completed_at.isoformat() if assessment.completed_at else None
                )
            else:
                status = 'IN_PROGRESS'
                compat_status = 'IN_PROGRESS'
                progress = float(assessment.progress_percentage or 0)
                completed_at = None

            # Validation missing (what the user needs to do to reach VALIDATED_COMPLETE from DRAFT_COMPLETE)
            validation_missing = verdict.get('validation_missing', [])

            gates[pid] = {
                'order': order,
                'name': phase['name'],
                'status': status,            # CEO canonical: VALIDATED_COMPLETE | DRAFT_COMPLETE | IN_PROGRESS | NOT_STARTED | BLOCKED
                'compat_status': compat_status,  # Legacy: COMPLETED | DRAFT_COMPLETE | IN_PROGRESS | NOT_STARTED | LOCKED
                # S1-1: explicit boolean contract fields (aligned with CEO doc phase gate shape)
                'validated': status == 'VALIDATED_COMPLETE',
                'blocked': locked,           # alias of locked; True = hard block; canonical 'blocked' field
                'lock_reason': lock_reason,
                'unlock_conditions': unlock_conditions,
                'missing_evidence': validation_missing,  # S1-1: renamed alias; same as validation_missing
                'locked': locked,
                'progress_percentage': progress,
                'assessment_id': assessment.id if assessment else None,
                'completed_at': completed_at,
                'validation_missing': validation_missing,  # kept for backward compat
            }

# T2-fix (CEO strict rule): ONLY VALIDATED_COMPLETE satisfies sequential prerequisite.
        # DRAFT_COMPLETE = form done but missing validation evidence → next phase stays BLOCKED.
        # Founders must add direct evidence to fully validate a phase before the next unlocks.
            prev_completed = (status == 'VALIDATED_COMPLETE')

        return gates, venture_id

    def _has_direct_or_behavioral_evidence(
        self, user_id: int, venture_id: Optional[int]
    ) -> bool:
        """
        Returns True if user has fresh DIRECT or BEHAVIORAL evidence.
        CEO rule: AI research (strength=AI_RESEARCH) does NOT count for Phase 4 gate.
        S1-3 fix: query by user_id only (same as evidence API route and EvidenceAnalysisService).
        """
        for item in EvidenceLedgerEntry.query.filter_by(user_id=user_id).all():
            if item.counts_for_direct_gate:
                return True
        return False

    # ------------------------------------------------------------------
    # Current phase determination
    # ------------------------------------------------------------------

    def _determine_current_phase(
        self, phase_gates: Dict[str, Any]
    ) -> Tuple[int, str]:
        """Returns (phase_order_number, phase_id) for the active phase."""
        # NAVIGABLE_STATUSES: phases the founder has reached — used only to find
        # the last phase for display when no IN_PROGRESS/NOT_STARTED exists.
        # NOT used for completion or unlock logic.
        NAVIGABLE_STATUSES = ('VALIDATED_COMPLETE', 'DRAFT_COMPLETE')

        # IN_PROGRESS wins
        for pid in PHASE_IDS:
            if phase_gates[pid]['status'] == 'IN_PROGRESS':
                return phase_gates[pid]['order'], pid

        # First NOT_STARTED (unlocked)
        for pid in PHASE_IDS:
            if phase_gates[pid]['status'] == 'NOT_STARTED':
                return phase_gates[pid]['order'], pid

        # Last navigable phase (VALIDATED_COMPLETE or DRAFT_COMPLETE)
        navigable = [
            pid for pid in PHASE_IDS
            if phase_gates[pid]['status'] in NAVIGABLE_STATUSES
        ]
        if navigable:
            last = navigable[-1]
            return phase_gates[last]['order'], last

        # Default: Phase 1
        return 1, PHASE_IDS[0]

    # ------------------------------------------------------------------
    # Blockers
    # ------------------------------------------------------------------

    def _get_blockers(self, user_id: int) -> List[Dict[str, Any]]:
        """Active (unresolved) BlockerEvents."""
        blockers = (
            BlockerEvent.query
            .filter_by(user_id=user_id)
            .filter(BlockerEvent.resolved_at.is_(None))
            .order_by(BlockerEvent.severity_level.desc(), BlockerEvent.triggered_at.desc())
            .limit(10)
            .all()
        )
        return [
            {
                'id': b.id,
                'type': b.blocker_type,
                'dimension': b.dimension,
                'level': b.severity_level,
                'severity': self._level_label(b.severity_level),
                'what_is_blocked': b.what_is_blocked,
                'what_is_allowed': b.what_is_allowed,
                'unlock_condition': b.unlock_condition,
                'triggered_at': b.triggered_at.isoformat() if b.triggered_at else None,
            }
            for b in blockers
        ]

    @staticmethod
    def _level_label(level: int) -> str:
        return {0: 'HEALTHY', 1: 'OK', 2: 'WARNING', 3: 'SOFT_BLOCK',
                4: 'HARD_BLOCK', 5: 'HARD_STOP'}.get(level, 'UNKNOWN')

    # ------------------------------------------------------------------
    # Evidence
    # ------------------------------------------------------------------

    def _get_evidence_summary(
        self, user_id: int, venture_id: Optional[int]
    ) -> Dict[str, Any]:
        """Count of evidence ledger entries by strength.

        S1-3 fix: Query by user_id ONLY (not venture_id). Evidence items are created
        with venture_id=None when no active venture exists yet (seeded users, early users).
        Filtering by venture_id excludes these items and causes has_direct_evidence=False
        even when DIRECT/BEHAVIORAL evidence exists in the ledger. This matches the
        behaviour of EvidenceAnalysisService.strength_distribution() and the evidence
        API route (GET /v1/evidence), both of which filter by user_id only.
        """
        items = EvidenceLedgerEntry.query.filter_by(user_id=user_id).all()

        by_strength = {s: 0 for s in EVIDENCE_STRENGTH_ORDER}
        fresh_by_strength = {s: 0 for s in EVIDENCE_STRENGTH_ORDER}
        stale_count = 0
        now = datetime.utcnow()
        for item in items:
            if item.strength in by_strength:
                by_strength[item.strength] += 1
            stale_at = getattr(item, 'stale_at', None)
            if stale_at and stale_at <= now:
                stale_count += 1
            elif item.strength in fresh_by_strength:
                fresh_by_strength[item.strength] += 1

        total = len(items)
        strong = sum(
            fresh_by_strength.get(s, 0)
            for s in ('DIRECT', 'BEHAVIORAL')
        )
        return {
            'total': total,
            'strong_count': strong,
            'by_strength': by_strength,
            'has_direct_evidence': strong > 0,
            # T3: explicit named fields for canonical summary
            'direct_count': fresh_by_strength.get('DIRECT', 0),
            'behavioral_count': fresh_by_strength.get('BEHAVIORAL', 0),
            'ai_research_count': by_strength.get('AI_RESEARCH', 0),
            'stale_count': stale_count,
            # T3-fix: populated in _build_state after missing_evidence is computed
            'missing_required': [],
        }

    def _get_stale_evidence(
        self, user_id: int, venture_id: Optional[int]
    ) -> List[Dict[str, Any]]:
        """EvidenceLedgerEntry items past their stale_at date.

        S1-3 fix: query by user_id only — same consistency fix as _get_evidence_summary.
        """
        now = datetime.utcnow()
        stale = []
        for item in EvidenceLedgerEntry.query.filter_by(user_id=user_id).all():
            stale_at = getattr(item, 'stale_at', None)
            if stale_at and stale_at <= now:
                stale.append({
                    'id': item.id,
                    'type': item.evidence_type,
                    'strength': item.strength,
                    'stale_at': stale_at.isoformat(),
                    'stale_reason': getattr(item, 'stale_reason', None),
                    'message': f'Evidence "{item.description[:60]}" is stale since {stale_at.date()}.',
                })
        return stale

    def _compute_missing_evidence(
        self,
        user_id: int,
        venture_id: Optional[int],
        phase_gates: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """
        Returns a list of missing evidence items that would unlock phase gates.
        Only includes phases that are LOCKED due to evidence insufficiency.
        """
        missing = []
        gate4 = phase_gates.get('business_pillars', {})
        if gate4.get('locked') and 'direct customer evidence' in (gate4.get('lock_reason') or ''):
            missing.append({
                'phase': 4,
                'phase_id': 'business_pillars',
                'required': 'DIRECT',
                'current_best': self._best_evidence_strength(user_id, venture_id),
                'message': (
                    'Phase 4 is locked. Add at least 1 customer interview, '
                    'paid pre-order, or behavioral signal to unlock.'
                ),
                'unlock_conditions': gate4.get('unlock_conditions', []),
            })
        return missing

    def _best_evidence_strength(
        self, user_id: int, venture_id: Optional[int]
    ) -> Optional[str]:
        """Returns the name of the strongest EvidenceLedgerEntry the user has."""
        q = EvidenceLedgerEntry.query.filter_by(user_id=user_id)
        if venture_id:
            q = q.filter_by(venture_id=venture_id)
        best_idx = -1
        best_name = None
        for item in q.all():
            try:
                idx = EVIDENCE_STRENGTH_ORDER.index(item.strength)
            except ValueError:
                idx = 0
            if idx > best_idx:
                best_idx = idx
                best_name = item.strength
        return best_name

    # ------------------------------------------------------------------
    # Deliverable statuses
    # ------------------------------------------------------------------

    def _get_deliverable_statuses(
        self, user_id: int, venture_id: Optional[int]
    ) -> Dict[str, Any]:
        """
        Returns deliverable status for all 7 phases.
        Reads deliverable_status column added in Sprint E1.
        """
        deliverables: Dict[str, Any] = {}

        # Phase 1 — FounderReadinessProfile
        try:
            from src.models.founder_profile import FounderReadinessProfile
            rec = FounderReadinessProfile.query.filter_by(
                user_id=user_id, is_latest=True
            ).first()
            deliverables['phase_1'] = self._deliverable_dict(rec, 'FounderReadinessProfile')
        except Exception:
            deliverables['phase_1'] = self._no_deliverable()

        # Phase 2 — VentureRecord
        try:
            rec = (
                VentureRecord.query
                .filter_by(user_id=user_id, is_active=True)
                .order_by(VentureRecord.version.desc())
                .first()
            )
            deliverables['phase_2'] = self._deliverable_dict(rec, 'VentureRecord')
        except Exception:
            deliverables['phase_2'] = self._no_deliverable()

        # Phase 3 — MarketValidityReport
        try:
            from src.models.market_research import MarketValidityReport
            q = MarketValidityReport.query.filter_by(user_id=user_id)
            # No active venture does not make archived ventures current. Only
            # legacy records explicitly unassigned to a venture may remain.
            q = q.filter_by(venture_id=venture_id)
            rec = q.order_by(MarketValidityReport.generated_at.desc(), MarketValidityReport.id.desc()).first()
            deliverables['phase_3'] = self._deliverable_dict(rec, 'MarketValidityReport')
        except Exception:
            deliverables['phase_3'] = self._no_deliverable()

        # Phase 4 — BusinessPillarsBlueprint
        try:
            from src.models.business_pillars import BusinessPillarsBlueprint
            q = BusinessPillarsBlueprint.query.filter_by(user_id=user_id)
            q = q.filter_by(venture_id=venture_id)
            rec = q.order_by(BusinessPillarsBlueprint.generated_at.desc(), BusinessPillarsBlueprint.id.desc()).first()
            deliverables['phase_4'] = self._deliverable_dict(rec, 'BusinessPillarsBlueprint')
        except Exception:
            deliverables['phase_4'] = self._no_deliverable()

        # Phase 5 — ConceptTestResult
        try:
            from src.models.concept_testing import ConceptTestResult
            q = ConceptTestResult.query.filter_by(user_id=user_id)
            q = q.filter_by(venture_id=venture_id)
            rec = q.order_by(ConceptTestResult.generated_at.desc(), ConceptTestResult.id.desc()).first()
            deliverables['phase_5'] = self._deliverable_dict(rec, 'ConceptTestResult')
        except Exception:
            deliverables['phase_5'] = self._no_deliverable()

        # Phase 6 — VentureEnvironment
        try:
            from src.models.business_development import VentureEnvironment
            q = VentureEnvironment.query.filter_by(user_id=user_id)
            q = q.filter_by(venture_id=venture_id)
            rec = q.order_by(VentureEnvironment.generated_at.desc(), VentureEnvironment.id.desc()).first()
            deliverables['phase_6'] = self._deliverable_dict(rec, 'VentureEnvironment')
        except Exception:
            deliverables['phase_6'] = self._no_deliverable()

        # Phase 7 — PrototypeTestResult
        try:
            from src.models.prototype_testing import PrototypeTestResult
            q = PrototypeTestResult.query.filter_by(user_id=user_id)
            q = q.filter_by(venture_id=venture_id)
            rec = q.order_by(PrototypeTestResult.generated_at.desc(), PrototypeTestResult.id.desc()).first()
            deliverables['phase_7'] = self._deliverable_dict(rec, 'PrototypeTestResult')
        except Exception:
            deliverables['phase_7'] = self._no_deliverable()

        return deliverables

    @staticmethod
    def _deliverable_dict(rec, model_name: str) -> Dict[str, Any]:
        if rec is None:
            return {'exists': False, 'status': None, 'confidence_score': None}
        return {
            'exists': True,
            'status': getattr(rec, 'deliverable_status', 'DRAFT'),
            'confidence_score': getattr(rec, 'confidence_score', None),
            'evidence_count_at_generation': getattr(rec, 'evidence_count_at_generation', None),
            'invalidated_at': (
                getattr(rec, 'invalidated_at').isoformat()
                if getattr(rec, 'invalidated_at', None) else None
            ),
            'invalidated_reason': getattr(rec, 'invalidated_reason', None),
            'model': model_name,
        }

    @staticmethod
    def _no_deliverable() -> Dict[str, Any]:
        return {'exists': False, 'status': None, 'confidence_score': None}

    def _enrich_deliverables(
        self,
        deliverables: Dict[str, Any],
        phase_gates: Dict[str, Any],
        evidence_summary: Dict[str, Any],
        source_version: Dict[str, Any],
        user_id: int,
        reality_checks: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        T7: Enrich each deliverable with stale metadata so the frontend
        can show trust/freshness state without local calculation.
        Rules:
          - APPROVED deliverable becomes STALE if related phase gate regressed
            from VALIDATED_COMPLETE back to DRAFT_COMPLETE or BLOCKED.
          - stale_reasons lists human-readable explanations.
          - current_state_version lets frontend detect mismatch.
        """
        phase_key_map = {
            'phase_1': 'self_discovery',
            'phase_2': 'idea_discovery',
            'phase_3': 'market_research',
            'phase_4': 'business_pillars',
            'phase_5': 'product_concept_testing',
            'phase_6': 'business_development',
            'phase_7': 'business_prototype_testing',
        }

        # Keep the dashboard's venture-state snapshot aligned with the
        # deliverables API: a validated, approved document is not externally
        # ready until the professional-review check has passed. Fail closed
        # when that check cannot be completed.
        review_available = False
        review_blocked = False
        try:
            from src.services.professional_review_service import ProfessionalReviewService

            review_result = ProfessionalReviewService().detect_for_user(user_id)
            review_available = True
            review_blocked = bool(review_result.get('is_regulated'))
        except Exception as exc:
            logger.error(
                '[VentureState] professional-review status check failed user_id=%s error_type=%s',
                user_id,
                type(exc).__name__,
            )

        from src.services.deliverable_enrichment_service import normalize_deliverable_status

        reality_blocked = bool(
            isinstance(reality_checks, dict)
            and (
                reality_checks.get('launch_ready_blocked')
                or int(reality_checks.get('blocking_count') or 0) > 0
            )
        )

        enriched = {}
        for dk, dv in deliverables.items():
            entry = dict(dv)
            gate_id = phase_key_map.get(dk)
            gate = phase_gates.get(gate_id, {})
            gate_status = gate.get('status')

            stale_reasons = []
            if dv.get('exists'):
                # A previously approved artifact is no longer current when its
                # own gate regresses or an upstream prerequisite becomes blocked.
                if dv.get('status') == 'APPROVED' and gate_status in {
                    'DRAFT_COMPLETE', 'BLOCKED'
                }:
                    stale_reasons.append(
                        f'Phase gate is {gate_status} — deliverable is not supported by the current validated state.'
                    )
                    entry['status'] = 'STALE'
                if dv.get('invalidated_at'):
                    stale_reasons.append(
                        f"Explicitly invalidated at {dv['invalidated_at']}: {dv.get('invalidated_reason', 'reason unknown')}"
                    )
                    entry['status'] = 'STALE'
                # Phase 3 specifically: if no direct evidence and deliverable is APPROVED, flag
                if dk == 'phase_3' and not evidence_summary.get('has_direct_evidence'):
                    stale_reasons.append(
                        'No direct customer evidence in Evidence Ledger — market report may not reflect real validation.'
                    )
            entry['stale_reasons'] = stale_reasons
            entry['current_state_version'] = source_version.get('inputs_hash')
            status = normalize_deliverable_status(entry.get('status'))
            external_candidate = (
                status == 'APPROVED'
                and gate_status == 'VALIDATED_COMPLETE'
            )
            external_ready = (
                external_candidate
                and review_available
                and not review_blocked
                and not reality_blocked
            )
            if external_ready:
                status = 'EXTERNAL_READY'
            elif external_candidate and review_blocked:
                status = 'BLOCKED'
            elif external_candidate and reality_blocked:
                status = 'BLOCKED'
            elif external_candidate and not review_available:
                status = 'NEEDS_REVIEW'

            entry['effective_status'] = status
            entry['external_ready'] = external_ready
            entry['professional_review_blocked'] = review_blocked or not review_available
            entry['reality_check_blocked'] = reality_blocked
            enriched[dk] = entry
        return enriched

    # ------------------------------------------------------------------
    # Venture mode
    # ------------------------------------------------------------------

    def _determine_venture_mode(
        self,
        phase_gates: Dict[str, Any],
        blockers: List[Dict[str, Any]],
        user_id: int,
        venture_id: Optional[int],
    ) -> str:
        """
        CONTINUE | PAUSE | PIVOT | STOP | SCALE
        Determined by the Phase 7 decision and active hard blockers.
        """
        # HARD_STOP blocker → PAUSE immediately
        hard_stop = any(b['level'] >= 5 for b in blockers)
        if hard_stop:
            return 'PAUSE'

        # Phase 7 result. A reviewed report's decision, not phase completion
        # alone, determines whether the venture should scale.
        phase7 = phase_gates.get('business_prototype_testing', {})
        if phase7.get('status') == 'VALIDATED_COMPLETE':
            try:
                from src.models.prototype_testing import PrototypeTestResult
                result = None
                if venture_id is not None:
                    result = (
                        PrototypeTestResult.query
                        .filter_by(user_id=user_id, venture_id=venture_id)
                        .order_by(PrototypeTestResult.generated_at.desc())
                        .first()
                    )
                decision_modes = {
                    'SCALE_CAREFULLY': 'SCALE',
                    'PIVOT': 'PIVOT',
                    'PAUSE': 'PAUSE',
                    'STOP': 'STOP',
                    'FIX_OPERATIONS': 'CONTINUE',
                    'REVISE_PRICING': 'CONTINUE',
                    'REVISE_CUSTOMER': 'CONTINUE',
                    'REVISE_PRODUCT': 'CONTINUE',
                    'SEEK_FUNDING': 'CONTINUE',
                    'REMAIN_STABLE': 'CONTINUE',
                }
                if (result and result.invalidated_at is None
                        and result.deliverable_status == 'APPROVED'):
                    return decision_modes.get(result.decision, 'CONTINUE')
            except Exception as exc:
                logger.warning(
                    '[VentureState] phase 7 decision lookup failed '
                    'user_id=%d error_type=%s', user_id, type(exc).__name__
                )

        return 'CONTINUE'

    # ------------------------------------------------------------------
    # Founder matrix + canonical safety warnings
    # ------------------------------------------------------------------

    @staticmethod
    def _compute_reality_checks(
        user_id: int,
        venture_id: Optional[int],
    ) -> Dict[str, Any]:
        """Run deterministic RealityCheckEngine without raising or mutating DB."""
        fallback = {
            'status': 'insufficient_inputs',
            'blocking_count': 0,
            'warning_count': 0,
            'checks': [],
            'formulas': [],
            'contradictions': [],
            'metrics': {},
            'launch_ready_blocked': False,
            'entity_track': 'COMMERCIAL',
            'credit_cost': 0,
        }
        try:
            from flask import has_app_context
            if not has_app_context():
                return fallback
            from src.services.reality_check_engine import RealityCheckEngine
            result = RealityCheckEngine().evaluate(user_id, venture_id=venture_id)
            if isinstance(result, dict):
                return result
            return fallback
        except Exception as exc:
            logger.warning(
                '[VentureState] reality checks skipped user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            return fallback

    @staticmethod
    def _compute_founder_matrix(user_id: int) -> Dict[str, Any]:
        try:
            from src.services.founder_operating_matrix_service import FounderOperatingMatrixService
            return FounderOperatingMatrixService().compute(user_id)
        except Exception as exc:
            logger.error(
                '[VentureState] founder matrix failed '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            return {
                'version': 'v1',
                'primary_overlay': 'unknown_hybrid',
                'secondary_overlays': [],
                'all_overlays': ['unknown_hybrid'],
                'confidence': 'LOW',
                'evidence_used': ['venture_state_founder_matrix_failed'],
                'evidence_count': None,
                'support_style': 'standard',
                'routing_modifiers': [],
                'safety_modifiers': [],
                'benchmark_cohort_hints': ['general'],
                'user_confirmed': False,
                'dimensions': {},
                'active_blockers': [],
                'pattern_tags': [],
                'operating_recommendation': '',
                'recommended_route': '',
                'source_version': {
                    'evidence_source': 'EvidenceLedgerEntry',
                    'phase1_source': 'FounderReadinessProfile',
                    'schema_version': 'founder_matrix_v1',
                },
                'computation_warnings': [{
                    'source': 'venture_state_founder_matrix',
                    'message': 'Founder matrix unavailable in Venture State',
                    'severity': 'degraded_signal',
                }],
                'overlay_details': {
                    'unknown_hybrid': {
                        'label': 'Unknown / Hybrid',
                        'description': 'Insufficient signal to classify confidently.',
                    },
                },
            }

    @staticmethod
    def _apply_founder_matrix_to_next_action(
        next_action: Optional[Dict[str, Any]],
        founder_matrix: Optional[Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        if not next_action or not founder_matrix:
            return next_action

        action = dict(next_action)
        routing_modifiers = founder_matrix.get('routing_modifiers') or []
        safety_modifiers = founder_matrix.get('safety_modifiers') or []

        action['founder_matrix'] = {
            'primary_overlay': founder_matrix.get('primary_overlay'),
            'support_style': founder_matrix.get('support_style'),
            'routing_modifiers': routing_modifiers,
            'safety_modifiers': safety_modifiers,
        }

        # Founder overlays can constrain the path, but the backend remains the
        # single decision maker. UI components should render these fields only.
        if 'low_no_cost_route' in routing_modifiers:
            action['route_constraint'] = 'low_or_no_cost'
            action['expected_effect'] = action.get(
                'expected_effect',
                'Advances current phase without adding unnecessary spend.'
            )
        if 'recommend_no_code_manual_validation' in safety_modifiers:
            action['build_constraint'] = 'manual_or_no_code_before_paid_build'
        if 'compliance_check_required' in safety_modifiers:
            action['compliance_constraint'] = 'professional_review_before_external_commitment'

        return action

    @staticmethod
    def _compute_not_ready_for(
        phase_gates: Dict[str, Any],
        validated_complete_phases: List[int],
        evidence_summary: Dict[str, Any],
        current_phase_num: int,
        founder_matrix: Optional[Dict[str, Any]],
        reality_checks: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Canonical do-not-do list. All surfaces should render this list instead
        of computing warning text locally.
        """
        warnings: List[Dict[str, Any]] = []
        validated_count = len(validated_complete_phases or [])
        has_direct = bool(evidence_summary.get('has_direct_evidence'))
        safety_modifiers = (founder_matrix or {}).get('safety_modifiers') or []

        def add(code: str, activity: str, severity: str, reason: str,
                depends_on: List[str], cleared_by: str) -> None:
            warnings.append({
                'code': code,
                'activity': activity,
                'severity': severity,
                'reason': reason,
                'depends_on': depends_on,
                'cleared_by': cleared_by,
            })

        p3_status = phase_gates.get('market_research', {}).get('status')
        p4_status = phase_gates.get('business_pillars', {}).get('status')
        p5_status = phase_gates.get('product_concept_testing', {}).get('status')
        p6_status = phase_gates.get('business_development', {}).get('status')
        p7_status = phase_gates.get('business_prototype_testing', {}).get('status')

        if validated_count < 5:
            add(
                'DO_NOT_CONTACT_INVESTORS_YET',
                'investor_pitch',
                'HIGH',
                f'Only {validated_count} of 7 phases validated. Investors expect demonstrated market validation and business model evidence.',
                ['phase_3', 'phase_4', 'phase_5'],
                'Validate at least 5 phases with direct or behavioral evidence before investor outreach.',
            )

        if p3_status != 'VALIDATED_COMPLETE' or not has_direct:
            add(
                'DO_NOT_BUILD_PRODUCT_YET',
                'product_build',
                'HIGH',
                'Market Research is not validated with direct or behavioral evidence.',
                ['phase_3'],
                'Add customer interviews, LOIs, pre-orders, or behavioral evidence and validate Phase 3.',
            )

        if p4_status != 'VALIDATED_COMPLETE':
            add(
                'DO_NOT_SPEND_ON_BRANDING_YET',
                'branding_spend',
                'MEDIUM',
                'Business pillars are not validated. Branding before the business model is coherent is wasted investment.',
                ['phase_4'],
                'Validate Phase 4 Business Pillars before branding or positioning spend.',
            )

        if p5_status != 'VALIDATED_COMPLETE':
            add(
                'DO_NOT_BUILD_COMPLEX_TECH_YET',
                'complex_tech_build',
                'MEDIUM',
                'Concept testing is not validated. Complex technology builds before concept validation burn capital.',
                ['phase_5'],
                'Validate Phase 5 Product Concept Testing before complex tech development.',
            )

        if p6_status != 'VALIDATED_COMPLETE':
            add(
                'DO_NOT_HIRE_TEAM_YET',
                'team_hiring',
                'MEDIUM',
                'Business environment is not validated. Hiring before operating constraints are known can create avoidable risk.',
                ['phase_6'],
                'Validate Phase 6 Business Development before hiring.',
            )

        if p7_status != 'VALIDATED_COMPLETE':
            add(
                'DO_NOT_LAUNCH_YET',
                'public_launch',
                'HIGH',
                'Business prototype is not validated. Launching without prototype test data leads to avoidable failure.',
                ['phase_7'],
                'Validate Phase 7 Business Prototype Testing before public launch.',
            )

        if evidence_summary.get('ai_research_count', 0) > 0 and not has_direct:
            add(
                'DO_NOT_TREAT_AI_AS_VALIDATION',
                'phase_gate_unlock',
                'HIGH',
                'AI research exists, but there is no direct or behavioral customer evidence.',
                ['evidence_ledger'],
                'Add at least one DIRECT or BEHAVIORAL evidence entry.',
            )

        if 'spend_gate_required' in safety_modifiers:
            add(
                'FOUNDER_SPEND_GATE_REQUIRED',
                'paid_build_or_agency_spend',
                'HIGH',
                'Founder matrix detects low-resource constraints. Paid build spend needs stronger validation first.',
                ['founder_matrix', 'phase_3'],
                'Use low/no-cost validation until direct demand evidence is present.',
            )

        if 'recommend_no_code_manual_validation' in safety_modifiers:
            add(
                'FOUNDER_NO_CODE_FIRST',
                'custom_software_build',
                'MEDIUM',
                'Founder matrix detects nontechnical constraints. Manual or no-code validation should precede paid custom development.',
                ['founder_matrix', 'phase_5'],
                'Validate the workflow manually or with no-code tools before paid engineering.',
            )

        if 'compliance_check_required' in safety_modifiers:
            add(
                'FOUNDER_COMPLIANCE_REVIEW_REQUIRED',
                'regulated_external_commitment',
                'HIGH',
                'Founder matrix detects a regulated-sector signal. External commitments need compliance review.',
                ['founder_matrix'],
                'Get professional/compliance review before regulated launch, claims, or data handling.',
            )
            # TASK-21: surfaced as a referral warning with a direct action URL (CEO §1.5)
            warnings.append({
                'code': 'GET_PROFESSIONAL_ADVICE_FIRST',
                'activity': 'regulated_build_or_launch',
                'severity': 'HIGH',
                'reason': 'Your venture operates in a regulated sector. Professional advice is required before building or launching.',
                'depends_on': ['founder_matrix'],
                'cleared_by': 'Add PROFESSIONAL_ADVICE evidence entry after speaking with a specialist.',
                'referral_type': 'REGULATORY',
                'referral_url': '/get-professional-help?type=REGULATORY',
            })

        if isinstance(reality_checks, dict) and (
            reality_checks.get('launch_ready_blocked')
            or int(reality_checks.get('blocking_count') or 0) > 0
        ):
            blocking_cnt = int(reality_checks.get('blocking_count') or 0)
            add(
                'REALITY_CHECK_BLOCKERS_ACTIVE',
                'launch_handover',
                'HIGH',
                f'{blocking_cnt} critical math or assumption reality-check error(s) block launch readiness and external sharing.',
                ['reality_checks'],
                'Resolve all critical reality-check blockers across unit economics, runway, market sizing, or ANBI allocation.',
            )

        return warnings

    # ------------------------------------------------------------------
    # Next action
    # ------------------------------------------------------------------

    def _compute_next_action(
        self,
        user_id: int,
        phase_gates: Dict[str, Any],
        blockers: List[Dict[str, Any]],
        evidence_summary: Dict[str, Any],
        current_phase_num: int,
        reality_checks: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Returns the single highest-priority action the user should take now.

        S1-2: Always returns the canonical NRA shape:
          id, type, title, why_now, expected_effect, url,
          requires_approval, source, blocks, unlocks
        plus legacy fields (priority, phase, message) for backwards compat.

        Shared routing priorities resolve which concern takes precedence among
        simultaneous blockers. The phase-gate order below remains a separate
        workflow rule: a priority tier does not declare a phase complete.

        Workflow order:
          1. HARD_STOP blocker
          2. HARD_BLOCK blocker
          3. Missing evidence blocking a gate
          4. In-progress phase continuation
          5. Next unlocked phase
          6. Post-journey operating decision
        """
        def _nra(
            type_: str,
            title: str,
            url: str,
            why_now: str,
            expected_effect: str,
            requires_approval: bool = False,
            blocks: list = None,
            unlocks: list = None,
            **extra,
        ) -> Dict[str, Any]:
            """Build canonical next-responsible-action object."""
            import hashlib, json as _json
            stable_key = f"{type_}:{extra.get('phase_id') or extra.get('phase', '')}"
            nra_id = hashlib.md5(
                stable_key.encode(),
                usedforsecurity=False,
            ).hexdigest()[:12]
            return {
                'id': nra_id,
                'type': type_,
                'title': title,
                'why_now': why_now,
                'expected_effect': expected_effect,
                'url': url,
                'requires_approval': requires_approval,
                'source': 'venture_state',
                'blocks': blocks or [],
                'unlocks': unlocks or [],
                # Legacy compat fields
                'message': title,
                'priority': extra.pop('priority', 'NORMAL'),
                **extra,
            }

        # Priority 1-2: Hard blockers
        hard = sorted(
            (b for b in blockers if b['level'] >= 4),
            key=lambda blocker: (
                priority_for_dimension(blocker.get('dimension') or blocker.get('type')),
                -blocker['level'],
            ),
        )
        if hard:
            b = hard[0]
            blocker_type = b.get('type', 'UNKNOWN')
            return _nra(
                'RESOLVE_BLOCKER',
                title=f"Resolve blocker: {blocker_type}",
                url='/assessment',
                why_now=b.get('unlock_condition', 'This blocker prevents all further progress.'),
                expected_effect='Unblocks your current phase and allows the journey to continue.',
                requires_approval=False,
                priority='CRITICAL',
                phase=current_phase_num,
                blocker_id=b.get('id'),
                blocks=[f'phase_{current_phase_num}'],
                unlocks=['next_phase_access'],
            )

        # Priority 3: Missing evidence blocking Phase 4
        if not evidence_summary.get('has_direct_evidence'):
            gate4 = phase_gates.get('business_pillars', {})
            if gate4.get('locked') and 'direct customer evidence' in (gate4.get('lock_reason') or ''):
                return _nra(
                    'ADD_DIRECT_EVIDENCE',
                    title='Add direct customer evidence to unlock Phase 4',
                    url='/evidence-ledger',
                    why_now='Phase 4 (Business Pillars) requires at least one direct customer signal before you can proceed.',
                    expected_effect='Unlocks Phase 4: Business Pillars Blueprint.',
                    requires_approval=False,
                    priority='HIGH',
                    phase=3,
                    unlocks=['business_pillars'],
                )

        # Priority 3b: DRAFT_COMPLETE phase needs validation (evidence/content)
        for pid in PHASE_IDS:
            gate = phase_gates[pid]
            if gate['status'] == 'DRAFT_COMPLETE' and gate.get('validation_missing'):
                missing_hint = gate['validation_missing'][0] if gate['validation_missing'] else 'Add required evidence'
                phase_num = gate['order']
                return _nra(
                    'VALIDATE_PHASE',
                    title=f"Validate Phase {phase_num}: add required evidence",
                    url='/evidence-ledger',
                    why_now=f"Phase {phase_num} is draft-complete but needs validation: {missing_hint}",
                    expected_effect=f"Advances Phase {phase_num} from Draft to Validated and unlocks the next phase.",
                    requires_approval=False,
                    priority='HIGH',
                    phase=phase_num,
                    phase_id=pid,
                    unlocks=[f'phase_{phase_num + 1}' if phase_num < 7 else 'post_journey'],
                )

        # Priority 4: In-progress phase
        for pid in PHASE_IDS:
            gate = phase_gates[pid]
            if gate['status'] == 'IN_PROGRESS':
                phase_num = gate['order']
                pct = gate.get('progress_percentage', 0)
                return _nra(
                    'CONTINUE_PHASE',
                    title=f"Continue Phase {phase_num}: {gate['name']}",
                    url='/assessment',
                    why_now=f"Phase {phase_num} is {pct:.0f}% complete. Finishing it unlocks your next phase.",
                    expected_effect=f"Completes Phase {phase_num} assessment and generates your {gate['name']} deliverable.",
                    requires_approval=False,
                    priority='HIGH',
                    phase=phase_num,
                    phase_id=pid,
                    unlocks=[f'phase_{phase_num + 1}' if phase_num < 7 else 'post_journey'],
                )

        # Priority 5: Next unlocked not-started phase
        for pid in PHASE_IDS:
            gate = phase_gates[pid]
            if gate['status'] == 'NOT_STARTED':
                phase_num = gate['order']
                return _nra(
                    'START_PHASE',
                    title=f"Start Phase {phase_num}: {gate['name']}",
                    url='/assessment',
                    why_now=f"Phase {phase_num} is unlocked and ready to begin.",
                    expected_effect=f"Produces your {gate['name']} and advances toward a validated venture.",
                    requires_approval=False,
                    priority='NORMAL',
                    phase=phase_num,
                    phase_id=pid,
                    unlocks=[f'phase_{phase_num + 1}' if phase_num < 7 else 'post_journey'],
                )

        # All phases validated-complete (not just draft)
        # T4-fix: DRAFT_COMPLETE does NOT count — founder still needs to add evidence.
        completed = sum(1 for g in phase_gates.values() if g['status'] == 'VALIDATED_COMPLETE')
        if completed == len(PHASES):
            # P0: All 7 phases validated — delegate to PostJourneyDecisionService
            # instead of the old dead-end report placeholder.
            # IMPORTANT: pass a minimal state dict directly to avoid circular call
            # (PostJourneyDecisionService.compute calls get_or_compute which reads
            #  stale cache if we are currently mid-compute).
            try:
                from src.services.post_journey_decision_service import PostJourneyDecisionService
                _minimal_state = {
                    'phase_gates': phase_gates,
                    'blockers': blockers,
                    'evidence_summary': evidence_summary,
                    'stale_evidence': [],
                    'founder_matrix': {},  # not yet computed at this call site — PJDS will tolerate {}
                    'reality_checks': reality_checks or {},
                }
                pj = PostJourneyDecisionService().compute(user_id, state=_minimal_state)
                nra = pj.get('next_responsible_action', {})
                return _nra(
                    nra.get('type', 'APPROVE_OPERATING_MODE'),
                    title=nra.get('title') or pj.get('mode_reason', 'Choose your operating mode.'),
                    url=nra.get('url', '/post-journey'),
                    why_now=nra.get('why_now') or 'All 7 phases are validated. Your venture is ready for its operating decision.',
                    expected_effect=nra.get('expected_effect') or 'Activates your 30/60/90-day operating plan and venture operating system.',
                    requires_approval=nra.get('requires_approval', False),
                    priority=0,
                    phase=None,
                    journey_stage='POST_JOURNEY',
                    graduation_status=pj.get('graduation_status'),
                    graduation_label=pj.get('graduation_label'),
                    recommended_mode=pj.get('recommended_mode'),
                    mode_label=pj.get('mode_label'),
                    mode_description=pj.get('mode_description'),
                    mode_reason=pj.get('mode_reason'),
                    phase7_decision=pj.get('phase7_decision'),
                    evidence_basis=pj.get('evidence_basis', []),
                    risk_basis=pj.get('risk_basis', []),
                    readiness=pj.get('readiness', {}),
                    source='POST_JOURNEY_DECISION_ENGINE',
                )
            except Exception as exc:
                logger.error(
                    '[VentureState] PostJourneyDecisionService failed for user_id=%d, '
                    'error_type=%s; falling back to POST_JOURNEY_REVIEW_REQUIRED',
                    user_id,
                    type(exc).__name__,
                )
                return _nra(
                    'POST_JOURNEY_REVIEW_REQUIRED',
                    title='Review your post-journey operating decision',
                    url=POST_JOURNEY_FALLBACK_LINK['url'],
                    why_now='All phases are validated, but the operating mode could not be computed. Review Phase 7 and regenerate.',
                    expected_effect='Sets your operating mode and activates your 30/60/90-day roadmap.',
                    requires_approval=False,
                    priority=0,
                    phase=None,
                    journey_stage='POST_JOURNEY',
                    graduation_status='POST_JOURNEY_REVIEW_REQUIRED',
                    graduation_label='Post-Journey Review Required',
                    recommended_mode='accountability',
                    mode_label='Review Required',
                    source='VENTURE_STATE_FALLBACK',
                )

        return None

    # ------------------------------------------------------------------
    # Next recommended phase helper (T3)
    # ------------------------------------------------------------------

    @staticmethod
    def _next_recommended_phase(phase_gates: Dict[str, Any], user_id: int = None) -> Optional[int]:
        """Return the order number of the next phase the founder should focus on.

        When no phases have been started yet, reads the OnboardingSnapshot's
        recommended_starting_phase as a floor so a 'side_hustle' user is not
        always sent back to Phase 1.
        """
        # First DRAFT_COMPLETE that needs validation
        for pid in PHASE_IDS:
            g = phase_gates.get(pid, {})
            if g.get('status') == 'DRAFT_COMPLETE' and g.get('validation_missing'):
                return g['order']
        # First IN_PROGRESS
        for pid in PHASE_IDS:
            g = phase_gates.get(pid, {})
            if g.get('status') == 'IN_PROGRESS':
                return g['order']
        # First NOT_STARTED (unlocked)
        for pid in PHASE_IDS:
            g = phase_gates.get(pid, {})
            if g.get('status') == 'NOT_STARTED' and not g.get('locked'):
                default_phase = g['order']
                # If user has an onboarding snapshot with a higher recommended phase, use that
                if user_id and default_phase == 1:
                    try:
                        from src.models.onboarding import OnboardingSnapshot
                        snap = OnboardingSnapshot.query.filter_by(
                            user_id=user_id, completed=True
                        ).first()
                        if snap and snap.recommended_starting_phase and snap.recommended_starting_phase > 1:
                            return snap.recommended_starting_phase
                    except Exception:
                        pass
                return default_phase
        return None

    # ------------------------------------------------------------------
    # Routing decision
    # ------------------------------------------------------------------

    def _get_routing_decision(
        self,
        user_id: int,
        phase_gates: Dict[str, Any],
        blockers: List[Dict[str, Any]],
    ) -> str:
        """
        Returns the routing category string (e.g. CONTINUE, STABILIZE, PAUSE).
        Uses PathDecisionEngine when a FounderReadinessProfile exists.
        Falls back to simple logic otherwise.
        """
        hard_stop = any(b['level'] >= 5 for b in blockers)
        if hard_stop:
            return 'HARD_STOP'

        hard_block = any(b['level'] == 4 for b in blockers)
        if hard_block:
            return 'STABILIZE'

        soft_block = any(b['level'] == 3 for b in blockers)
        if soft_block:
            return 'PAUSE'

        return 'CONTINUE'

    # ------------------------------------------------------------------
    # Venture + user metadata
    # ------------------------------------------------------------------

    def _get_venture_summary(self, user_id: int) -> Optional[Dict[str, Any]]:
        venture = (
            VentureRecord.query
            .filter_by(user_id=user_id, is_active=True)
            .order_by(VentureRecord.version.desc())
            .first()
        )
        if not venture:
            return None
        return {
            'id': venture.id,
            'name': (
                getattr(venture, 'idea_clarified', None)
                or getattr(venture, 'idea_raw', None)
                or 'Unnamed Venture'
            ),
            'venture_type': getattr(venture, 'venture_type', None),
            'status': venture.status,
            'deliverable_status': getattr(venture, 'deliverable_status', 'DRAFT'),
            'version': venture.version,
        }

    def _get_user_type(self, user_id: int) -> Optional[str]:
        """Returns the durable user_type set by UserTypeDetectionService (Sprint E4)."""
        try:
            from src.models.assessment import User
            user = db.session.get(User, user_id)
            return getattr(user, 'user_type', None) if user else None
        except Exception:
            return None

    # ------------------------------------------------------------------
    # Caching
    # ------------------------------------------------------------------

    def _persist_snapshot(self, user_id: int, state: Dict[str, Any]) -> None:
        """Upsert state and append evidence-backed cross-phase invalidations."""
        previous_state = {}
        try:
            snapshot = VentureStateSnapshot.query.filter_by(user_id=user_id).first()
            previous_state = (snapshot.snapshot_data or {}) if snapshot else {}
            invalidations = self._detect_cross_phase_invalidations(
                previous_state,
                state,
            )
            for invalidation in invalidations:
                db.session.add(PhaseInvalidationLog(
                    user_id=user_id,
                    venture_id=state.get('venture_id'),
                    source_phase=invalidation['source_phase'],
                    target_phase=invalidation['target_phase'],
                    target_table=invalidation['target_table'],
                    reason=invalidation['reason'],
                ))
            if invalidations:
                db.session.flush()

            recent_invalidations = (
                PhaseInvalidationLog.query
                .filter_by(user_id=user_id, venture_id=state.get('venture_id'))
                .order_by(
                    PhaseInvalidationLog.invalidated_at.desc(),
                    PhaseInvalidationLog.id.desc(),
                )
                .limit(50)
                .all()
            )
            state['invalidated_items'] = [
                entry.to_dict() for entry in recent_invalidations
            ]
            if snapshot is None:
                snapshot = VentureStateSnapshot(user_id=user_id)
                db.session.add(snapshot)

            snapshot.venture_id = state.get('venture_id')
            snapshot.snapshot_data = state
            snapshot.blockers = state.get('blockers', [])
            snapshot.stale_items = state.get('stale_evidence', [])
            snapshot.invalidated_items = state['invalidated_items']
            snapshot.next_action = state.get('next_required_action')
            snapshot.computed_at = datetime.utcnow()

            db.session.commit()
        except Exception as exc:
            logger.error(
                '[VentureState] Failed to persist snapshot '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            db.session.rollback()
            # This is a best-effort cache write. Do not return newly derived
            # invalidation events as persisted truth when their transaction
            # failed; retain only the prior committed summary, if available.
            state['invalidated_items'] = previous_state.get('invalidated_items', [])

    @staticmethod
    def _detect_cross_phase_invalidations(
        previous_state: Dict[str, Any],
        current_state: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """Describe only observed upstream gate regressions that stale prior outputs.

        State computation is read-only with respect to product artifacts. This
        comparison records the transition, but does not mutate deliverables or
        infer a source change from a single snapshot with no prior baseline.
        """
        old_gates = previous_state.get('phase_gates') or {}
        new_gates = current_state.get('phase_gates') or {}
        old_deliverables = previous_state.get('deliverables') or {}
        new_deliverables = current_state.get('deliverables') or {}

        source_regressions = []
        for phase in range(1, 7):
            phase_id = next(
                (item['id'] for item in PHASES if item['order'] == phase),
                None,
            )
            old_status = (old_gates.get(phase_id) or {}).get('status')
            new_status = (new_gates.get(phase_id) or {}).get('status')
            if old_status == 'VALIDATED_COMPLETE' and new_status in {
                'DRAFT_COMPLETE', 'BLOCKED', 'STALE'
            }:
                source_regressions.append((phase, new_status))

        if not source_regressions:
            return []

        invalidations = []
        for target_phase in range(2, 8):
            key = f'phase_{target_phase}'
            previous = old_deliverables.get(key) or {}
            current = new_deliverables.get(key) or {}
            if not previous.get('exists') or not current.get('exists'):
                continue
            previous_status = str(
                previous.get('effective_status') or previous.get('status') or ''
            ).upper()
            current_status = str(
                current.get('effective_status') or current.get('status') or ''
            ).upper()
            was_approved = previous_status in {'APPROVED', 'EXTERNAL_READY'}
            is_stale = current_status in {'OUTDATED', 'STALE', 'BLOCKED'}
            if not was_approved or not is_stale or not current.get('stale_reasons'):
                continue
            source_phase, source_status = min(
                (item for item in source_regressions if item[0] < target_phase),
                default=(None, None),
            )
            if source_phase is None:
                continue
            invalidations.append({
                'source_phase': source_phase,
                'target_phase': target_phase,
                'target_table': current.get('model') or previous.get('model'),
                'reason': (
                    f'Phase {source_phase} gate regressed from VALIDATED_COMPLETE '
                    f'to {source_status}; the phase {target_phase} deliverable '
                    'is no longer supported by the current validated state.'
                ),
            })
        return invalidations

    def _is_fresh(self, snapshot: VentureStateSnapshot) -> bool:
        if snapshot.computed_at is None:
            return False
        age = (datetime.utcnow() - snapshot.computed_at).total_seconds()
        return age < self.CACHE_TTL_SECONDS

    # ------------------------------------------------------------------
    # Fallback
    # ------------------------------------------------------------------

    @staticmethod
    def _empty_state(user_id: int) -> Dict[str, Any]:
        return {
            'user_id': user_id,
            'venture_id': None,
            'current_phase': 1,
            'current_phase_num': 1,
            'current_phase_id': 'self_discovery',
            'venture_mode': 'CONTINUE',
            'user_type': None,
            'founder_matrix': {
                'version': 'v1',
                'primary_overlay': 'unknown_hybrid',
                'secondary_overlays': [],
                'all_overlays': ['unknown_hybrid'],
                'confidence': 'LOW',
                'evidence_used': ['empty_state'],
                'evidence_count': None,
                'support_style': 'standard',
                'routing_modifiers': [],
                'safety_modifiers': [],
                'benchmark_cohort_hints': ['general'],
                'user_confirmed': False,
                'dimensions': {},
                'active_blockers': [],
                'pattern_tags': [],
                'operating_recommendation': '',
                'recommended_route': '',
                'source_version': {
                    'evidence_source': 'EvidenceLedgerEntry',
                    'phase1_source': 'FounderReadinessProfile',
                    'schema_version': 'founder_matrix_v1',
                },
                'computation_warnings': [{
                    'source': 'venture_state_empty',
                    'message': 'Venture State fallback used; founder matrix not computed',
                    'severity': 'degraded_signal',
                }],
                'overlay_details': {
                    'unknown_hybrid': {
                        'label': 'Unknown / Hybrid',
                        'description': 'Insufficient signal to classify confidently.',
                    },
                },
            },
            'founder_matrix_source': 'venture_state',
            'reality_checks': {
                'status': 'insufficient_inputs',
                'blocking_count': 0,
                'warning_count': 0,
                'checks': [],
                'formulas': [],
                'contradictions': [],
                'metrics': {},
                'launch_ready_blocked': False,
                'entity_track': 'COMMERCIAL',
                'credit_cost': 0,
            },
            'validated_complete_phases': [],
            'draft_complete_phases': [],
            'completed_phases': [],  # legacy compat — only VALIDATED
            'validated_complete_count': 0,
            'draft_complete_count': 0,
            'phase_summary': {
                'total': 7,
                'validated_complete_count': 0,
                'draft_complete_count': 0,
                'blocked_count': 0,
                'stale_count': 0,
                'in_progress_count': 0,
                'not_started_count': 7,
                'current_phase': 1,
                'current_phase_id': 'self_discovery',
                'next_recommended_phase': 1,
            },
            'phase_gates': {},
            'deliverables': {},
            'blockers': [],
            'stale_evidence': [],
            'invalidated_items': [],
            'missing_evidence': [],
            'evidence_summary': {
                'total': 0, 'strong_count': 0, 'by_strength': {},
                'has_direct_evidence': False,
                'direct_count': 0, 'behavioral_count': 0,
                'ai_research_count': 0, 'stale_count': 0, 'missing_required': [],
            },
            'next_required_action': None,
            'not_ready_for': [],
            'routing_decision': 'CONTINUE',
            'venture_summary': None,
            'source_version': {
                'computed_at': datetime.utcnow().isoformat(),
                'schema_version': 'v3-canonical',
                'inputs_hash': 'empty',
            },
            'computed_at': datetime.utcnow().isoformat(),
            '_error': 'State computation failed — using fallback',
        }
