"""
LowScoreCommunicationService — P6-2
=====================================
CEO Section 6.1: Every low-score or blocker message MUST include exactly six parts:
  1. Status label
  2. Dimension name
  3. Reason
  4. Consequence
  5. Allowed path
  6. Unlock action

Sensitive dimensions (financial, legal, health) MUST NOT show a raw number
as the primary message — the status label and action language come first.

Usage:
    svc = LowScoreCommunicationService()
    msg = svc.format(dimension, score, reason, freshness_record)
    all_msgs = svc.format_all_low_scores(user_id)
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Dimension display names
# ---------------------------------------------------------------------------
_DIMENSION_NAMES: Dict[str, str] = {
    'market_validity':     'Market Validity',
    'financial_readiness': 'Financial Readiness',
    'time_capacity':       'Time Capacity',
    'idea_clarity':        'Idea Clarity',
    'business_model':      'Business Model',
    'legal_regulatory':    'Legal & Regulatory',
    'network_mentorship':  'Network & Mentorship',
    # Phase 1 sub-dimensions
    'personal_stability':  'Personal Stability',
    'motivation_quality':  'Motivation Quality',
    'skills_experience':   'Skills & Experience',
    'founder_idea_fit':    'Founder–Idea Fit',
    'health_energy':       'Health & Energy',
}

# Sensitive dimensions — status label + action language before any score
_SENSITIVE_DIMS = {
    'financial_readiness',
    'legal_regulatory',
    'health_energy',
    'personal_stability',
}

# Score threshold below which a message is considered "low score"
_LOW_SCORE_THRESHOLD = 50

# Default consequence text per dimension when no freshness record available
_DEFAULT_CONSEQUENCE: Dict[str, str] = {
    'market_validity': (
        'Without validated market evidence, your venture path remains a hypothesis. '
        'Phase 4 and external-ready documents require at least one piece of direct evidence.'
    ),
    'financial_readiness': (
        'Your financial position affects which venture actions you are allowed to take. '
        'Limited runway restricts spending and increases personal risk.'
    ),
    'time_capacity': (
        'Insufficient time blocks sprint completion and delays all phase milestones. '
        'This directly extends your time to first validation.'
    ),
    'idea_clarity': (
        'An unclear problem definition makes all subsequent phases less reliable. '
        'You may validate the wrong thing or build for the wrong user.'
    ),
    'business_model': (
        'An unvalidated business model means you cannot confirm who pays, how much, '
        'or whether the economics can support the venture.'
    ),
    'legal_regulatory': (
        'Unaddressed legal and regulatory risks can cause launch failure, penalties, '
        'or force a costly redesign of the product or model.'
    ),
    'network_mentorship': (
        'Lacking mentor or advisor relationships limits access to high-quality feedback '
        'and increases the risk of avoidable mistakes.'
    ),
}

_DEFAULT_ALLOWED_PATH: Dict[str, str] = {
    'market_validity':     'Conduct low-cost validation: 5 customer conversations, a landing page test, or a survey.',
    'financial_readiness': 'Stabilise runway first. Use only free platform activities until you have 3+ months of runway.',
    'time_capacity':       'Reduce scope to fit your available hours, or identify one weekly commitment to reduce.',
    'idea_clarity':        'Complete Phase 2 Idea Discovery to sharpen the problem statement.',
    'business_model':      'Draft Phase 4 Business Pillars to test your revenue and cost assumptions.',
    'legal_regulatory':    'Consult a qualified professional in your sector before proceeding with external actions.',
    'network_mentorship':  'Search for a mentor or advisor who has domain experience in your venture area.',
}

_DEFAULT_UNLOCK_ACTION: Dict[str, str] = {
    'market_validity':     'Add at least one piece of direct market evidence (customer interview, survey, payment, LOI).',
    'financial_readiness': 'Update financial snapshot in profile or re-submit Phase 1.',
    'time_capacity':       'Update weekly available hours in profile or re-submit Phase 1.',
    'idea_clarity':        'Re-submit Phase 2 Idea Discovery Assessment.',
    'business_model':      'Complete Phase 4 Business Pillars Blueprint.',
    'legal_regulatory':    'Record a professional legal/compliance review as evidence.',
    'network_mentorship':  'Record a mentor session or add a contact with advisor status.',
}


class LowScoreCommunicationService:
    """
    Formats low-score and blocker messages according to the 6-part CEO contract.
    All methods are read-only.
    """

    # ------------------------------------------------------------------ #
    # Public API                                                           #
    # ------------------------------------------------------------------ #

    def format(
        self,
        dimension: str,
        score: Optional[int],
        reason: Optional[str] = None,
        freshness_record: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Build a 6-part low-score message for a single dimension.

        Args:
            dimension:         canonical dimension key
            score:             0-100 score or None
            reason:            override reason text (optional)
            freshness_record:  output of ScoreFreshnessService.compute() (optional)

        Returns:
            {
              status_label, dimension_name, reason, consequence,
              allowed_path, unlock_action,
              score, is_sensitive, show_score_prominently
            }
        """
        fr = freshness_record or {}
        is_sensitive = dimension in _SENSITIVE_DIMS or fr.get('is_sensitive', False)

        status_label = self._status_label(dimension, score, fr)
        dimension_name = _DIMENSION_NAMES.get(dimension, dimension.replace('_', ' ').title())

        # Reason: prefer freshness record reason, then caller-supplied, then default
        _reason = (
            fr.get('reason')
            or reason
            or f'{dimension_name} has not been validated. No evidence available.'
        )

        consequence = (
            fr.get('consequence')
            or _DEFAULT_CONSEQUENCE.get(dimension, 'No further information available.')
        )
        allowed_path = (
            fr.get('allowed_path')
            or _DEFAULT_ALLOWED_PATH.get(dimension, 'Continue with free-path activities.')
        )
        unlock_action = (
            fr.get('unlock_action')
            or _DEFAULT_UNLOCK_ACTION.get(dimension, 'Add evidence for this dimension.')
        )

        # Sensitive dims: never show raw score as primary message
        show_score_prominently = (not is_sensitive) and (score is not None)

        return {
            # Required 6 parts
            'status_label':   status_label,
            'dimension_name': dimension_name,
            'reason':         _reason,
            'consequence':    consequence,
            'allowed_path':   allowed_path,
            'unlock_action':  unlock_action,
            # Metadata
            'dimension':             dimension,
            'score':                 score,
            'is_sensitive':          is_sensitive,
            'show_score_prominently': show_score_prominently,
            'freshness_state':       fr.get('freshness_state', 'UNKNOWN'),
            'confidence':            fr.get('confidence', 'LOW'),
        }

    def format_all_low_scores(self, user_id: int) -> List[Dict[str, Any]]:
        """
        Return 6-part messages for all dimensions that are low-scored or blocked.
        Integrates with ScoreFreshnessService.
        """
        try:
            from src.services.score_freshness_service import ScoreFreshnessService
            freshness = ScoreFreshnessService().compute_all(user_id)
        except Exception:
            logger.warning('[LowScore] ScoreFreshnessService unavailable for user_id=%d', user_id)
            freshness = []

        freshness_by_dim = {r['dimension']: r for r in freshness}
        messages = []

        # Phase 1 rule engine scores
        phase1_scores = self._get_phase1_scores(user_id)

        for dim, fr in freshness_by_dim.items():
            score = fr.get('score')

            # Override with phase1 score if available
            if dim in phase1_scores:
                score = phase1_scores[dim]

            # Emit message for low-score OR stale/expired/unknown dimensions
            is_low = (score is not None and score < _LOW_SCORE_THRESHOLD)
            is_stale = fr.get('freshness_state') in ('STALE', 'EXPIRED', 'UNKNOWN')

            if is_low or is_stale:
                messages.append(self.format(dim, score, freshness_record=fr))

        return messages

    def format_blocker(
        self,
        dimension: str,
        blocker_reason: str,
        unlock_condition: str,
        allowed_actions: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Format a hard-blocker message using the 6-part contract.
        Used for Phase 1 hard blockers (financial crisis, time = 0, etc.)
        """
        is_sensitive = dimension in _SENSITIVE_DIMS
        dimension_name = _DIMENSION_NAMES.get(dimension, dimension.replace('_', ' ').title())

        return {
            'status_label':   'BLOCKED',
            'dimension_name': dimension_name,
            'reason':         blocker_reason,
            'consequence':    _DEFAULT_CONSEQUENCE.get(dimension, 'Progress on this dimension is blocked.'),
            'allowed_path':   (
                'The following actions are still available: ' + ', '.join(allowed_actions)
                if allowed_actions else _DEFAULT_ALLOWED_PATH.get(dimension, 'No spend activities allowed.')
            ),
            'unlock_action':  unlock_condition,
            'dimension':             dimension,
            'score':                 0,
            'is_sensitive':          is_sensitive,
            'show_score_prominently': False,
            'freshness_state':       'UNKNOWN',
            'confidence':            'LOW',
        }

    # ------------------------------------------------------------------ #
    # Internal helpers                                                      #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _status_label(dimension: str, score: Optional[int], fr: Dict[str, Any]) -> str:
        freshness_state = fr.get('freshness_state', 'UNKNOWN')
        if freshness_state == 'EXPIRED':
            return 'EXPIRED'
        if freshness_state == 'STALE':
            return 'STALE — NEEDS REFRESH'
        if freshness_state == 'UNKNOWN' or score is None:
            return 'NO DATA'
        # Score-based labels — sensitive dims use action language
        if dimension in _SENSITIVE_DIMS:
            if score < 25:
                return 'NEEDS IMMEDIATE ATTENTION'
            if score < 50:
                return 'NEEDS ATTENTION'
            if score < 70:
                return 'MONITOR'
            return 'OK'
        # Non-sensitive: score-based
        if score < 25:
            return 'CRITICAL'
        if score < 50:
            return 'WEAK'
        if score < 70:
            return 'PARTIAL'
        return 'VALIDATED'

    @staticmethod
    def _get_phase1_scores(user_id: int) -> Dict[str, int]:
        """Extract Phase 1 dimension scores from FounderReadinessProfile."""
        try:
            from src.models.founder_profile import FounderReadinessProfile
            profile = FounderReadinessProfile.query.filter_by(
                user_id=user_id, is_latest=True
            ).first()
            if not profile:
                return {}
            scores = {}
            _MAP = {
                'financial_readiness': 'financial_readiness_score',
                'time_capacity':       'time_capacity_score',
                'motivation_quality':  'motivation_quality_score',
                'skills_experience':   'skills_experience_score',
                'personal_stability':  'personal_stability_score',
                'idea_clarity':        'idea_clarity_score',
                'founder_idea_fit':    'founder_idea_fit_score',
                'health_energy':       'health_energy_score',
                'legal_employment':    'legal_employment_score',
            }
            for dim, attr in _MAP.items():
                val = getattr(profile, attr, None)
                if val is not None:
                    scores[dim] = int(val)
            return scores
        except Exception:
            return {}
