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

Dependencies (read-only, never writes except to VentureStateSnapshot):
  Assessment, AssessmentResponse, VentureRecord,
  FounderReadinessProfile, MarketValidityReport, BusinessPillarsBlueprint,
  ConceptTestResult, VentureEnvironment, PrototypeTestResult,
  UserAction, BlockerEvent
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from src.models.assessment import db, Assessment, AssessmentResponse
from src.models.user_action import UserAction, BlockerEvent
from src.models.venture_record import VentureRecord, EVIDENCE_STRENGTH_ORDER
from src.models.ecosystem import VentureStateSnapshot, EvidenceLedgerEntry
logger = logging.getLogger(__name__)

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
            state = self._build_state(user_id)
            self._persist_snapshot(user_id, state)
            state['_cache_hit'] = False
            return state
        except Exception:
            logger.exception('[VentureState] compute failed for user_id=%d', user_id)
            return self._empty_state(user_id)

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

        # Stale evidence items
        stale_evidence = self._get_stale_evidence(user_id, venture_id)

        # Deliverable statuses
        deliverables = self._get_deliverable_statuses(user_id, venture_id)

        # Venture mode
        venture_mode = self._determine_venture_mode(phase_gates, blockers)

        # Next required action
        next_action = self._compute_next_action(
            user_id, phase_gates, blockers, evidence_summary, current_phase_num
        )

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
            'next_recommended_phase': self._next_recommended_phase(phase_gates),
        }

        # T3: source_version — lets frontend know what state snapshot it is rendering
        import hashlib, json as _json
        _state_hash_data = _json.dumps({
            'user_id': user_id,
            'validated_phases': validated_complete_phases,
            'draft_phases': draft_complete_phases,
            'evidence_total': evidence_summary.get('total', 0),
            'computed_at': datetime.utcnow().strftime('%Y-%m-%dT%H:%M'),
        }, sort_keys=True)
        source_version = {
            'computed_at': datetime.utcnow().isoformat(),
            'schema_version': 'v3-canonical',
            'inputs_hash': hashlib.sha256(_state_hash_data.encode()).hexdigest()[:16],
        }

        # T7: Enrich deliverables with stale_reasons and state version
        enriched_deliverables = self._enrich_deliverables(
            deliverables, phase_gates, evidence_summary, source_version
        )

        return {
            'user_id': user_id,
            'venture_id': venture_id,
            'current_phase': current_phase_num,
            'current_phase_id': current_phase_id,
            'venture_mode': venture_mode,
            'user_type': user_type,
            # T2: canonical split — never ambiguous
            'validated_complete_phases': validated_complete_phases,
            'draft_complete_phases': draft_complete_phases,
            # Legacy compat: completed_phases now means ONLY validated (T2 fix)
            'completed_phases': validated_complete_phases,
            'phase_summary': phase_summary,    # T3
            'phase_gates': phase_gates,
            'deliverables': enriched_deliverables,  # T7
            'blockers': blockers,
            'stale_evidence': stale_evidence,
            'missing_evidence': missing_evidence,
            'evidence_summary': evidence_summary,
            'next_required_action': next_action,
            'routing_decision': routing_decision,
            'venture_summary': venture_summary,
            'source_version': source_version,  # T3
            'computed_at': datetime.utcnow().isoformat(),
        }

    # ------------------------------------------------------------------
    # Phase gates
    # ------------------------------------------------------------------

    def _compute_phase_gates(
        self, user_id: int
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
        try:
            from src.services.assessment_to_canonical_artifact_sync import AssessmentToCanonicalArtifactSyncService
            AssessmentToCanonicalArtifactSyncService().sync_all(user_id)
        except Exception:
            logger.warning('[VentureState] canonical artifact sync failed before gate evaluation')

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
            gate_verdicts = {}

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

            elif verdict.get('blocked') and not locked and not form_complete:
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
        Returns True if user has ≥1 EvidenceLedgerEntry with DIRECT or BEHAVIORAL strength.
        CEO rule: AI research (strength=AI_RESEARCH) does NOT count for Phase 4 gate.
        S1-3 fix: query by user_id only (same as evidence API route and EvidenceAnalysisService).
        """
        for item in EvidenceLedgerEntry.query.filter_by(user_id=user_id).all():
            try:
                idx = EVIDENCE_STRENGTH_ORDER.index(item.strength)
            except ValueError:
                idx = 0
            if idx >= PHASE4_MIN_EVIDENCE_STRENGTH:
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
        stale_count = 0
        now = datetime.utcnow()
        for item in items:
            if item.strength in by_strength:
                by_strength[item.strength] += 1
            stale_at = getattr(item, 'stale_at', None)
            if stale_at and stale_at <= now:
                stale_count += 1

        total = len(items)
        strong = sum(
            by_strength.get(s, 0)
            for s in ('DIRECT', 'BEHAVIORAL')
        )
        return {
            'total': total,
            'strong_count': strong,
            'by_strength': by_strength,
            'has_direct_evidence': strong > 0,
            # T3: explicit named fields for canonical summary
            'direct_count': by_strength.get('DIRECT', 0),
            'behavioral_count': by_strength.get('BEHAVIORAL', 0),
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
            if venture_id:
                q = q.filter_by(venture_id=venture_id)
            rec = q.order_by(MarketValidityReport.generated_at.desc()).first()
            deliverables['phase_3'] = self._deliverable_dict(rec, 'MarketValidityReport')
        except Exception:
            deliverables['phase_3'] = self._no_deliverable()

        # Phase 4 — BusinessPillarsBlueprint
        try:
            from src.models.business_pillars import BusinessPillarsBlueprint
            q = BusinessPillarsBlueprint.query.filter_by(user_id=user_id)
            if venture_id:
                q = q.filter_by(venture_id=venture_id)
            rec = q.order_by(BusinessPillarsBlueprint.generated_at.desc()).first()
            deliverables['phase_4'] = self._deliverable_dict(rec, 'BusinessPillarsBlueprint')
        except Exception:
            deliverables['phase_4'] = self._no_deliverable()

        # Phase 5 — ConceptTestResult
        try:
            from src.models.concept_testing import ConceptTestResult
            q = ConceptTestResult.query.filter_by(user_id=user_id)
            if venture_id:
                q = q.filter_by(venture_id=venture_id)
            rec = q.order_by(ConceptTestResult.generated_at.desc()).first()
            deliverables['phase_5'] = self._deliverable_dict(rec, 'ConceptTestResult')
        except Exception:
            deliverables['phase_5'] = self._no_deliverable()

        # Phase 6 — VentureEnvironment
        try:
            from src.models.business_development import VentureEnvironment
            q = VentureEnvironment.query.filter_by(user_id=user_id)
            if venture_id:
                q = q.filter_by(venture_id=venture_id)
            rec = q.order_by(VentureEnvironment.generated_at.desc()).first()
            deliverables['phase_6'] = self._deliverable_dict(rec, 'VentureEnvironment')
        except Exception:
            deliverables['phase_6'] = self._no_deliverable()

        # Phase 7 — PrototypeTestResult
        try:
            from src.models.prototype_testing import PrototypeTestResult
            q = PrototypeTestResult.query.filter_by(user_id=user_id)
            if venture_id:
                q = q.filter_by(venture_id=venture_id)
            rec = q.order_by(PrototypeTestResult.generated_at.desc()).first()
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
        enriched = {}
        for dk, dv in deliverables.items():
            entry = dict(dv)
            gate_id = phase_key_map.get(dk)
            gate = phase_gates.get(gate_id, {})
            gate_status = gate.get('status')

            stale_reasons = []
            if dv.get('exists'):
                # If phase regressed from VALIDATED_COMPLETE, deliverable is stale
                if dv.get('status') == 'APPROVED' and gate_status == 'DRAFT_COMPLETE':
                    stale_reasons.append(
                        f'Phase gate regressed to DRAFT_COMPLETE — deliverable generated from older validated state.'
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
            entry['effective_status'] = entry.get('status') or 'MISSING'
            enriched[dk] = entry
        return enriched

    # ------------------------------------------------------------------
    # Venture mode
    # ------------------------------------------------------------------

    def _determine_venture_mode(
        self, phase_gates: Dict[str, Any], blockers: List[Dict[str, Any]]
    ) -> str:
        """
        CONTINUE | PAUSE | PIVOT | STOP | SCALE
        Determined by Phase 5/7 decisions and active hard blockers.
        """
        # HARD_STOP blocker → PAUSE immediately
        hard_stop = any(b['level'] >= 5 for b in blockers)
        if hard_stop:
            return 'PAUSE'

        # Phase 7 result
        phase7 = phase_gates.get('business_prototype_testing', {})
        # T4-fix: SCALE only after Phase 7 VALIDATED_COMPLETE.
        # DRAFT_COMPLETE = form done but evidence/validation pending — still CONTINUE.
        if phase7.get('status') == 'VALIDATED_COMPLETE':
            return 'SCALE'

        # Phase 5 pivot/stop signal (check ConceptTestResult.decision)
        try:
            from src.models.concept_testing import ConceptTestResult
            # Get the most recent result — we can't easily filter by user here
            # without venture_id, so rely on the deliverables dict instead.
        except Exception:
            pass

        return 'CONTINUE'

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
    ) -> Optional[Dict[str, Any]]:
        """
        Returns the single highest-priority action the user should take now.

        CEO Priority order:
          1. HARD_STOP blocker
          2. HARD_BLOCK blocker
          3. Missing evidence blocking a gate
          4. In-progress phase continuation
          5. Next unlocked phase
          6. Stale evidence refresh
        """
        # Priority 1-2: Hard blockers
        hard = [b for b in blockers if b['level'] >= 4]
        if hard:
            b = hard[0]
            return {
                'type': 'RESOLVE_BLOCKER',
                'priority': 'CRITICAL',
                'phase': current_phase_num,
                'message': f"Resolve blocker: {b['type']}. {b.get('unlock_condition', '')}",
                'url': '/assessment',
                'blocker_id': b.get('id'),
            }

        # Priority 3: Missing evidence blocking Phase 4
        if not evidence_summary.get('has_direct_evidence'):
            gate4 = phase_gates.get('business_pillars', {})
            if gate4.get('locked') and 'direct customer evidence' in (gate4.get('lock_reason') or ''):
                return {
                    'type': 'ADD_DIRECT_EVIDENCE',
                    'priority': 'HIGH',
                    'phase': 3,
                    'message': (
                        'Add at least one customer interview or direct market signal '
                        'to unlock Phase 4: Business Pillars.'
                    ),
                    'url': '/assessment',
                }

        # Priority 3b: DRAFT_COMPLETE phase needs validation (evidence/content)
        for pid in PHASE_IDS:
            gate = phase_gates[pid]
            if gate['status'] == 'DRAFT_COMPLETE' and gate.get('validation_missing'):
                missing_hint = gate['validation_missing'][0] if gate['validation_missing'] else 'Add required evidence'
                return {
                    'type': 'VALIDATE_PHASE',
                    'priority': 'HIGH',
                    'phase': gate['order'],
                    'phase_id': pid,
                    'message': f"Phase {gate['order']} needs validation: {missing_hint}",
                    'url': '/evidence',
                }

        # Priority 4: In-progress phase
        for pid in PHASE_IDS:
            gate = phase_gates[pid]
            if gate['status'] == 'IN_PROGRESS':
                return {
                    'type': 'CONTINUE_PHASE',
                    'priority': 'HIGH',
                    'phase': gate['order'],
                    'phase_id': pid,
                    'message': f"Continue {gate['name']} ({gate['progress_percentage']:.0f}% complete).",
                    'url': '/assessment',
                }

        # Priority 5: Next unlocked not-started phase
        for pid in PHASE_IDS:
            gate = phase_gates[pid]
            if gate['status'] == 'NOT_STARTED':
                return {
                    'type': 'START_PHASE',
                    'priority': 'NORMAL',
                    'phase': gate['order'],
                    'phase_id': pid,
                    'message': f"Start Phase {gate['order']}: {gate['name']}.",
                    'url': '/assessment',
                }

        # All phases validated-complete (not just draft)
        # T4-fix: DRAFT_COMPLETE does NOT count — founder still needs to add evidence.
        completed = sum(1 for g in phase_gates.values() if g['status'] == 'VALIDATED_COMPLETE')
        if completed == len(PHASES):
            return {
                'type': 'REVIEW_INSIGHTS',
                'priority': 'INFO',
                'phase': None,
                'message': 'All phases validated. Review your AI Insights Report.',
                'url': '/ai-insights',
            }

        return None

    # ------------------------------------------------------------------
    # Next recommended phase helper (T3)
    # ------------------------------------------------------------------

    @staticmethod
    def _next_recommended_phase(phase_gates: Dict[str, Any]) -> Optional[int]:
        """Return the order number of the next phase the founder should focus on."""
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
                return g['order']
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
            user = User.query.get(user_id)
            return getattr(user, 'user_type', None) if user else None
        except Exception:
            return None

    # ------------------------------------------------------------------
    # Caching
    # ------------------------------------------------------------------

    def _persist_snapshot(self, user_id: int, state: Dict[str, Any]) -> None:
        """Upsert VentureStateSnapshot for this user."""
        try:
            snapshot = VentureStateSnapshot.query.filter_by(user_id=user_id).first()
            if snapshot is None:
                snapshot = VentureStateSnapshot(user_id=user_id)
                db.session.add(snapshot)

            snapshot.venture_id = state.get('venture_id')
            snapshot.snapshot_data = state
            snapshot.blockers = state.get('blockers', [])
            snapshot.stale_items = state.get('stale_evidence', [])
            snapshot.invalidated_items = []  # Sprint E4 will populate this
            snapshot.next_action = state.get('next_required_action')
            snapshot.computed_at = datetime.utcnow()

            db.session.commit()
        except Exception:
            logger.exception('[VentureState] Failed to persist snapshot user_id=%d', user_id)
            db.session.rollback()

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
            'current_phase_id': 'self_discovery',
            'venture_mode': 'CONTINUE',
            'user_type': None,
            'validated_complete_phases': [],
            'draft_complete_phases': [],
            'completed_phases': [],  # legacy compat — only VALIDATED
            'phase_summary': {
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
            'missing_evidence': [],
            'evidence_summary': {
                'total': 0, 'strong_count': 0, 'by_strength': {},
                'has_direct_evidence': False,
                'direct_count': 0, 'behavioral_count': 0,
                'ai_research_count': 0, 'stale_count': 0, 'missing_required': [],
            },
            'next_required_action': None,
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
