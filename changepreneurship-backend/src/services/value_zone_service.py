"""
ValueZoneService — S2 Evidence-Based Value Zone
================================================
Deterministic computation of founder / idea / market intersection.

Status hierarchy (weakest to strongest):
  NOT_MAPPED          — no Phase 1 or Phase 2 data
  PARTIALLY_MAPPED    — some base phases done, core data missing
  MAPPED_UNVALIDATED  — P1+P2 done, no direct/behavioral market evidence
  ACTIVE_VALIDATED    — all dimensions mapped, direct evidence exists
  CONFLICTED          — Phase 7 STOP/PIVOT/PAUSE (overrides most)
  STALE               — key evidence stale
  BLOCKED             — hard blocker (level≥4) in VentureState

Hard limits (forced status caps):
  - no direct/behavioral evidence → max MAPPED_UNVALIDATED
  - no target_user_hypothesis     → max PARTIALLY_MAPPED
  - Phase 7 STOP/PIVOT/PAUSE      → CONFLICTED
  - active hard blocker (level≥4) → BLOCKED

Dimension weights (sum to 1.0):
  founder_strengths      0.15
  constraint_risk        0.10
  motivation_durability  0.10
  founder_idea_fit       0.15
  founder_market_fit     0.20
  market_demand          0.25
  execution_feasibility  0.05
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Evidence strength → score contribution (0-100).
# AI_RESEARCH can inform but never validates alone — same numeric weight as DESK_RESEARCH
# so the gap analysis keeps requiring direct evidence.
EVIDENCE_STRENGTH_SCORES: Dict[str, int] = {
    'BELIEF': 0,
    'OPINION': 10,
    'DESK_RESEARCH': 25,
    'AI_RESEARCH': 30,
    'INDIRECT': 50,
    'DIRECT': 75,
    'BEHAVIORAL': 90,
}

DIMENSION_WEIGHTS: Dict[str, float] = {
    'founder_strengths': 0.15,
    'constraint_risk': 0.10,
    'motivation_durability': 0.10,
    'founder_idea_fit': 0.15,
    'founder_market_fit': 0.20,
    'market_demand': 0.25,
    'execution_feasibility': 0.05,
}

# T2: evidence that can validate vs evidence that only informs
CAN_VALIDATE_STRENGTHS: frozenset = frozenset({'DIRECT', 'BEHAVIORAL'})
INFORMING_ONLY_STRENGTHS: frozenset = frozenset({'AI_RESEARCH', 'DESK_RESEARCH', 'INDIRECT', 'OPINION'})

_DONE = ('VALIDATED_COMPLETE', 'DRAFT_COMPLETE')


def _level_to_score(level: Optional[int]) -> int:
    """
    Convert FounderReadinessProfile level (0=Healthy → 5=HardStop) to 0-100 score.
    Inverted: Healthy=100, HardStop=0.
    Returns 0 if level is None — missing data is worst-case, not neutral (T3).
    """
    if level is None:
        return 0
    return max(0, 100 - level * 20)


class ValueZoneService:
    """Compute value zone status, score, and dimension breakdown for a user."""

    def compute(self, user_id: int) -> Dict[str, Any]:
        try:
            return self._build(user_id)
        except Exception as exc:
            logger.error(
                '[ValueZone] compute failed user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            return self._empty(user_id)

    # ------------------------------------------------------------------
    # Internal build
    # ------------------------------------------------------------------

    def _build(self, user_id: int) -> Dict[str, Any]:
        from src.services.venture_state_service import VentureStateService
        from src.models.venture_record import VentureRecord
        from src.models.ecosystem import EvidenceLedgerEntry
        from src.models.market_research import MarketContext
        from src.models.founder_profile import FounderReadinessProfile

        state = VentureStateService().get_or_compute(user_id)
        phase_gates = state.get('phase_gates', {})
        blockers = state.get('blockers', [])
        evidence_summary = state.get('evidence_summary', {})
        venture_id = state.get('venture_id')

        founder_profile = FounderReadinessProfile.query.filter_by(
            user_id=user_id, is_latest=True
        ).first()

        venture = (
            VentureRecord.query
            .filter_by(user_id=user_id, is_active=True)
            .order_by(VentureRecord.version.desc())
            .first()
        )

        market_ctx = MarketContext.query.filter_by(user_id=user_id).first()

        evidence_items = EvidenceLedgerEntry.query.filter_by(user_id=user_id).all()

        phase7_decision = self._get_phase7_decision(user_id, venture_id)

        # --- Dimensions ---
        dimensions = [
            self._dim_founder_strengths(founder_profile, phase_gates),
            self._dim_constraints(founder_profile, phase_gates),
            self._dim_motivation(founder_profile, phase_gates),
            self._dim_founder_idea_fit(founder_profile, venture, phase_gates),
            self._dim_founder_market_fit(founder_profile, market_ctx, phase_gates),
            self._dim_market_demand(evidence_items, evidence_summary, market_ctx, phase_gates),
            self._dim_execution(phase_gates, state),
        ]

        score = round(sum(DIMENSION_WEIGHTS[d['id']] * d['score'] for d in dimensions))

        # T1 — extract fit + demand scores before status derivation so they gate ACTIVE_VALIDATED
        dim_idea_fit = next(d for d in dimensions if d['id'] == 'founder_idea_fit')
        dim_market_fit = next(d for d in dimensions if d['id'] == 'founder_market_fit')
        dim_market_demand = next(d for d in dimensions if d['id'] == 'market_demand')
        idea_fit_ok = dim_idea_fit['score'] >= 60
        market_fit_ok = dim_market_fit['score'] >= 60
        market_evidence_ok = dim_market_demand['score'] >= 60

        # Surface human-readable reasons blocking ACTIVE_VALIDATED (T1)
        fit_blocks_active: List[str] = []
        if not idea_fit_ok:
            fit_blocks_active.append(
                f"Founder-idea fit too weak ({dim_idea_fit['score']}/100, need \u226560)"
            )
        if not market_fit_ok:
            fit_blocks_active.append(
                f"Founder-market fit too weak ({dim_market_fit['score']}/100, need \u226560)"
            )
        if not market_evidence_ok:
            fit_blocks_active.append(
                f"Market evidence score too low ({dim_market_demand['score']}/100, need \u226560)"
            )

        # --- Status derivation ---
        has_direct = evidence_summary.get('has_direct_evidence', False)
        has_target = bool(venture and venture.target_user_hypothesis)
        has_p1 = phase_gates.get('self_discovery', {}).get('status') in _DONE
        has_p2 = phase_gates.get('idea_discovery', {}).get('status') in _DONE
        # Phase 3 must reach VALIDATED_COMPLETE (not just DRAFT_COMPLETE) before
        # the venture can be treated as ACTIVE_VALIDATED.
        has_p3_validated = (
            phase_gates.get('market_research', {}).get('status') == 'VALIDATED_COMPLETE'
        )

        hard_blocker = any(b.get('level', 0) >= 4 for b in blockers)
        stale_evidence = state.get('stale_evidence', [])

        if phase7_decision in ('STOP', 'PIVOT', 'PAUSE'):
            status = 'CONFLICTED'
        elif hard_blocker:
            status = 'BLOCKED'
        elif not has_p1 and not has_p2:
            status = 'NOT_MAPPED'
        elif not has_p1 or not has_p2 or not has_target:
            status = 'PARTIALLY_MAPPED'
        elif not has_direct or not has_p3_validated:
            # DRAFT_COMPLETE alone (no VALIDATED_COMPLETE) → cannot claim market validation
            status = 'MAPPED_UNVALIDATED'
        elif stale_evidence:
            status = 'STALE'
        elif not idea_fit_ok or not market_fit_ok or not market_evidence_ok:
            # T1: direct evidence exists but fit/demand dimensions below threshold.
            # Venture is mapped but fit is not strong enough to claim ACTIVE_VALIDATED.
            status = 'MAPPED_UNVALIDATED'
        else:
            status = 'ACTIVE_VALIDATED'

        fit_summary = {
            'founder_idea_fit': {
                'score': dim_idea_fit['score'],
                'status': (
                    'OK' if dim_idea_fit['score'] >= 60
                    else ('WEAK' if dim_idea_fit['score'] >= 35 else 'MISSING')
                ),
                'reason': dim_idea_fit['why'],
            },
            'founder_market_fit': {
                'score': dim_market_fit['score'],
                'status': (
                    'OK' if dim_market_fit['score'] >= 60
                    else ('WEAK' if dim_market_fit['score'] >= 35 else 'MISSING')
                ),
                'reason': dim_market_fit['why'],
            },
            # T1: list of reasons blocking ACTIVE_VALIDATED (empty when status is achievable)
            'blocks_active_validated': fit_blocks_active,
        }

        stale_ids = {s['id'] for s in stale_evidence}
        # T2: all evidence with can_validate flag (not just DIRECT/BEHAVIORAL)
        evidence_basis_details = [
            {
                'id': e.id,
                'strength': e.strength,
                'type': e.evidence_type,
                'description': (e.description[:200] if e.description else None),
                'stale': e.id in stale_ids or e.is_stale,
                'phase': e.phase,
                'can_validate': (
                    e.strength in CAN_VALIDATE_STRENGTHS
                    and e.id not in stale_ids
                    and not e.is_stale
                ),
            }
            for e in evidence_items
        ]
        # T2: separate views — validating (DIRECT/BEHAVIORAL) vs informing (AI/DESK/INDIRECT)
        validating_evidence = [
            e for e in evidence_basis_details if e['can_validate']
        ]
        informing_evidence = [
            e for e in evidence_basis_details if e['strength'] in INFORMING_ONLY_STRENGTHS
        ]

        return {
            'venture_id': venture_id,
            'computed_at': datetime.utcnow().isoformat(),
            'status': status,
            'score': score,
            'headline': self._headline(status, has_direct, phase7_decision),
            'dimensions': self._enrich_dimensions_with_radar(
                dimensions, evidence_items, blockers, phase_gates, status
            ),
            'fit_summary': fit_summary,
            'hard_limits': self._hard_limits(status, has_direct, hard_blocker, phase7_decision),
            'recommended_action': self._recommended_action(status, phase_gates, has_direct, has_target),
            'do_not_claim': self._do_not_claim(status),
            # T2: all evidence with can_validate flag
            'evidence_basis_details': evidence_basis_details,
            # T2: DIRECT/BEHAVIORAL only — used by UI for "validates" claims
            'validating_evidence': validating_evidence,
            # T2: AI/DESK/INDIRECT — informs but does not validate
            'informing_evidence': informing_evidence,
        }

    # ------------------------------------------------------------------
    # Dimension builders
    # ------------------------------------------------------------------

    def _dim_founder_strengths(self, profile, phase_gates: dict) -> dict:
        p1_done = phase_gates.get('self_discovery', {}).get('status') in _DONE
        if not profile or not p1_done:
            return {
                'id': 'founder_strengths',
                'label': 'Founder Strengths',
                'score': 0,
                'status': 'NOT_MAPPED',
                'source': [],
                'evidence_basis': [],
                'why': 'Complete Phase 1 Self Discovery to map your strengths.',
                'gaps': ['Complete Phase 1 — Self Discovery Assessment.'],
            }
        score = round(
            _level_to_score(profile.skills_experience_level) * 0.5
            + _level_to_score(profile.time_capacity_level) * 0.3
            + _level_to_score(profile.personal_stability_level) * 0.2
        )
        return {
            'id': 'founder_strengths',
            'label': 'Founder Strengths',
            'score': score,
            'status': 'MAPPED' if score >= 40 else 'WEAK',
            'source': ['phase1', 'founder_profile'],
            'evidence_basis': [],
            'why': 'Skills/experience, time capacity, and personal stability from Phase 1.',
            'gaps': [] if score >= 60 else ['Improve time capacity or stability before committing fully.'],
        }

    def _dim_constraints(self, profile, phase_gates: dict) -> dict:
        p1_done = phase_gates.get('self_discovery', {}).get('status') in _DONE
        if not profile or not p1_done:
            return {
                'id': 'constraint_risk',
                'label': 'Constraints / Runway',
                'score': 0,
                'status': 'NOT_MAPPED',
                'source': [],
                'evidence_basis': [],
                'why': 'Complete Phase 1 to assess financial and personal constraints.',
                'gaps': ['Complete Phase 1 — Self Discovery Assessment.'],
            }
        score = round(
            _level_to_score(profile.financial_readiness_level) * 0.6
            + _level_to_score(profile.personal_stability_level) * 0.4
        )
        return {
            'id': 'constraint_risk',
            'label': 'Constraints / Runway',
            'score': score,
            'status': (
                'OK' if score >= 60 else ('WARNING' if score >= 40 else 'HIGH_RISK')
            ),
            'source': ['phase1', 'founder_profile'],
            'evidence_basis': [],
            'why': 'Financial readiness and personal stability from Phase 1.',
            'gaps': [] if score >= 60 else ['Address financial or personal stability concerns before accelerating.'],
        }

    def _dim_motivation(self, profile, phase_gates: dict) -> dict:
        p1_done = phase_gates.get('self_discovery', {}).get('status') in _DONE
        if not profile or not p1_done:
            return {
                'id': 'motivation_durability',
                'label': 'Motivation Durability',
                'score': 0,
                'status': 'NOT_MAPPED',
                'source': [],
                'evidence_basis': [],
                'why': 'Complete Phase 1 to assess motivation quality.',
                'gaps': ['Complete Phase 1 — Self Discovery Assessment.'],
            }
        score = _level_to_score(profile.motivation_quality_level)
        return {
            'id': 'motivation_durability',
            'label': 'Motivation Durability',
            'score': score,
            'status': 'OK' if score >= 60 else ('WEAK' if score >= 35 else 'RISK'),
            'source': ['phase1', 'founder_profile'],
            'evidence_basis': [],
            'why': 'Motivation quality score from Phase 1 Self Discovery.',
            'gaps': [] if score >= 60 else ['Examine whether this is durable external-problem motivation.'],
        }

    def _dim_founder_idea_fit(self, profile, venture, phase_gates: dict) -> dict:
        p1_done = phase_gates.get('self_discovery', {}).get('status') in _DONE
        p2_done = phase_gates.get('idea_discovery', {}).get('status') in _DONE
        if not profile or not venture or not p1_done or not p2_done:
            gaps = []
            if not p1_done:
                gaps.append('Complete Phase 1 — Self Discovery.')
            if not p2_done:
                gaps.append('Complete Phase 2 — Idea Discovery.')
            return {
                'id': 'founder_idea_fit',
                'label': 'Founder-Idea Fit',
                'score': 0,
                'status': 'NOT_MAPPED',
                'source': [],
                'evidence_basis': [],
                'why': 'Requires both Phase 1 and Phase 2.',
                'gaps': gaps,
            }
        score = (
            round(
                _level_to_score(profile.founder_idea_fit_level) * 0.5
                + _level_to_score(profile.idea_clarity_level) * 0.5
            )
            if profile.founder_idea_fit_level is not None
            else 0  # T3: missing data → 0, not 50
        )
        return {
            'id': 'founder_idea_fit',
            'label': 'Founder-Idea Fit',
            'score': score,
            'status': 'OK' if score >= 60 else ('PARTIAL' if score >= 35 else 'WEAK'),
            'source': ['phase1', 'phase2'],
            'evidence_basis': [],
            'why': 'Based on founder-idea fit dimension and idea clarity from Phase 1 + Phase 2.',
            'gaps': [] if score >= 60 else ['Revisit idea clarity and personal alignment with this problem.'],
        }

    def _dim_founder_market_fit(self, profile, market_ctx, phase_gates: dict) -> dict:
        p1_done = phase_gates.get('self_discovery', {}).get('status') in _DONE
        if not p1_done:
            return {
                'id': 'founder_market_fit',
                'label': 'Founder-Market Fit',
                'score': 0,
                'status': 'NOT_MAPPED',
                'source': [],
                'evidence_basis': [],
                'why': 'Complete Phase 1 to assess founder-market fit.',
                'gaps': ['Complete Phase 1 — Self Discovery Assessment.'],
            }
        profile_score = (
            _level_to_score(profile.founder_market_fit_level)
            if profile and profile.founder_market_fit_level is not None
            else 0  # T3: missing data → 0, not 50
        )
        market_bonus = 15 if (market_ctx and market_ctx.target_segment) else 0
        score = min(100, round(profile_score * 0.85 + market_bonus))

        p3_done = phase_gates.get('market_research', {}).get('status') in _DONE
        gaps = []
        if not p3_done:
            gaps.append('Complete Phase 3 — Market Research to strengthen this dimension.')
        if not (market_ctx and market_ctx.target_segment):
            gaps.append('Define your target segment in Phase 3.')
        return {
            'id': 'founder_market_fit',
            'label': 'Founder-Market Fit',
            'score': score,
            'status': 'OK' if score >= 60 else ('WEAK' if score >= 35 else 'MISSING'),
            'source': ['phase1', 'phase3', 'market_context'],
            'evidence_basis': [],
            'why': 'Based on founder-market fit score from Phase 1 and market context presence.',
            'gaps': gaps,
        }

    def _dim_market_demand(self, evidence_items, evidence_summary: dict, market_ctx, phase_gates: dict) -> dict:
        p3_done = phase_gates.get('market_research', {}).get('status') in _DONE
        fresh_evidence_items = [e for e in evidence_items if not e.is_stale]
        if not p3_done and not fresh_evidence_items:
            return {
                'id': 'market_demand',
                'label': 'Market Demand',
                'score': 0,
                'status': 'NOT_MAPPED',
                'source': [],
                'evidence_basis': [],
                'why': 'Complete Phase 3 Market Research and add evidence to validate demand.',
                'gaps': [
                    'Complete Phase 3 — Market Research.',
                    'Add direct/behavioral evidence items.',
                ],
            }

        evidence_ids = [e.id for e in fresh_evidence_items]
        direct_count = sum(
            1 for e in fresh_evidence_items if e.counts_for_direct_gate
        )
        ai_only = (
            len(fresh_evidence_items) > 0
            and all(
                e.strength in ('AI_RESEARCH', 'BELIEF', 'OPINION')
                for e in fresh_evidence_items
            )
        )

        total_score = sum(
            EVIDENCE_STRENGTH_SCORES.get(e.strength, 0)
            for e in fresh_evidence_items
        )
        avg_score = (
            min(90, round(total_score / len(fresh_evidence_items)))
            if fresh_evidence_items
            else 0
        )

        if market_ctx and market_ctx.target_segment:
            avg_score = min(100, avg_score + 10)
        if market_ctx and market_ctx.willingness_to_pay:
            avg_score = min(100, avg_score + 5)

        gaps = []
        if direct_count == 0:
            gaps.append('Add at least 1 DIRECT customer interview or BEHAVIORAL signal.')
        if not (market_ctx and market_ctx.target_segment):
            gaps.append('Define target segment in Phase 3.')
        if ai_only:
            gaps.append('AI research alone cannot validate market demand. Add direct evidence.')

        return {
            'id': 'market_demand',
            'label': 'Market Demand',
            'score': avg_score,
            'status': (
                'VALIDATED' if direct_count >= 2
                else ('PARTIAL' if direct_count >= 1 else 'UNVALIDATED')
            ),
            'source': ['phase3', 'evidence_ledger'],
            'evidence_basis': evidence_ids,
            'why': (
                f'{len(fresh_evidence_items)} fresh evidence item(s); '
                f'{direct_count} direct/behavioral.'
            ),
            'gaps': gaps,
        }

    def _dim_execution(self, phase_gates: dict, state: dict) -> dict:
        done_phases = sum(
            1
            for pid in (
                'business_pillars',
                'product_concept_testing',
                'business_development',
                'business_prototype_testing',
            )
            if phase_gates.get(pid, {}).get('status') in _DONE
        )
        score = min(100, done_phases * 25)
        return {
            'id': 'execution_feasibility',
            'label': 'Execution Feasibility',
            'score': score,
            'status': (
                'STRONG' if score >= 75
                else ('PARTIAL' if score >= 25 else 'NOT_TESTED')
            ),
            'source': ['phase4', 'phase5', 'phase6', 'phase7'],
            'evidence_basis': [],
            'why': f'{done_phases} of 4 execution phases complete.',
            'gaps': [] if score >= 50 else ['Progress through Phases 4–7 to build execution track record.'],
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _get_phase7_decision(self, user_id: int, venture_id: Optional[int]) -> Optional[str]:
        try:
            from src.models.prototype_testing import PrototypeTestResult
            q = PrototypeTestResult.query.filter_by(user_id=user_id)
            if venture_id:
                q = q.filter_by(venture_id=venture_id)
            rec = q.order_by(PrototypeTestResult.generated_at.desc()).first()
            if not rec:
                return None
            result_data = getattr(rec, 'result_data', {}) or {}
            return result_data.get('decision') or getattr(rec, 'decision', None)
        except Exception:
            logger.warning('[ValueZone] phase7 lookup failed user_id=%d', user_id)
            return None

    def _headline(self, status: str, has_direct: bool, phase7: Optional[str]) -> str:
        return {
            'NOT_MAPPED': 'Start Phase 1 and Phase 2 to map your Value Zone.',
            'PARTIALLY_MAPPED': 'Some dimensions mapped — complete the missing phases to continue.',
            'MAPPED_UNVALIDATED': 'Founder and idea mapped, but market validation is not strong enough yet.',
            'ACTIVE_VALIDATED': 'Value Zone active — founder fit, idea, and market demand are validated.',
            'CONFLICTED': f'Value Zone mapped but Phase 7 returned {phase7 or "a conflict"} — venture needs review.',
            'STALE': 'Key evidence is stale — refresh your market research.',
            'BLOCKED': 'A hard blocker is preventing responsible progress.',
        }.get(status, 'Value Zone status unknown.')

    def _hard_limits(
        self, status: str, has_direct: bool, has_blocker: bool, phase7: Optional[str]
    ) -> List[Dict[str, Any]]:
        limits: List[Dict[str, Any]] = []
        if not has_direct and status not in ('NOT_MAPPED', 'PARTIALLY_MAPPED', 'BLOCKED'):
            limits.append({
                'type': 'MARKET_EVIDENCE_REQUIRED',
                'reason': (
                    'Direct/behavioral evidence is required before this venture '
                    'can be treated as market-validated.'
                ),
                'blocks': ['ACTIVE_VALIDATED', 'investor-ready claims', 'product scaling decisions'],
            })
        if phase7 in ('STOP', 'PIVOT', 'PAUSE'):
            limits.append({
                'type': 'PHASE7_VIABILITY_CONFLICT',
                'reason': f'Phase 7 returned {phase7}. Investigate prototype failures before continuing.',
                'blocks': ['ACTIVE_VALIDATED', 'next phase unlock'],
            })
        if has_blocker:
            limits.append({
                'type': 'HARD_BLOCKER_ACTIVE',
                'reason': 'An unresolved hard blocker prevents progress.',
                'blocks': ['all forward progress'],
            })
        return limits

    def _recommended_action(
        self, status: str, phase_gates: dict, has_direct: bool, has_target: bool
    ) -> Dict[str, Any]:
        if status == 'NOT_MAPPED':
            return {
                'type': 'START_PHASE_1',
                'label': 'Start Self Discovery Assessment',
                'path': '/assessment/self-discovery-assessment',
                'reason': 'Phase 1 maps your strengths, constraints, and readiness.',
            }
        if status == 'PARTIALLY_MAPPED':
            if phase_gates.get('self_discovery', {}).get('status') not in _DONE:
                return {
                    'type': 'COMPLETE_PHASE_1',
                    'label': 'Complete Phase 1 — Self Discovery',
                    'path': '/assessment/self-discovery-assessment',
                    'reason': 'Phase 1 is not yet complete.',
                }
            return {
                'type': 'COMPLETE_PHASE_2',
                'label': 'Complete Phase 2 — Idea Discovery',
                'path': '/assessment/idea-discovery',
                'reason': 'Phase 2 defines your problem, target customer, and value proposition.',
            }
        if not has_direct:
            return {
                'type': 'ADD_DIRECT_EVIDENCE',
                'label': 'Add direct customer evidence',
                'path': '/evidence-ledger',
                'reason': (
                    'Direct or behavioral evidence from real customers is the fastest way '
                    'to validate your market and unlock Value Zone.'
                ),
            }
        if status == 'CONFLICTED':
            return {
                'type': 'REVIEW_PHASE7_RESULTS',
                'label': 'Review Phase 7 results and prototype findings',
                'path': '/assessment/business-prototype-testing',
                'reason': 'Phase 7 returned a conflict decision. Address the identified issues.',
            }
        return {
            'type': 'COMPLETE_MARKET_RESEARCH',
            'label': 'Complete Market Research',
            'path': '/assessment/market-research',
            'reason': 'Market Research strengthens your Value Zone evidence base.',
        }

    def _do_not_claim(self, status: str) -> List[str]:
        claims = []
        if status not in ('ACTIVE_VALIDATED',):
            claims.append('Do not claim this venture is market-validated.')
        if status in ('NOT_MAPPED', 'PARTIALLY_MAPPED', 'MAPPED_UNVALIDATED'):
            claims.append('Do not generate investor-ready language yet.')
        return claims

    # ------------------------------------------------------------------
    # P8-2: Market-fit radar dimension enrichment
    # ------------------------------------------------------------------

    def _enrich_dimensions_with_radar(
        self,
        dimensions: List[dict],
        evidence_items: list,
        blockers: list,
        phase_gates: dict,
        status: str,
    ) -> List[dict]:
        """
        P8-2: For each dimension, add radar fields:
          - evidence_basis: list of relevant evidence IDs and strengths
          - weakest_missing_proof: what's missing to improve the score
          - related_assumptions: phase keys where assumptions need validation
          - related_risks: blocker descriptions linked to this dimension
          - what_improves_score: deterministic human-readable improvement action
          - what_not_to_claim_yet: guard against premature claims for this dimension
        """
        fresh_evidence_items = [e for e in evidence_items if not e.is_stale]
        has_direct = any(e.counts_for_direct_gate for e in fresh_evidence_items)

        # Static dimension-to-phase mapping for evidence + assumptions
        _dim_phase = {
            'founder_strengths': 1,
            'constraints': 1,
            'motivation': 1,
            'founder_idea_fit': 2,
            'founder_market_fit': 3,
            'market_demand': 3,
            'execution': 4,
        }
        _dim_claim_guards = {
            'founder_strengths': (
                'Do not claim expertise in an area without Phase 1 VALIDATED_COMPLETE'
                if phase_gates.get('self_discovery', {}).get('status') != 'VALIDATED_COMPLETE'
                else None
            ),
            'market_demand': (
                'Do not claim market demand is validated without DIRECT or BEHAVIORAL evidence'
                if not has_direct else None
            ),
            'founder_market_fit': (
                'Do not claim market fit from desk research or AI research alone'
                if not has_direct else None
            ),
            'execution': (
                'Do not claim business is ready to scale without Phase 4 VALIDATED_COMPLETE'
                if phase_gates.get('business_pillars', {}).get('status') != 'VALIDATED_COMPLETE'
                else None
            ),
        }
        _dim_improve = {
            'founder_strengths': 'Complete and validate Phase 1 (Self Discovery) with honest self-assessment',
            'constraints': 'Document realistic constraints in Phase 1 — time, resources, personal limits',
            'motivation': 'Confirm motivation alignment in Phase 1 assessment',
            'founder_idea_fit': 'Complete Phase 2 Idea Discovery and define your venture concept',
            'founder_market_fit': 'Add DIRECT customer evidence (interviews, pilot sign-ups) in Phase 3',
            'market_demand': 'Add DIRECT or BEHAVIORAL evidence — customer interviews, pre-orders, LOIs',
            'execution': 'Complete Phase 4 Business Pillars with validated business model components',
        }

        enriched = []
        for dim in dimensions:
            dim_id = dim.get('id', '')
            phase_num = _dim_phase.get(dim_id)

            # Evidence IDs relevant to this dimension
            ev_basis = [
                {'id': e.id, 'strength': e.strength}
                for e in fresh_evidence_items
                if (phase_num is None or e.phase == phase_num
                    or (dim_id == 'market_demand' and e.phase in (2, 3)))
            ][:5]  # cap for payload size

            # Weakest missing proof
            score = dim.get('score', 0)
            if score >= 80:
                missing_proof = None
            elif dim_id in ('market_demand', 'founder_market_fit') and not has_direct:
                missing_proof = (
                    'At least 1 DIRECT customer interview, pre-order, LOI, or pilot sign-up'
                )
            elif phase_num and phase_gates.get(
                {1: 'self_discovery', 2: 'idea_discovery', 3: 'market_research', 4: 'business_pillars'}.get(phase_num, ''), {}
            ).get('status') not in ('VALIDATED_COMPLETE',):
                gate_key = {1: 'self_discovery', 2: 'idea_discovery', 3: 'market_research', 4: 'business_pillars'}.get(phase_num, '')
                missing = phase_gates.get(gate_key, {}).get('validation_missing', [])
                missing_proof = missing[0] if missing else f'Complete Phase {phase_num} validation'
            else:
                missing_proof = None

            # Related risks from blockers
            related_risks = [
                b.get('description', '') for b in blockers
                if b.get('phase') == phase_num or phase_num is None
            ][:2]

            # What not to claim yet
            claim_guard = _dim_claim_guards.get(dim_id)
            what_not_to_claim = [claim_guard] if claim_guard else []
            if status not in ('ACTIVE_VALIDATED',) and dim_id == 'market_demand':
                what_not_to_claim.append(
                    'Do not claim this dimension validates market fit — score must reach 60'
                )

            enriched.append({
                **dim,
                # P8-2 radar fields
                'evidence_basis': ev_basis,
                'weakest_missing_proof': missing_proof,
                'related_assumptions': (
                    [{
                        'phase_key': {1: 'self_discovery', 2: 'idea_discovery',
                                      3: 'market_research', 4: 'business_pillars'}.get(phase_num),
                        'validation_missing': phase_gates.get(
                            {1: 'self_discovery', 2: 'idea_discovery',
                             3: 'market_research', 4: 'business_pillars'}.get(phase_num, ''), {}
                        ).get('validation_missing', [])[:2],
                    }]
                    if phase_num and phase_num <= 4 else []
                ),
                'related_risks': related_risks,
                'what_improves_score': _dim_improve.get(dim_id),
                'what_not_to_claim_yet': what_not_to_claim,
            })
        return enriched


    def _empty(self, user_id: int) -> Dict[str, Any]:
        return {
            'venture_id': None,
            'computed_at': datetime.utcnow().isoformat(),
            'status': 'NOT_MAPPED',
            'score': 0,
            'headline': 'Unable to compute Value Zone — please try again.',
            'dimensions': [],
            'fit_summary': {},
            'hard_limits': [],
            'recommended_action': {
                'type': 'START_PHASE_1',
                'label': 'Start Self Discovery',
                'path': '/assessment/self-discovery-assessment',
                'reason': 'Phase 1 is the entry point to the Value Zone.',
            },
            'do_not_claim': ['Do not claim this venture is validated.'],
        }
