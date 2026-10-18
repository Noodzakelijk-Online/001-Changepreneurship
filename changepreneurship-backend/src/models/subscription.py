"""Legacy recurring-subscription record retained for billing/data safety.

Changepreneurship's current commercial model is pay-per-use, with no access
tiers. This table is not a source of feature entitlements and is not written by
the current checkout flow. It remains available only to recognize any legacy
recurring Stripe agreement before account erasure, and to preserve existing
records until a separately approved financial-data retention/migration plan.
"""
from __future__ import annotations

from datetime import datetime

from src.models.assessment import db

STATUS_ACTIVE = 'ACTIVE'
STATUS_CANCELLED = 'CANCELLED'
STATUS_EXPIRED = 'EXPIRED'
STATUS_TRIALING = 'TRIALING'

class UserSubscription(db.Model):
    """Preserve a legacy subscription row for cleanup and data portability."""
    __tablename__ = 'user_subscription'

    id            = db.Column(db.Integer, primary_key=True)
    user_id       = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, unique=True, index=True)
    # Historical metadata only; no route or service may use this for access.
    tier          = db.Column(db.String(20), nullable=False, default='FREE')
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
