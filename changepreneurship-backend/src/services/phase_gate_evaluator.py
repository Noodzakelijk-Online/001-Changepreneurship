"""
PhaseGateEvaluator — S1 Evidence-Based Gates
==============================================
Evaluates per-phase gate verdicts for all 7 phases.

Verdict shape:
  {
    'blocked':             bool   — True = hard block (prevents sequential unlock + BLOCKED status)
    'validated':           bool   — True = form + evidence requirements fully met (COMPLETED)
                                    False = form may be complete but missing evidence (DRAFT_COMPLETE)
    'block_level':         str|None
    'reason':              str|None
    'unlock_conditions':   list[str]
    'validation_missing':  list[str]   — what is needed to reach VALIDATED/COMPLETED
  }

Phase gate rules:
  Phase 1 — blocked = latest profile has Level 5 hard stop;
            validated = form 100% + non-hard-stop FounderReadinessProfile exists
  Phase 2 — validated = form 100% + VentureRecord exists + problem_statement + target_user_hypothesis + value_proposition
  Phase 3 — validated = form 100% + market segment + ≥1 competitor + ≥2 evidence + ≥1 DIRECT/BEHAVIORAL
  Phase 4 — direct evidence + current approved Business Pillars Blueprint
  Phase 5 — current ConceptTestResult with an explicit adoption signal
  Phase 6 — positive Phase 5 adoption + current approved VentureEnvironment
  Phase 7 — current PrototypeTestResult with scale readiness and an explicit decision

DoD: COMPLETED = compat alias for VALIDATED_COMPLETE.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------
# Verdict constructors
# --------------------------------------------------------------------------


def _validated() -> Dict[str, Any]:
    """Phase requirements fully met → COMPLETED (VALIDATED_COMPLETE)."""
    return {
        'blocked': False, 'validated': True,
        'block_level': None, 'reason': None,
        'unlock_conditions': [], 'validation_missing': [],
    }


def _draft(missing: List[str]) -> Dict[str, Any]:
    """Form complete but evidence/content requirements missing → DRAFT_COMPLETE."""
    return {
        'blocked': False, 'validated': False,
        'block_level': None, 'reason': None,
        'unlock_conditions': [], 'validation_missing': missing,
    }


def _open() -> Dict[str, Any]:
    """No verdict — caller decides status from form progress."""
    return {
        'blocked': False, 'validated': None,
        'block_level': None, 'reason': None,
        'unlock_conditions': [], 'validation_missing': [],
    }


def _error(reason: str) -> Dict[str, Any]:
    """
    P1-4: Gate check raised an exception → fail SAFE (blocked=True, validated=False).
    Prevents an exception in gate logic from accidentally unlocking/validating a phase.
    """
    return {
        'blocked': True, 'validated': False,
        'block_level': 'EVALUATION_ERROR',
        'reason': reason,
        'unlock_conditions': ['Resolve system error'],
        'validation_missing': [],
        'evaluation_error': True,
    }


def _hard_block(reason: str, unlock_conditions: list) -> Dict[str, Any]:
    return {
        'blocked': True, 'validated': False,
        'block_level': 'HARD_BLOCK',
        'reason': reason,
        'unlock_conditions': unlock_conditions,
        'validation_missing': [],
    }


class PhaseGateEvaluator:
    """
    Evaluates per-phase content/evidence/deliverable gate verdicts for all 7 phases.

    Usage (inside VentureStateService):
        evaluator = PhaseGateEvaluator()
        gate_verdicts = evaluator.evaluate_all(user_id, venture_id)
        # gate_verdicts[3] → { blocked, validated, reason, validation_missing, ... }
    """

    def evaluate_all(
        self,
        user_id: int,
        venture_id: Optional[int] = None,
    ) -> Dict[int, Dict[str, Any]]:
        """
        Evaluate gates for all 7 phases.

        Returns:
            { phase_order: gate_verdict_dict }
        """
        try:
            return {
                1: self._gate_phase1(user_id),
                2: self._gate_phase2(user_id),
                3: self._gate_phase3_market(user_id, venture_id),
                4: self._gate_phase4_evidence(user_id, venture_id),
                5: self._gate_phase5_concept_test(user_id, venture_id),
                6: self._gate_phase6_environment(user_id, venture_id),
                7: self._gate_phase7_prototype_test(user_id, venture_id),
            }
        except Exception as exc:
            logger.error(
                '[PhaseGateEvaluator] evaluate_all failed '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            # P1-4: fail SAFE — an exception must NOT unlock phases
            _e = _error('Gate evaluation system error — phases locked until resolved')
            return {1: _e, 2: _e, 3: _e, 4: _e, 5: _e, 6: _e, 7: _e}

    # ------------------------------------------------------------------
    # Phase 1 — readiness self-assessment
    # ------------------------------------------------------------------

    def _gate_phase1(self, user_id: int) -> Dict[str, Any]:
        """
        Phase 1 VALIDATED_COMPLETE requires:
          1. Form is 100% complete (handled upstream in VentureStateService)
          2. FounderReadinessProfile record exists (bridge must have created it)
          3. The latest profile has no active Level 5 hard stop

        If form complete but FounderReadinessProfile missing → DRAFT_COMPLETE.
        A current hard stop blocks Phase 1 and therefore every later phase until
        a replacement assessment produces a non-hard-stop latest profile.
        Note: the FounderReadinessProfile is created by POST /phase1/submit, which
        should be triggered when the assessment form is submitted.
        """
        missing: List[str] = []
        try:
            from src.models.founder_profile import FounderReadinessProfile
            from src.services.phase1_rule_engine import LEVEL_HARD_STOP

            profile = FounderReadinessProfile.query.filter_by(
                user_id=user_id, is_latest=True
            ).first()
            if not profile:
                missing.append(
                    'Founder Readiness Profile not generated — submit the Phase 1 assessment to create it'
                )
            else:
                blockers = profile.get_active_blockers()
                if not isinstance(blockers, list):
                    blockers = []
                hard_stop_blockers = [
                    blocker
                    for blocker in blockers
                    if (
                        isinstance(blocker, dict)
                        and type(blocker.get('severity')) is int
                        and blocker['severity'] == LEVEL_HARD_STOP
                    )
                ]
                if profile.has_hard_stop() or hard_stop_blockers:
                    blocker = hard_stop_blockers[0] if hard_stop_blockers else {}
                    reason = blocker.get('reason')
                    if not isinstance(reason, str) or not reason.strip():
                        reason = (
                            'Phase 1 has an active critical blocker. '
                            'Resolve it before continuing.'
                        )
                    unlock_condition = blocker.get('unlock_condition')
                    if (
                        not isinstance(unlock_condition, str)
                        or not unlock_condition.strip()
                    ):
                        unlock_condition = (
                            'Submit an updated Phase 1 assessment after resolving '
                            'the critical blocker.'
                        )
                    return _hard_block(reason, [unlock_condition])
        except Exception:
            logger.warning(
                '[PhaseGateEvaluator] Phase 1 profile check failed for user_id=%d, failing safe',
                user_id,
            )
            return _error('Phase 1 gate check error — verify your Phase 1 assessment is complete')

        if missing:
            return _draft(missing)
        return _validated()

    # ------------------------------------------------------------------
    # Phase 2 — idea discovery
    # ------------------------------------------------------------------

    def _gate_phase2(self, user_id: int) -> Dict[str, Any]:
        """
        Phase 2 VALIDATED_COMPLETE requires:
          1. Form is 100% complete (handled upstream)
          2. VentureRecord exists (bridge must have created it from the assessment)
          3. problem_statement is filled in
          4. target_user_hypothesis is filled in
          5. value_proposition is filled in

        If form complete but artifact/fields missing → DRAFT_COMPLETE with explanation.
        The bridge in _auto_bridge_pipeline creates the VentureRecord on completion;
        if it failed or QIDs didn't match, these fields may be empty.
        """
        missing: List[str] = []
        try:
            from src.models.venture_record import VentureRecord
            venture = VentureRecord.query.filter_by(
                user_id=user_id, is_active=True
            ).order_by(VentureRecord.version.desc()).first()

            if not venture:
                missing.append(
                    'Venture record not created — your idea discovery responses need to be synced'
                )
            else:
                if not (venture.problem_statement or '').strip():
                    missing.append('Problem statement not captured from assessment responses')
                if not (venture.target_user_hypothesis or '').strip():
                    missing.append('Target customer hypothesis not captured from assessment responses')
                if not (venture.value_proposition or '').strip():
                    missing.append('Value proposition not captured from assessment responses')
        except Exception:
            logger.warning(
                '[PhaseGateEvaluator] Phase 2 venture check failed for user_id=%d, failing safe',
                user_id,
            )
            return _error('Phase 2 gate check error — verify your idea discovery responses are synced')

        if missing:
            return _draft(missing)
        return _validated()

    # ------------------------------------------------------------------
    # Phase 3 — market research (S1: evidence-based gate)
    # ------------------------------------------------------------------

    def _gate_phase3_market(
        self, user_id: int, venture_id: Optional[int]
    ) -> Dict[str, Any]:
        """
        Phase 3 VALIDATED_COMPLETE (COMPLETED) requires ALL of:
          1. market segment defined (MarketContext.target_segment not empty)
          2. ≥1 competitor entry (CompetitorEntry)
          3. ≥2 evidence items (EvidenceLedgerEntry)
          4. ≥1 DIRECT or BEHAVIORAL evidence
        Missing any = DRAFT_COMPLETE.
        """
        missing: List[str] = []

        try:
            from src.models.market_research import MarketContext, CompetitorEntry
            from src.models.ecosystem import EvidenceLedgerEntry
            # 1. Market segment
            ctx = MarketContext.query.filter_by(user_id=user_id).first()
            segment = (ctx.target_segment or '').strip() if ctx else ''
            if not segment:
                missing.append('Define your target market segment')

            # 2. Competitor entry
            comp_count = CompetitorEntry.query.filter_by(user_id=user_id).count()
            if comp_count < 1:
                missing.append('Add at least 1 competitor or alternative to your landscape')

            # 3. Evidence count + strength
            evidence_items = EvidenceLedgerEntry.query.filter_by(user_id=user_id).all()
            fresh_evidence_items = [e for e in evidence_items if not e.is_stale]
            evidence_count = len(fresh_evidence_items)
            if evidence_count < 2:
                missing.append(
                    f'Add at least 2 evidence items (you have {evidence_count})'
                )
            direct_count = sum(
                1 for e in fresh_evidence_items if e.counts_for_direct_gate
            )
            if direct_count < 1:
                missing.append(
                    'Add at least 1 DIRECT or BEHAVIORAL evidence '
                    '(customer interview, survey, pre-order, LOI)'
                )

        except Exception:
            logger.warning(
                '[PhaseGateEvaluator] Phase 3 market check failed for user_id=%d, failing safe',
                user_id,
            )
            return _error('Phase 3 gate check error — verify your market validation data')

        if missing:
            return _draft(missing)
        return _validated()

    # ------------------------------------------------------------------
    # Phase 4 — evidence gate
    # ------------------------------------------------------------------

    def _gate_phase4_evidence(
        self, user_id: int, venture_id: Optional[int]
    ) -> Dict[str, Any]:
        """
        Phase 4 requires ≥1 DIRECT or BEHAVIORAL evidence and the active venture's
        approved Business Pillars Blueprint. EvidenceAnalysisService reads from
        EvidenceLedgerEntry only.

        AI research (AI_RESEARCH strength) does NOT count.
        """
        missing: List[str] = []
        try:
            sustainment_block = self._check_sustainment_gate(user_id, venture_id, 4)
            if sustainment_block is not None:
                return sustainment_block

            from src.services.evidence_analysis_service import EvidenceAnalysisService
            dist = EvidenceAnalysisService().strength_distribution(user_id)
            if not dist['has_direct']:
                return _hard_block(
                    reason=(
                        'Phase 4 requires at least one direct customer evidence. '
                        'AI research alone is not sufficient for Phase 4 unlock.'
                    ),
                    unlock_conditions=[
                        'Add at least 1 evidence item with strength DIRECT or BEHAVIORAL',
                        'Examples: customer interview, paid pre-order, signed LOI, pilot sign-up, survey',
                    ],
                )

            from src.models.business_pillars import BusinessPillarsBlueprint
            blueprint = None
            if venture_id is not None:
                blueprint = (
                    BusinessPillarsBlueprint.query
                    .filter_by(user_id=user_id, venture_id=venture_id)
                    .order_by(BusinessPillarsBlueprint.generated_at.desc())
                    .first()
                )
            if (not blueprint or blueprint.invalidated_at is not None
                    or blueprint.deliverable_status != 'APPROVED'):
                missing.append('Generate and approve the current venture Business Pillars Blueprint')
        except Exception:
            logger.warning(
                '[PhaseGateEvaluator] evidence check failed for user_id=%d, failing safe',
                user_id,
            )
            return _error('Phase 4 gate check error — verify your evidence items are saved')

        return _draft(missing) if missing else _validated()

    # ------------------------------------------------------------------
    # Phase 5 — Product concept test result
    # ------------------------------------------------------------------

    def _gate_phase5_concept_test(
        self, user_id: int, venture_id: Optional[int]
    ) -> Dict[str, Any]:
        """
        Phase 5 is complete only when the current venture has a generated concept-test
        result with an explicit outcome (including NONE). NONE records a completed
        test but the Phase 6 gate still prevents proceeding without adoption.
        """
        try:
            sustainment_block = self._check_sustainment_gate(user_id, venture_id, 5)
            if sustainment_block is not None:
                return sustainment_block

            from src.models.concept_testing import ConceptTestResult
            result = None
            if venture_id is not None:
                result = (
                    ConceptTestResult.query
                    .filter_by(user_id=user_id, venture_id=venture_id)
                    .order_by(ConceptTestResult.generated_at.desc())
                    .first()
                )
            if (result and result.invalidated_at is None
                    and result.adoption_signal in {'STRONG', 'MODERATE', 'WEAK', 'NONE'}):
                return _validated()
        except Exception:
            logger.warning(
                '[PhaseGateEvaluator] Phase 5 concept-test check failed for user_id=%d, failing safe',
                user_id,
            )
            return _error('Phase 5 gate check error — verify your Product Concept Test Result')

        return _draft(['Complete the current venture Product Concept Test Result with an adoption signal'])

    # ------------------------------------------------------------------
    # Phase 6 — Personalized Venture Environment
    # ------------------------------------------------------------------

    def _gate_phase6_environment(
        self, user_id: int, venture_id: Optional[int]
    ) -> Dict[str, Any]:
        """
        Phase 6 requires a positive, approved Phase 5 test and the current venture's
        reviewed environment with an explicit decision.
        """
        try:
            sustainment_block = self._check_sustainment_gate(user_id, venture_id, 6)
            if sustainment_block is not None:
                return sustainment_block

            concept = None
            env = None
            if venture_id is not None:
                from src.models.concept_testing import ConceptTestResult
                concept = (
                    ConceptTestResult.query
                    .filter_by(user_id=user_id, venture_id=venture_id)
                    .order_by(ConceptTestResult.generated_at.desc())
                    .first()
                )
                from src.models.business_development import VentureEnvironment
                env = (
                    VentureEnvironment.query
                    .filter_by(user_id=user_id, venture_id=venture_id)
                    .order_by(VentureEnvironment.generated_at.desc())
                    .first()
                )
            if (concept and concept.invalidated_at is None
                    and concept.adoption_signal in {'STRONG', 'MODERATE', 'WEAK'}
                    and env and env.invalidated_at is None
                    and env.deliverable_status == 'APPROVED'
                    and bool(env.decision)):
                return _validated()
        except Exception:
            logger.warning(
                '[PhaseGateEvaluator] Phase 6 adoption check failed for user_id=%d, failing safe',
                user_id,
            )
            return _error('Phase 6 gate check error — verify your adoption evidence and Venture Environment')

        if (concept and concept.invalidated_at is None
                and concept.adoption_signal == 'NONE'):
            return _hard_block(
                reason='Phase 6 requires a positive Phase 5 adoption signal. The concept needs revision or a new test.',
                unlock_conditions=['Revise the concept and complete a new test with a positive adoption signal'],
            )
        return _draft(['Approve a positive Phase 5 concept-test result and the current venture environment'])

    # ------------------------------------------------------------------
    # Phase 7 — Business Prototype Test Report
    # ------------------------------------------------------------------

    def _gate_phase7_prototype_test(
        self, user_id: int, venture_id: Optional[int]
    ) -> Dict[str, Any]:
        """
        Phase 7 completes only when the current venture has an approved Phase 6
        environment and a prototype report with scale readiness and a recognized decision.
        """
        try:
            sustainment_block = self._check_sustainment_gate(user_id, venture_id, 7)
            if sustainment_block is not None:
                return sustainment_block

            env = result = None
            if venture_id is not None:
                from src.models.business_development import VentureEnvironment
                env = (
                    VentureEnvironment.query
                    .filter_by(user_id=user_id, venture_id=venture_id)
                    .order_by(VentureEnvironment.generated_at.desc())
                    .first()
                )
                from src.models.prototype_testing import PrototypeTestResult
                result = (
                    PrototypeTestResult.query
                    .filter_by(user_id=user_id, venture_id=venture_id)
                    .order_by(PrototypeTestResult.generated_at.desc())
                    .first()
                )
            valid_decisions = {
                'SCALE_CAREFULLY', 'FIX_OPERATIONS', 'REVISE_PRICING',
                'REVISE_CUSTOMER', 'REVISE_PRODUCT', 'SEEK_FUNDING',
                'REMAIN_STABLE', 'PIVOT', 'PAUSE', 'STOP',
            }
            if (env and env.invalidated_at is None
                    and env.deliverable_status == 'APPROVED' and bool(env.decision)
                    and result and result.invalidated_at is None
                    and bool(result.scale_readiness)
                    and result.decision in valid_decisions):
                return _validated()
        except Exception:
            logger.warning(
                '[PhaseGateEvaluator] Phase 7 environment check failed for user_id=%d, failing safe',
                user_id,
            )
            return _error('Phase 7 gate check error — verify your Business Prototype Test Report')

        return _draft(['Approve the current venture environment and complete a prototype test report'])

    def _check_sustainment_gate(
        self,
        user_id: int,
        venture_id: Optional[int],
        phase_order: int,
    ) -> Optional[Dict[str, Any]]:
        """Enforce longitudinal enablement blockers on Phase 4-7 gates."""
        from src.services.human_enablement_service import HumanEnablementService

        blocker = HumanEnablementService().evaluate_gate_sustainment_blockers(
            user_id=user_id,
            venture_id=venture_id,
            phase_order=phase_order,
        )
        if blocker:
            return _hard_block(
                reason=blocker['reason'],
                unlock_conditions=blocker['unlock_conditions'],
            )
        return None
