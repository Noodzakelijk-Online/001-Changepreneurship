"""
Venture Safety Guidance Service — P7-2
=======================================

Generates platform-wide "What Not To Do Yet" warnings based on venture state.

These are deterministic backend warnings — never AI-generated, never overrideable by AI.

Warning codes:
  DO_NOT_BUILD_PRODUCT_YET        — Phase 3 lacks direct evidence
  DO_NOT_CONTACT_INVESTORS_YET    — Phase < 6 (not enough validated phases)
  DO_NOT_SPEND_ON_BRANDING_YET    — Phase < 5 (concept not tested)
  DO_NOT_LAUNCH_YET               — Phase < 7 (prototype not tested)
  DO_NOT_TREAT_AI_AS_VALIDATION   — AI research evidence present but no direct evidence
  DO_NOT_TREAT_NO_RESPONSE_AS_INVALID — outreach actions sent but no outcome recorded
  DO_NOT_BUILD_COMPLEX_TECH_YET   — Phase < 5 (concept not validated)
  DO_NOT_HIRE_TEAM_YET            — Phase < 6 (business environment not set)

Each warning includes:
  code, severity (HIGH/MEDIUM/LOW), reason, blocks (list), unlock_condition
"""
import logging
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger(__name__)


class VentureSafetyGuidanceService:
    """
    P7-2: Deterministic safety guidance from venture state.
    """

    def get_warnings(self, user_id: int) -> dict:
        """
        Compute what-not-to-do-yet warnings for the user.

        Returns:
          {
            warnings: [ { code, severity, reason, blocks, unlock_condition } ],
            count, computed_at,
          }
        """
        try:
            from src.services.venture_state_service import VentureStateService
            from src.models.ecosystem import EvidenceLedgerEntry
            from src.models.user_action import UserAction

            state = VentureStateService().get_or_compute(user_id)
            phase_gates = state.get('phase_gates', {})
            current_phase = state.get('current_phase_num', 0) or 0

            # Evidence summary
            evidence_items = EvidenceLedgerEntry.query.filter_by(user_id=user_id).all()
            has_direct = any(
                e.strength in ('DIRECT', 'BEHAVIORAL') for e in evidence_items
            )
            has_ai_research_only = (
                len(evidence_items) > 0
                and not has_direct
                and any(e.strength == 'AI_RESEARCH' for e in evidence_items)
            )

            # Outreach actions without outcome
            outreach_without_outcome = UserAction.query.filter(
                UserAction.user_id == user_id,
                UserAction.action_type.in_(['VALIDATION_OUTREACH', 'SANDBOX_OUTREACH']),
                UserAction.approval_status.in_(['EXECUTED', 'APPROVED']),
            ).count()
            outcome_recorded = UserAction.query.filter(
                UserAction.user_id == user_id,
                UserAction.approval_status == 'OUTCOME_RECORDED',
            ).count()

            warnings = []

            # ── DO_NOT_BUILD_PRODUCT_YET ─────────────────────────────────────
            p3_status = phase_gates.get('market_research', {}).get('status', 'NOT_STARTED')
            if p3_status in ('NOT_STARTED', 'IN_PROGRESS', 'DRAFT_COMPLETE', 'BLOCKED') or not has_direct:
                warnings.append({
                    'code': 'DO_NOT_BUILD_PRODUCT_YET',
                    'severity': 'HIGH',
                    'reason': (
                        'Phase 3 Market Research not validated with direct evidence. '
                        'Building a product before validating market demand is the most common startup mistake.'
                    ),
                    'blocks': ['product_build', 'tech_investment', 'ui_design'],
                    'unlock_condition': (
                        'Complete Phase 3 with at least 1 DIRECT or BEHAVIORAL evidence '
                        '(customer interview, pre-order, LOI, survey with responses)'
                    ),
                })

            # ── DO_NOT_CONTACT_INVESTORS_YET ─────────────────────────────────
            validated_count = state.get('validated_complete_count', 0) or 0
            if validated_count < 5:
                warnings.append({
                    'code': 'DO_NOT_CONTACT_INVESTORS_YET',
                    'severity': 'HIGH',
                    'reason': (
                        f'Only {validated_count} of 7 phases validated. '
                        'Investors expect demonstrated market validation and business model evidence.'
                    ),
                    'blocks': ['investor_pitch', 'fundraising', 'term_sheets'],
                    'unlock_condition': 'Validate at least 5 phases with direct evidence before investor outreach',
                })

            # ── DO_NOT_SPEND_ON_BRANDING_YET ─────────────────────────────────
            if current_phase < 5:
                warnings.append({
                    'code': 'DO_NOT_SPEND_ON_BRANDING_YET',
                    'severity': 'MEDIUM',
                    'reason': (
                        'Concept not yet tested. Branding before concept validation is wasted investment.'
                    ),
                    'blocks': ['logo_design', 'brand_identity', 'marketing_materials'],
                    'unlock_condition': 'Complete Phase 5 Concept Testing before investing in branding',
                })

            # ── DO_NOT_LAUNCH_YET ────────────────────────────────────────────
            if current_phase < 7:
                warnings.append({
                    'code': 'DO_NOT_LAUNCH_YET',
                    'severity': 'HIGH',
                    'reason': (
                        'Business prototype not yet tested. '
                        'Launching without prototype test data leads to avoidable failure.'
                    ),
                    'blocks': ['public_launch', 'press_release', 'app_store_listing'],
                    'unlock_condition': 'Complete Phase 7 Prototype Testing before public launch',
                })

            # ── DO_NOT_TREAT_AI_AS_VALIDATION ────────────────────────────────
            if has_ai_research_only:
                warnings.append({
                    'code': 'DO_NOT_TREAT_AI_AS_VALIDATION',
                    'severity': 'HIGH',
                    'reason': (
                        'You have AI research evidence but no direct customer evidence. '
                        'AI research cannot validate market demand or customer behaviour.'
                    ),
                    'blocks': ['phase_gate_unlock', 'investment_readiness'],
                    'unlock_condition': (
                        'Add at least 1 DIRECT or BEHAVIORAL evidence '
                        '(customer interview, pre-order, pilot sign-up)'
                    ),
                })

            # ── DO_NOT_TREAT_NO_RESPONSE_AS_INVALID ─────────────────────────
            if outreach_without_outcome > 0 and outcome_recorded == 0:
                warnings.append({
                    'code': 'DO_NOT_TREAT_NO_RESPONSE_AS_INVALID',
                    'severity': 'MEDIUM',
                    'reason': (
                        f'You have {outreach_without_outcome} outreach actions with no outcome recorded. '
                        'No response is not the same as invalidation — record outcomes explicitly.'
                    ),
                    'blocks': ['assumption_invalidation'],
                    'unlock_condition': 'Record outcomes for your outreach actions before drawing conclusions',
                })

            # ── DO_NOT_BUILD_COMPLEX_TECH_YET ───────────────────────────────
            p5_status = phase_gates.get('product_concept_testing', {}).get('status', 'NOT_STARTED')
            if p5_status not in ('VALIDATED_COMPLETE',):
                warnings.append({
                    'code': 'DO_NOT_BUILD_COMPLEX_TECH_YET',
                    'severity': 'MEDIUM',
                    'reason': 'Concept not validated. Complex technology builds before validation burn capital.',
                    'blocks': ['complex_tech_build', 'engineering_sprint'],
                    'unlock_condition': 'Complete Phase 5 Concept Testing before starting complex tech development',
                })

            # ── DO_NOT_HIRE_TEAM_YET ─────────────────────────────────────────
            p6_status = phase_gates.get('business_development', {}).get('status', 'NOT_STARTED')
            if p6_status not in ('VALIDATED_COMPLETE',):
                warnings.append({
                    'code': 'DO_NOT_HIRE_TEAM_YET',
                    'severity': 'MEDIUM',
                    'reason': (
                        'Venture environment not yet set. '
                        'Hiring before business infrastructure is defined wastes budget.'
                    ),
                    'blocks': ['team_hiring', 'employment_contracts'],
                    'unlock_condition': 'Complete and approve Phase 6 Venture Environment before hiring',
                })

            return {
                'warnings': warnings,
                'count': len(warnings),
                'computed_at': datetime.now(timezone.utc).isoformat(),
            }

        except Exception:
            logger.exception('[VentureSafety] get_warnings failed for user_id=%d', user_id)
            return {
                'warnings': [],
                'count': 0,
                'error': 'safety guidance computation failed',
                'computed_at': datetime.now(timezone.utc).isoformat(),
            }
