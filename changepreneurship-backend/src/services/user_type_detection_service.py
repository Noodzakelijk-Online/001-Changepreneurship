"""
UserTypeDetectionService — Sprint P4
======================================
Detects the founder's user type from Phase 1 assessment responses
and onboarding inputs. Stores durable user_type on the User model.

User types (6 priority types per CEO doc):
  SIDE_HUSTLER      — has traction/paying customers; validate the evidence before routing
  CAREER_SWITCHER   — employed; financial/legal runway is critical first check
  IMPACT_FOUNDER    — mission/non-profit/social; language adapts
  FAILED_FOUNDER    — previous venture; focus on what changed without bypassing gates
  LOCAL_SERVICE     — local business, no startup jargon, focus on ops/cash flow
  DEEP_TECH         — academic/IP-heavy; commercialisation path emphasis
  STANDARD          — default; no special routing
"""
import logging
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger(__name__)

# Keywords per type for quick heuristic detection
_TYPE_SIGNALS = {
    'SIDE_HUSTLER': [
        'side hustle', 'side project', 'paying customer', 'revenue', 'already selling',
        'part-time', 'part time', 'side income', 'existing customers', 'first sale',
        'monthly recurring', 'freelance income',
    ],
    'CAREER_SWITCHER': [
        'leaving job', 'quit job', 'quit my job', 'employed', 'employment',
        'notice period', 'non-compete', 'non compete', 'redundancy', 'made redundant',
        'career change', 'full-time transition', 'resigning',
    ],
    'IMPACT_FOUNDER': [
        'non-profit', 'nonprofit', 'social enterprise', 'beneficiary', 'mission',
        'impact', 'charity', 'ngo', 'community benefit', 'social good',
        'sustainability', 'purpose-driven', 'b corp',
    ],
    'FAILED_FOUNDER': [
        'previous startup', 'failed startup', 'failed venture', 'shut down',
        'closed my company', 'previous company', 'learnt from failure',
        'tried before', 'not my first', 'second venture', 'pivot from',
    ],
    'LOCAL_SERVICE': [
        'local business', 'local market', 'local area', 'my city', 'neighbourhood',
        'service business', 'plumbing', 'cleaning', 'landscaping', 'trade business',
        'brick and mortar', 'physical location', 'in-person service',
    ],
    'DEEP_TECH': [
        'phd', 'academic', 'university spin-out', 'patent', 'ip', 'intellectual property',
        'deep tech', 'research', 'r&d', 'laboratory', 'clinical', 'regulated industry',
        'medical device', 'biotech', 'algorithm', 'proprietary technology',
    ],
}

_FINANCIAL_RISK_SIGNALS = [
    'no savings', 'debt', 'loan', 'behind on rent', 'financial pressure',
    'can\'t afford', 'money problems', 'broke', 'overdraft', 'stressed about money',
    'survival mode', 'financial crisis',
]

_BURNOUT_SIGNALS = [
    'overwhelmed', 'burnt out', 'burnout', 'exhausted', 'no energy',
    'working 60 hours', 'working 70 hours', 'working 80 hours',
    'can\'t sleep', 'mental health', 'anxiety', 'depression', 'stressed',
]

_LEGAL_SECTORS = [
    'healthcare', 'health care', 'medical', 'pharmaceutical', 'food', 'childcare',
    'child care', 'financial services', 'fintech', 'insurance', 'legal services',
    'construction', 'alcohol', 'cannabis', 'education for children',
]


class UserTypeDetectionService:
    """Detect and classify the founder user type from text responses."""

    def detect_from_text(self, text: str) -> str:
        """
        Heuristic detection from free-text (onboarding answers, Phase 1 responses).
        Returns the best-match user type key or 'STANDARD'.
        """
        if not text:
            return 'STANDARD'
        text_lower = text.lower()
        scores = {t: 0 for t in _TYPE_SIGNALS}
        for user_type, signals in _TYPE_SIGNALS.items():
            for signal in signals:
                if signal in text_lower:
                    scores[user_type] += 1

        best_type = max(scores, key=scores.get)
        if scores[best_type] == 0:
            return 'STANDARD'
        return best_type

    def detect_from_responses(self, responses: list) -> str:
        """
        Detect user type from a list of Phase 1 assessment response dicts.
        Each response should have a 'response_text' or 'response_data' key.
        """
        combined_text = ' '.join(
            str(r.get('response_text') or r.get('response_data') or '')
            for r in (responses or [])
        )
        return self.detect_from_text(combined_text)

    def has_financial_risk(self, text: str) -> bool:
        """True if text contains signals of financial distress."""
        t = text.lower()
        return any(signal in t for signal in _FINANCIAL_RISK_SIGNALS)

    def has_burnout_risk(self, text: str) -> bool:
        """True if text signals burnout or extreme overwork."""
        t = text.lower()
        return any(signal in t for signal in _BURNOUT_SIGNALS)

    def has_legal_sector(self, text: str) -> bool:
        """True if the venture operates in a regulated sector."""
        t = text.lower()
        return any(sector in t for sector in _LEGAL_SECTORS)

    def get_adaptive_flags(self, text: str) -> dict:
        """Return all adaptive routing flags from a text blob."""
        user_type = self.detect_from_text(text)
        return {
            'user_type': user_type,
            'financial_risk': self.has_financial_risk(text),
            'burnout_risk': self.has_burnout_risk(text),
            'legal_sector': self.has_legal_sector(text),
            'skip_phases': self._skip_phases(user_type),
            'language_mode': self._language_mode(user_type),
            'priority_check': self._priority_check(user_type),
        }

    def _skip_phases(self, user_type: str) -> list:
        """Keep ordered phase gates; profile classification is not skip evidence."""
        # Preserve the response field for API compatibility, but do not let a
        # text-derived user type bypass core phases. Evidence-backed re-entry or
        # skip rules need a separate validated routing contract.
        return []

    def _language_mode(self, user_type: str) -> str:
        """Language adaptation mode."""
        if user_type == 'IMPACT_FOUNDER':
            return 'IMPACT'   # beneficiary/mission language
        if user_type == 'LOCAL_SERVICE':
            return 'LOCAL'    # no startup jargon
        if user_type == 'DEEP_TECH':
            return 'TECH'     # IP/commercialisation emphasis
        return 'STANDARD'

    def _priority_check(self, user_type: str) -> Optional[str]:
        """What must be checked first for this user type."""
        if user_type == 'CAREER_SWITCHER':
            return 'FINANCIAL_RUNWAY'   # Check runway + non-compete before anything
        if user_type == 'SIDE_HUSTLER':
            return 'EVIDENCE_QUALITY'  # Validate that paying customer claim is real
        return None

    def update_user_type(self, user, new_type: str) -> None:
        """Persist detected user_type to User model if changed."""
        from src.models.assessment import db
        try:
            current = getattr(user, 'user_type', None)
            if current != new_type:
                user.user_type = new_type
                if hasattr(user, 'user_type_detected_at'):
                    user.user_type_detected_at = datetime.now(timezone.utc)
                db.session.commit()
                logger.info('[P4] user_type updated user=%d %s→%s', user.id, current, new_type)
        except Exception as exc:
            logger.error(
                '[P4] Failed to update user_type error_type=%s',
                type(exc).__name__,
            )
