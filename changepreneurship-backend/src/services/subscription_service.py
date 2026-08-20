"""
SubscriptionService — TASK-17
================================
Central service for subscription-based feature access checks.

Usage:
    from src.services.subscription_service import SubscriptionService
    svc = SubscriptionService()
    if not svc.can_access(user_id, 'phase5'):
        return jsonify({'error': 'Phase 5 requires EXPLORER tier or above', 'upgrade_url': '/pricing'}), 402

CEO §17: Gates are warn-only for existing in-progress users (is_grandfathered=True).
         New registrations are hard-gated.
"""
from __future__ import annotations

import logging
from typing import Optional

logger = logging.getLogger(__name__)

# Tier ordering for >= comparisons
_TIER_ORDER = {'FREE': 0, 'EXPLORER': 1, 'BUILDER': 2, 'PRO': 3}

# Import constants lazily to avoid circular imports
def _get_feature_tiers():
    from src.models.subscription import _FEATURE_TIERS
    return _FEATURE_TIERS

def _get_tier_free():
    from src.models.subscription import TIER_FREE
    return TIER_FREE


class SubscriptionService:
    """Evaluate feature access for a given user based on their subscription tier."""

    def get_subscription(self, user_id: int):
        """Return the user's UserSubscription row, or None if no row exists."""
        try:
            from src.models.subscription import UserSubscription
            return UserSubscription.query.filter_by(user_id=user_id).first()
        except Exception:
            logger.warning('[SubscriptionService] get_subscription failed for user_id=%d', user_id)
            return None

    def get_effective_tier(self, user_id: int) -> str:
        """Return the user's effective tier (FREE if no active subscription)."""
        sub = self.get_subscription(user_id)
        if sub is None:
            return _get_tier_free()
        return sub.effective_tier()

    def can_access(self, user_id: int, feature: str) -> bool:
        """
        Return True if the user's effective tier can access the given feature.

        If the feature is not in the access matrix, defaults to allow (fail-open
        for unknown features to avoid breaking existing functionality).
        """
        feature_tiers = _get_feature_tiers()
        allowed_tiers = feature_tiers.get(feature)
        if allowed_tiers is None:
            # Unknown feature — fail-open (don't block unrecognised features)
            logger.debug('[SubscriptionService] Unknown feature %r — allowing (fail-open)', feature)
            return True

        try:
            effective_tier = self.get_effective_tier(user_id)
            return effective_tier in allowed_tiers
        except Exception as exc:
            logger.error(
                '[SubscriptionService] can_access check failed '
                'user_id=%d feature=%r error_type=%s',
                user_id,
                feature,
                type(exc).__name__,
            )
            # Fail-open: don't block users due to subscription lookup errors
            return True

    def get_upgrade_info(self, feature: str) -> dict:
        """Return minimum tier required and upgrade URL for a feature."""
        feature_tiers = _get_feature_tiers()
        allowed_tiers = feature_tiers.get(feature, [])
        min_tier = min(allowed_tiers, key=lambda t: _TIER_ORDER.get(t, 0), default='EXPLORER') if allowed_tiers else 'EXPLORER'
        return {
            'feature': feature,
            'minimum_tier': min_tier,
            'upgrade_url': '/pricing',
            'message': f'This feature requires {min_tier} tier or above.',
        }

    def ensure_access(self, user_id: int, feature: str):
        """
        Return None if access is granted, or a (error_dict, 402) tuple to return from route.
        
        Usage:
            gate = subscription_service.ensure_access(user.id, 'phase5')
            if gate:
                return jsonify(gate[0]), gate[1]
        """
        if self.can_access(user_id, feature):
            return None
        info = self.get_upgrade_info(feature)
        return ({'error': info['message'], 'upgrade_url': info['upgrade_url'], 'minimum_tier': info['minimum_tier']}, 402)
