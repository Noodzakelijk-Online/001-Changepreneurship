"""
EvidenceAnalysisService — Sprint E3 / S0 Truth Purge
=====================================================
Analyses evidence from EvidenceLedgerEntry ONLY (authoritative store).
Legacy EvidenceItem is no longer read here — use migration script to backfill.

  - strength_distribution(user_id)          → by-strength count
  - get_missing_per_phase(user_id)          → minimum requirements per phase, gaps
  - changes_decision(entry_id)              → would this entry shift PathDecisionEngine output
  - get_gaps(user_id)                       → structured gap list for GET /evidence/gaps
  - freshness_expiry_days(evidence_type)    → type-specific freshness TTL
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from src.models.ecosystem import EvidenceLedgerEntry
from src.models.venture_record import (
    EVIDENCE_STRENGTH_ORDER,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Minimum evidence requirements per phase (for gap analysis)
# Format: { phase_order: { 'min_direct': int, 'min_any': int, 'label': str } }
PHASE_EVIDENCE_REQUIREMENTS: Dict[int, Dict[str, Any]] = {
    3: {
        'min_direct': 0,        # 0 required — soft block only (warning)
        'min_any': 1,           # at least 1 piece of evidence of any kind
        'block_level': 'SOFT_BLOCK',
        'label': 'Market Research',
        'what_counts': 'Any evidence about market/customers',
    },
    4: {
        'min_direct': 1,        # ≥1 DIRECT or BEHAVIORAL
        'min_any': 1,
        'block_level': 'HARD_BLOCK',
        'label': 'Business Pillars',
        'what_counts': 'Customer interview, survey, payment, LOI, or pilot',
    },
    5: {
        'min_direct': 0,
        'min_any': 0,           # Phase 4 deliverable APPROVED is the gate (not evidence count)
        'block_level': 'HARD_BLOCK',
        'label': 'Concept Testing',
        'what_counts': 'Phase 4 Blueprint approved',
    },
    6: {
        'min_direct': 0,
        'min_any': 0,           # Phase 5 adoption_signal gate
        'block_level': 'HARD_BLOCK',
        'label': 'Business Development',
        'what_counts': 'Phase 5 Concept Test: adoption signal ≠ NONE',
    },
    7: {
        'min_direct': 0,
        'min_any': 0,           # Phase 6 operations plan gate
        'block_level': 'HARD_BLOCK',
        'label': 'Prototype Testing',
        'what_counts': 'Phase 6 Operations Plan approved',
    },
}

# Freshness TTL by evidence type (days)
FRESHNESS_TTL_DAYS: Dict[str, int] = {
    'customer_interview': 180,
    'market_signal': 90,
    'competitor_proof': 120,
    'survey': 180,
    'prototype_test': 90,
    'revenue_signal': 60,
    'mentor_feedback': 365,
    'document_upload': 365,
    'external_integration': 180,
    'letter_of_intent': 120,
    'pilot_result': 90,
    'repeat_purchase': 60,
    'referral': 180,
    # Legacy EvidenceItem types
    'INTERVIEW': 180,
    'SURVEY': 180,
    'PAYMENT': 60,
    'SIGNUP': 90,
    'LOI': 120,
    'PILOT': 90,
    'REPEAT': 60,
    'REFERRAL': 180,
    'THIRDPARTY': 120,
}
DEFAULT_TTL_DAYS = 180

# Strengths that qualify as "direct" for Phase 4 gate
DIRECT_STRENGTHS = {'DIRECT', 'BEHAVIORAL'}
STRONG_STRENGTHS = {'INDIRECT', 'DIRECT', 'BEHAVIORAL'}


class EvidenceAnalysisService:
    """
    Analyses user evidence from EvidenceLedgerEntry only (authoritative store).
    Read-only — never writes except `changes_decision` evaluation which writes to EvidenceLedgerEntry.
    """

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def strength_distribution(
        self,
        user_id: int,
        entries: Optional[List[EvidenceLedgerEntry]] = None,
    ) -> Dict[str, Any]:
        """
        Returns count of evidence items by strength from EvidenceLedgerEntry.

        {
          'by_strength': { 'BELIEF': 2, 'DIRECT': 1, ... },
          'total': 8,
          'strong_count': 3,         # INDIRECT + DIRECT + BEHAVIORAL
          'direct_count': 2,         # DIRECT + BEHAVIORAL only
          'has_direct': True,
          'ledger_count': 5,
        }
        """
        by_strength = {s: 0 for s in EVIDENCE_STRENGTH_ORDER}

        ledger_items = (
            list(entries)
            if entries is not None
            else EvidenceLedgerEntry.query.filter_by(user_id=user_id).all()
        )

        for item in ledger_items:
            if item.strength in by_strength:
                by_strength[item.strength] += 1

        total = sum(by_strength.values())
        strong_count = sum(by_strength.get(s, 0) for s in STRONG_STRENGTHS)
        direct_count = sum(
            item.strength in DIRECT_STRENGTHS and not item.is_stale
            for item in ledger_items
        )

        return {
            'by_strength': by_strength,
            'total': total,
            'strong_count': strong_count,
            'direct_count': direct_count,
            'has_direct': direct_count > 0,
            'ledger_count': len(ledger_items),
        }

    def get_missing_per_phase(
        self,
        user_id: int,
        entries: Optional[List[EvidenceLedgerEntry]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Returns a list of per-phase gaps.
        Each item: { phase, label, required_min, current_count, direct_count, gap, block_level }
        Only includes phases with a gap.
        """
        ledger_items = (
            list(entries)
            if entries is not None
            else EvidenceLedgerEntry.query.filter_by(user_id=user_id).all()
        )

        missing = []
        for phase_num, req in PHASE_EVIDENCE_REQUIREMENTS.items():
            if req['min_direct'] == 0 and req['min_any'] == 0:
                continue  # Gate is deliverable-based, not evidence count

            # Phase 4 any-evidence check counts ALL evidence (not just phase=4 tagged),
            # because market validation evidence is typically tagged as phase=3.
            if phase_num == 4:
                phase_count = len(ledger_items)
            else:
                phase_count = sum(item.phase == phase_num for item in ledger_items)

            # Count direct evidence (DIRECT + BEHAVIORAL) for this phase
            direct_in_phase = self._direct_count_for_phase(
                user_id,
                phase_num,
                entries=ledger_items,
            )

            # Check gaps
            any_gap = max(0, req['min_any'] - phase_count)
            direct_gap = max(0, req['min_direct'] - direct_in_phase)

            if any_gap > 0 or direct_gap > 0:
                missing.append({
                    'phase': phase_num,
                    'phase_label': req['label'],
                    'block_level': req['block_level'],
                    'current_evidence_count': phase_count,
                    'current_direct_count': direct_in_phase,
                    'required_any': req['min_any'],
                    'required_direct': req['min_direct'],
                    'any_gap': any_gap,
                    'direct_gap': direct_gap,
                    'what_counts': req['what_counts'],
                    'examples': self._examples_for_phase(phase_num),
                })

        return missing

    def get_gaps(
        self,
        user_id: int,
        entries: Optional[List[EvidenceLedgerEntry]] = None,
    ) -> Dict[str, Any]:
        """
        Full structured gap analysis for GET /api/v1/evidence/gaps.

        {
          'has_gaps': True,
          'gaps_count': 2,
          'strength_distribution': {...},
          'per_phase': [...],
          'critical_gap': { ... } | None,   # single most important gap
          'recommendation': 'Add a customer interview to unlock Phase 4'
        }
        """
        ledger_items = (
            list(entries)
            if entries is not None
            else EvidenceLedgerEntry.query.filter_by(user_id=user_id).all()
        )
        dist = self.strength_distribution(user_id, entries=ledger_items)
        per_phase = self.get_missing_per_phase(user_id, entries=ledger_items)

        # Sort: HARD_BLOCK first, then by phase number
        per_phase.sort(
            key=lambda g: (0 if g['block_level'] == 'HARD_BLOCK' else 1, g['phase'])
        )

        critical = per_phase[0] if per_phase else None
        recommendation = self._build_recommendation(critical, dist)

        return {
            'has_gaps': bool(per_phase),
            'gaps_count': len(per_phase),
            'strength_distribution': dist,
            'per_phase': per_phase,
            'critical_gap': critical,
            'recommendation': recommendation,
        }

    def changes_decision(self, entry_id: int, user_id: int) -> Dict[str, Any]:
        """
        Evaluates whether a specific EvidenceLedgerEntry would change the
        PathDecisionEngine routing decision if added.
        Updates the `changes_decision` field on the entry.

        Returns: { 'would_change': bool, 'current_decision': str, 'projected_decision': str, 'reason': str }
        """
        entry = EvidenceLedgerEntry.query.filter_by(id=entry_id, user_id=user_id).first()
        if not entry:
            return {'error': 'Evidence entry not found'}

        # Simplified decision impact analysis:
        # A DIRECT or BEHAVIORAL entry unlocks Phase 4 → significant impact
        other_entries = EvidenceLedgerEntry.query.filter(
            EvidenceLedgerEntry.user_id == user_id,
            EvidenceLedgerEntry.id != entry_id,
        ).all()
        dist_before = self.strength_distribution(user_id, entries=other_entries)
        current_has_direct = dist_before['has_direct']
        qualifies_for_direct_gate = (
            entry.strength in DIRECT_STRENGTHS and not entry.is_stale
        )

        if qualifies_for_direct_gate and not current_has_direct:
            would_change = True
            reason = (
                f'This {entry.strength} evidence is the first direct customer signal. '
                'Phase 4 (Business Pillars) will unlock.'
            )
            projected_decision = 'UNLOCK_PHASE_4'
        elif qualifies_for_direct_gate:
            would_change = False
            reason = 'Phase 4 is already unlocked by existing direct evidence.'
            projected_decision = 'NO_CHANGE'
        else:
            would_change = False
            reason = (
                f'{entry.strength} evidence strengthens your knowledge base '
                'but does not change the current routing decision.'
            )
            projected_decision = 'NO_CHANGE'

        # Persist the evaluation result
        try:
            from src.models.assessment import db
            entry.changes_decision = would_change
            entry.decision_impact_note = reason
            db.session.commit()
        except Exception:
            logger.warning('[EvidenceAnalysis] Failed to persist changes_decision for entry %d', entry_id)
            try:
                from src.models.assessment import db
                db.session.rollback()
            except Exception:
                pass

        return {
            'would_change': would_change,
            'current_decision': 'CONTINUE' if current_has_direct else 'MISSING_DIRECT_EVIDENCE',
            'projected_decision': projected_decision,
            'reason': reason,
        }

    @staticmethod
    def freshness_expiry_days(evidence_type: str) -> int:
        """Returns type-specific freshness TTL in days."""
        return FRESHNESS_TTL_DAYS.get(evidence_type, DEFAULT_TTL_DAYS)

    @staticmethod
    def compute_stale_at(evidence_type: str, collected_at=None) -> datetime:
        """Compute stale_at datetime for a new evidence entry."""
        base = collected_at or datetime.utcnow().date()
        ttl = FRESHNESS_TTL_DAYS.get(evidence_type, DEFAULT_TTL_DAYS)
        from datetime import date
        if isinstance(base, date) and not isinstance(base, datetime):
            base = datetime(base.year, base.month, base.day)
        return base + timedelta(days=ttl)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _direct_count_for_phase(
        user_id: int,
        phase_num: int,
        entries: Optional[List[EvidenceLedgerEntry]] = None,
    ) -> int:
        """Count DIRECT + BEHAVIORAL evidence items for a phase gate check.

        Phase 4 unlock requires DIRECT/BEHAVIORAL evidence from market validation
        context (typically tagged phase=3). We count ALL DIRECT/BEHAVIORAL evidence
        regardless of phase tag so that market validation evidence always unlocks
        the Phase 4 gate.
        """
        if entries is not None:
            return sum(
                item.strength in DIRECT_STRENGTHS
                and not item.is_stale
                and (phase_num == 4 or item.phase == phase_num)
                for item in entries
            )

        fresh_filter = (
            EvidenceLedgerEntry.stale_at.is_(None)
            | (EvidenceLedgerEntry.stale_at > datetime.utcnow())
        )
        if phase_num == 4:
            # Phase 4 gate: any DIRECT/BEHAVIORAL evidence from any phase unlocks it
            return EvidenceLedgerEntry.query.filter(
                EvidenceLedgerEntry.user_id == user_id,
                EvidenceLedgerEntry.strength.in_(list(DIRECT_STRENGTHS)),
                fresh_filter,
            ).count()

        return EvidenceLedgerEntry.query.filter(
            EvidenceLedgerEntry.user_id == user_id,
            EvidenceLedgerEntry.phase == phase_num,
            EvidenceLedgerEntry.strength.in_(list(DIRECT_STRENGTHS)),
            fresh_filter,
        ).count()

    @staticmethod
    def _examples_for_phase(phase_num: int) -> List[str]:
        examples = {
            3: [
                'Customer interview (30 min call)',
                'Survey with ≥5 responses',
                'Signed Letter of Intent',
                'Pilot with paying customer',
            ],
            4: [
                'At least 1 customer interview before Phase 4',
                'Behavioral signal: pre-order, waiting list sign-up',
            ],
        }
        return examples.get(phase_num, [])

    @staticmethod
    def _build_recommendation(
        critical_gap: Optional[Dict[str, Any]],
        dist: Dict[str, Any],
    ) -> str:
        if not critical_gap:
            if dist['has_direct']:
                return 'Evidence base is solid. Continue building BEHAVIORAL evidence (payments, repeat usage).'
            else:
                return 'Add a customer interview or survey to strengthen your market validation.'
        phase = critical_gap['phase']
        if phase == 4 and critical_gap['direct_gap'] > 0:
            return (
                'Phase 4 is blocked. Conduct at least 1 customer interview '
                'or collect a direct market signal (survey, LOI, pre-order) to unlock it.'
            )
        if phase == 3 and critical_gap['any_gap'] > 0:
            return 'Add your first piece of market evidence to complete Phase 3.'
        return f"Address Phase {phase} evidence gap: {critical_gap['what_counts']}."
