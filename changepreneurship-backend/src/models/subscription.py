"""
UserSubscription model — TASK-17
=================================
Tracks per-user subscription tier and status.

Tiers:
  FREE      — Phase 1–4, basic features
  EXPLORER  — Phase 1–5, AI summaries, evidence ledger
  BUILDER   — Phase 1–6, all features except post-journey
  PRO       — All phases + post-journey cockpit + export

Status:
  ACTIVE    — subscription is live
  CANCELLED — cancelled, still active until period_end
  EXPIRED   — past period_end, reverts to FREE
  TRIALING  — in trial period

CEO §17: Subscription gates are warn-only for existing in-progress users.
         New registrations after launch date are hard-gated.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from src.models.assessment import db

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

TIER_FREE = 'FREE'
TIER_EXPLORER = 'EXPLORER'
TIER_BUILDER = 'BUILDER'
TIER_PRO = 'PRO'

ALL_TIERS = [TIER_FREE, TIER_EXPLORER, TIER_BUILDER, TIER_PRO]

STATUS_ACTIVE = 'ACTIVE'
STATUS_CANCELLED = 'CANCELLED'
STATUS_EXPIRED = 'EXPIRED'
STATUS_TRIALING = 'TRIALING'

# Feature access matrix: which tiers can access which features
_FEATURE_TIERS: dict[str, list[str]] = {
    # Phase access — always phase number as string for simplicity
    'phase1': [TIER_FREE, TIER_EXPLORER, TIER_BUILDER, TIER_PRO],
    'phase2': [TIER_FREE, TIER_EXPLORER, TIER_BUILDER, TIER_PRO],
    'phase3': [TIER_FREE, TIER_EXPLORER, TIER_BUILDER, TIER_PRO],
    'phase4': [TIER_FREE, TIER_EXPLORER, TIER_BUILDER, TIER_PRO],
    'phase5': [TIER_EXPLORER, TIER_BUILDER, TIER_PRO],
    'phase6': [TIER_BUILDER, TIER_PRO],
    'phase7': [TIER_PRO],
    # Feature gates
    'ai_summaries': [TIER_EXPLORER, TIER_BUILDER, TIER_PRO],
    'post_journey': [TIER_PRO],
    'export_package': [TIER_BUILDER, TIER_PRO],
    'evidence_ledger': [TIER_EXPLORER, TIER_BUILDER, TIER_PRO],
    'vos': [TIER_BUILDER, TIER_PRO],
    'action_center': [TIER_FREE, TIER_EXPLORER, TIER_BUILDER, TIER_PRO],
}


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------

class UserSubscription(db.Model):
    """One row per user — upsert on tier change."""
    __tablename__ = 'user_subscription'

    id            = db.Column(db.Integer, primary_key=True)
    user_id       = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, unique=True, index=True)
    tier          = db.Column(db.String(20), nullable=False, default=TIER_FREE)
    status        = db.Column(db.String(20), nullable=False, default=STATUS_ACTIVE)
    period_start  = db.Column(db.DateTime, nullable=True)
    period_end    = db.Column(db.DateTime, nullable=True)
    stripe_customer_id      = db.Column(db.String(120), nullable=True)
    stripe_subscription_id  = db.Column(db.String(120), nullable=True)
    created_at    = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at    = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def is_active(self) -> bool:
        """Subscription is currently billable/active (includes trialing)."""
        if self.status not in (STATUS_ACTIVE, STATUS_TRIALING):
            return False
        if self.period_end and datetime.utcnow() > self.period_end:
            return False
        return True

    def effective_tier(self) -> str:
        """Return tier only if subscription is active; else FREE."""
        return self.tier if self.is_active() else TIER_FREE

    def to_dict(self) -> dict:
        return {
            'tier': self.tier,
            'effective_tier': self.effective_tier(),
            'status': self.status,
            'period_end': self.period_end.isoformat() if self.period_end else None,
        }
