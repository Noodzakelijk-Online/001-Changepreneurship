"""
ScoreFreshnessService — P6-1
=============================
Computes freshness state for each scored dimension.

CEO rules (Section 4 / 6):
- Evidence older than its TTL becomes STALE and marks affected documents.
- Expired evidence cannot support external-ready document state.
- Sensitive dimensions (financial, legal, health) use status/action language
  first — never raw numbers as primary message.

Freshness states:
  CURRENT  < 50 % of TTL elapsed
  AGING    50-80 % of TTL elapsed
  STALE    80-100 % of TTL elapsed
  EXPIRED  > 100 % of TTL elapsed
  UNKNOWN  no evidence collected yet

Usage:
    svc = ScoreFreshnessService()
    result = svc.compute(user_id, 'market_validity')
    all_  = svc.compute_all(user_id)
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# TTL configuration per evidence type (mirrors evidence_analysis_service.py)
# ---------------------------------------------------------------------------
_FRESHNESS_TTL_DAYS: Dict[str, int] = {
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
    # legacy aliases
    'INTERVIEW': 180, 'SURVEY': 180, 'PAYMENT': 60, 'SIGNUP': 90,
    'LOI': 120, 'PILOT': 90, 'REPEAT': 60, 'REFERRAL': 180,
    'THIRDPARTY': 120,
}
_DEFAULT_TTL_DAYS = 180

# Fraction of TTL at which state transitions occur
_AGING_FRAC  = 0.50   # >= 50 % → AGING
_STALE_FRAC  = 0.80   # >= 80 % → STALE
_EXPIRED_FRAC = 1.00  # >= 100 % → EXPIRED

# ---------------------------------------------------------------------------
# Dimension definitions
# ---------------------------------------------------------------------------
# Maps each dimension to:
#   evidence_phases  – which EvidenceLedgerEntry phases count toward freshness
#   default_ttl_days – TTL used when evidence has no specific type match
#   sensitive        – if True, status/action language is shown before raw score
#   affected_docs    – which deliverable types are affected when stale/expired
#   stale_consequence  – what becomes impossible when stale
#   expired_consequence – what becomes impossible when expired
#   allowed_path       – what the user CAN still do when stale/expired
#   unlock_action      – single specific action that restores freshness

_DIMENSION_SPEC: Dict[str, Dict[str, Any]] = {
    'market_validity': {
        'evidence_phases': [3, 4, 5],
        'default_ttl_days': 180,
        'sensitive': False,
        'affected_docs': ['market_research_report', 'business_pillars_blueprint'],
        'stale_consequence': 'Market assumptions may no longer reflect current reality. '
                             'Deliverables depending on Phase 3 evidence are marked for review.',
        'expired_consequence': 'Expired market evidence cannot support an external-ready document '
                               '(investor deck, launch plan). Phase 3 must be re-validated.',
        'allowed_path': 'Conduct a quick customer-pulse check (3 targeted conversations). '
                        'Document findings as new evidence to restore freshness.',
        'unlock_action': 'Add a customer interview, survey result, or behavioral signal from the last 90 days.',
    },
    'financial_readiness': {
        'evidence_phases': [1],
        'default_ttl_days': 90,
        'sensitive': True,
        'affected_docs': ['phase_1_profile', 'financial_readiness_assessment'],
        'stale_consequence': 'Your financial status was last assessed more than 90 days ago. '
                             'Changes in runway, debt, or income may alter your allowed actions.',
        'expired_consequence': 'Financial readiness is overdue for review. Spend gates cannot be '
                               'reliably evaluated against outdated financial data.',
        'allowed_path': 'Update your financial runway estimate in Venture Profile or re-submit Phase 1.',
        'unlock_action': 'Update your financial snapshot by re-submitting Phase 1 or editing your profile.',
    },
    'time_capacity': {
        'evidence_phases': [1],
        'default_ttl_days': 90,
        'sensitive': True,
        'affected_docs': ['phase_1_profile'],
        'stale_consequence': 'Time availability data is stale. Guidance recommendations may not '
                             'reflect your current weekly capacity.',
        'expired_consequence': 'Time capacity is overdue for review. Task volume and sprint '
                               'recommendations may be miscalibrated.',
        'allowed_path': 'Update your available hours in Venture Profile or re-submit Phase 1.',
        'unlock_action': 'Update weekly available hours via Profile or Phase 1 re-submission.',
    },
    'idea_clarity': {
        'evidence_phases': [1, 2],
        'default_ttl_days': 365,
        'sensitive': False,
        'affected_docs': ['venture_concept', 'idea_discovery_assessment'],
        'stale_consequence': 'Idea clarity assessment is more than 12 months old. '
                             'The problem definition may need to be revisited.',
        'expired_consequence': 'Idea definition is overdue for review. Phase 2 re-validation recommended.',
        'allowed_path': 'Re-submit Phase 2 Idea Discovery to capture a current problem statement.',
        'unlock_action': 'Re-submit Phase 2 Idea Discovery Assessment.',
    },
    'business_model': {
        'evidence_phases': [4, 5, 6],
        'default_ttl_days': 180,
        'sensitive': False,
        'affected_docs': ['business_pillars_blueprint', 'operations_plan'],
        'stale_consequence': 'Business model assumptions were last validated more than 6 months ago. '
                             'Revenue and cost logic may be outdated.',
        'expired_consequence': 'Business model evidence is expired. External-ready documents '
                               'requiring validated model assumptions cannot proceed.',
        'allowed_path': 'Conduct fresh unit-economics validation or update Phase 4 Business Pillars.',
        'unlock_action': 'Update Phase 4 Business Pillars Blueprint with current revenue/cost assumptions.',
    },
    'legal_regulatory': {
        'evidence_phases': [1, 4],
        'default_ttl_days': 365,
        'sensitive': True,
        'affected_docs': ['business_pillars_blueprint', 'phase_1_profile'],
        'stale_consequence': 'Legal and regulatory review data is stale. Regulations may have changed.',
        'expired_consequence': 'Legal/regulatory data is overdue. External-ready documents '
                               'in regulated domains cannot be finalised without a current review.',
        'allowed_path': 'Consult a qualified professional for a regulatory review update. '
                        'Document the outcome as evidence.',
        'unlock_action': 'Add a legal/compliance review note or upload updated regulatory evidence.',
    },
    'network_mentorship': {
        'evidence_phases': [1, 3, 4],
        'default_ttl_days': 365,
        'sensitive': False,
        'affected_docs': [],
        'stale_consequence': 'Network and mentor data has not been updated in over a year.',
        'expired_consequence': 'Network/mentor records are overdue. Relationship data may no longer be accurate.',
        'allowed_path': 'Log a recent mentor session or add a new contact/relationship record.',
        'unlock_action': 'Record a recent mentor session or add a new contact.',
    },
}

# Sensitive dimensions that must not show raw number as primary message
_SENSITIVE_DIMENSIONS = {k for k, v in _DIMENSION_SPEC.items() if v.get('sensitive')}


class ScoreFreshnessService:
    """
    Computes evidence freshness and score confidence for each dimension.
    Read-only — never writes to the DB.
    """

    # ------------------------------------------------------------------ #
    # Public API                                                           #
    # ------------------------------------------------------------------ #

    def compute(self, user_id: int, dimension: str) -> Dict[str, Any]:
        """Return freshness record for a single dimension."""
        try:
            return self._build(user_id, dimension)
        except Exception as exc:
            logger.error(
                '[ScoreFreshness] compute failed '
                'user_id=%d dim=%s error_type=%s',
                user_id,
                dimension,
                type(exc).__name__,
            )
            return self._unknown(dimension)

    def compute_all(self, user_id: int) -> List[Dict[str, Any]]:
        """Return freshness records for all tracked dimensions."""
        return [self.compute(user_id, d) for d in _DIMENSION_SPEC]

    def freshness_summary(self, user_id: int) -> Dict[str, Any]:
        """
        Compact summary for VentureState/guidance integration.
        Returns: { dimensions: [...], has_stale: bool, has_expired: bool,
                   stale_count: int, expired_count: int }
        """
        records = self.compute_all(user_id)
        stale   = [r for r in records if r['freshness_state'] in ('STALE', 'EXPIRED')]
        expired = [r for r in records if r['freshness_state'] == 'EXPIRED']
        return {
            'dimensions': records,
            'has_stale':    len(stale) > 0,
            'has_expired':  len(expired) > 0,
            'stale_count':  len(stale),
            'expired_count': len(expired),
            'unknown_count': sum(1 for r in records if r['freshness_state'] == 'UNKNOWN'),
        }

    # ------------------------------------------------------------------ #
    # Internal build                                                        #
    # ------------------------------------------------------------------ #

    def _build(self, user_id: int, dimension: str) -> Dict[str, Any]:
        from src.models.ecosystem import EvidenceLedgerEntry

        spec = _DIMENSION_SPEC.get(dimension)
        if not spec:
            return self._unknown(dimension)

        phases = spec['evidence_phases']
        ttl    = spec['default_ttl_days']

        # Find the most recent evidence entry for this dimension
        latest: Optional[EvidenceLedgerEntry] = None
        if phases:
            latest = (
                EvidenceLedgerEntry.query
                .filter(
                    EvidenceLedgerEntry.user_id == user_id,
                    EvidenceLedgerEntry.phase.in_(phases),
                )
                .order_by(EvidenceLedgerEntry.created_at.desc())
                .first()
            )

        # Per-entry TTL override if evidence_type is known
        if latest and latest.evidence_type:
            ttl = _FRESHNESS_TTL_DAYS.get(latest.evidence_type, ttl)

        now = datetime.utcnow()

        if latest is None or latest.created_at is None:
            # No evidence at all
            return {
                'dimension': dimension,
                'status': 'NEEDS_EVIDENCE',
                'score': None,
                'confidence': 'LOW',
                'freshness_state': 'UNKNOWN',
                'last_evidence_at': None,
                'stale_at': None,
                'expired_at': None,
                'trend': 'UNKNOWN',
                'reason': f'No evidence collected yet for {dimension.replace("_", " ")}.',
                'consequence': spec['stale_consequence'],
                'allowed_path': spec['allowed_path'],
                'unlock_action': spec['unlock_action'],
                'affected_documents': spec['affected_docs'],
                'is_sensitive': spec['sensitive'],
            }

        last_at  = latest.created_at
        age_days = (now - last_at).total_seconds() / 86400
        frac     = age_days / ttl if ttl > 0 else 1.0

        stale_at   = last_at + timedelta(days=int(ttl * _STALE_FRAC))
        expired_at = last_at + timedelta(days=ttl)

        # Determine freshness state
        if frac < _AGING_FRAC:
            freshness_state = 'CURRENT'
        elif frac < _STALE_FRAC:
            freshness_state = 'AGING'
        elif frac < _EXPIRED_FRAC:
            freshness_state = 'STALE'
        else:
            freshness_state = 'EXPIRED'

        # Confidence correlates with freshness
        confidence = {
            'CURRENT': 'HIGH',
            'AGING':   'MEDIUM',
            'STALE':   'LOW',
            'EXPIRED': 'LOW',
        }.get(freshness_state, 'LOW')

        # Trend: compare most recent 2 items in this dimension
        trend = self._compute_trend(user_id, phases, latest)

        # Score: derive from evidence strength if available
        score = self._strength_to_score(getattr(latest, 'strength', None))

        # Status label — sensitive dims use language, not number
        if spec['sensitive'] and score is not None and score < 40:
            status = 'NEEDS_ATTENTION'
        elif freshness_state in ('STALE', 'EXPIRED'):
            status = 'NEEDS_REFRESH'
        elif score is None:
            status = 'NEEDS_EVIDENCE'
        elif score >= 70:
            status = 'VALIDATED'
        elif score >= 40:
            status = 'PARTIAL'
        else:
            status = 'WEAK'

        # Reason text
        if freshness_state == 'CURRENT':
            days_left = int(ttl * _STALE_FRAC - age_days)
            reason = (f'Evidence is current ({age_days:.0f} days old). '
                      f'Expected to remain fresh for ~{days_left} more days.')
        elif freshness_state == 'AGING':
            days_to_stale = max(0, int(ttl * _STALE_FRAC - age_days))
            reason = (f'Evidence is aging ({age_days:.0f} days old, '
                      f'TTL={ttl} days). Will become stale in ~{days_to_stale} days.')
        elif freshness_state == 'STALE':
            reason = (f'Evidence is stale ({age_days:.0f} days old, TTL={ttl} days). '
                      f'Affected documents are marked for review.')
        else:
            reason = (f'Evidence is expired ({age_days:.0f} days old, TTL={ttl} days). '
                      f'External-ready documents cannot use this data.')

        consequence = (
            spec['expired_consequence']
            if freshness_state == 'EXPIRED'
            else spec['stale_consequence']
            if freshness_state in ('STALE',)
            else None
        )

        return {
            'dimension':        dimension,
            'status':           status,
            'score':            score,
            'confidence':       confidence,
            'freshness_state':  freshness_state,
            'last_evidence_at': last_at.isoformat(),
            'stale_at':         stale_at.isoformat(),
            'expired_at':       expired_at.isoformat(),
            'trend':            trend,
            'reason':           reason,
            'consequence':      consequence,
            'allowed_path':     spec['allowed_path'] if freshness_state in ('STALE', 'EXPIRED') else None,
            'unlock_action':    spec['unlock_action'] if freshness_state in ('STALE', 'EXPIRED') else None,
            'affected_documents': spec['affected_docs'] if freshness_state in ('STALE', 'EXPIRED') else [],
            'is_sensitive':     spec['sensitive'],
        }

    def _compute_trend(
        self,
        user_id: int,
        phases: List[int],
        latest,
    ) -> str:
        if not phases or latest is None:
            return 'UNKNOWN'
        try:
            from src.models.ecosystem import EvidenceLedgerEntry
            prev = (
                EvidenceLedgerEntry.query
                .filter(
                    EvidenceLedgerEntry.user_id == user_id,
                    EvidenceLedgerEntry.phase.in_(phases),
                    EvidenceLedgerEntry.id < latest.id,
                )
                .order_by(EvidenceLedgerEntry.created_at.desc())
                .first()
            )
            if prev is None:
                return 'UNKNOWN'
            score_now  = self._strength_to_score(getattr(latest, 'strength', None)) or 50
            score_prev = self._strength_to_score(getattr(prev,   'strength', None)) or 50
            if score_now > score_prev + 5:
                return 'IMPROVING'
            if score_now < score_prev - 5:
                return 'DECLINING'
            return 'STABLE'
        except Exception:
            return 'UNKNOWN'

    @staticmethod
    def _strength_to_score(strength: Optional[str]) -> Optional[int]:
        return {
            'BELIEF':        10,
            'OPINION':       20,
            'DESK_RESEARCH': 35,
            'AI_RESEARCH':   35,
            'INDIRECT':      55,
            'DIRECT':        75,
            'BEHAVIORAL':    90,
        }.get(strength or '', None)

    @staticmethod
    def _unknown(dimension: str) -> Dict[str, Any]:
        spec = _DIMENSION_SPEC.get(dimension, {})
        return {
            'dimension':        dimension,
            'status':           'NEEDS_EVIDENCE',
            'score':            None,
            'confidence':       'LOW',
            'freshness_state':  'UNKNOWN',
            'last_evidence_at': None,
            'stale_at':         None,
            'expired_at':       None,
            'trend':            'UNKNOWN',
            'reason':           f'Unable to compute freshness for {dimension}.',
            'consequence':      spec.get('stale_consequence'),
            'allowed_path':     spec.get('allowed_path'),
            'unlock_action':    spec.get('unlock_action'),
            'affected_documents': spec.get('affected_docs', []),
            'is_sensitive':     spec.get('sensitive', False),
        }
