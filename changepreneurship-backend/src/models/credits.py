"""
Credit ledger models — Sprint 2 (CEO §8.1 "Venture Credits")
=============================================================
CEO §8.1 is explicit that a flat all-inclusive subscription must NOT be the
platform's monetization model. The mandated model is resource-metered usage
priced at actual cost x 2.5 and paid from a transparent credit balance.

Pricing constants (CEO §8.1, worked examples 19883-19908):
  actual cost EUR 0.40 -> billed EUR 1.00 (10 credits)
  actual cost EUR 3.20 -> billed EUR 8.00 (80 credits)
  actual cost EUR 8.00 -> billed EUR 20.00 (200 credits)
  => 1 credit = EUR 0.10 of billed price; billed price = actual cost x 2.5.
"""
from __future__ import annotations

from datetime import datetime

from src.models.assessment import db

MARKUP_MULTIPLIER = 2.5
CREDIT_VALUE_EUR = 0.10  # 1 credit = EUR 0.10 of billed price

# CEO §8.1 action-type categories (19443-19530).
CATEGORY_AI_REASONING = 'AI_REASONING'
CATEGORY_DOCUMENT_GENERATION = 'DOCUMENT_GENERATION'
CATEGORY_RESEARCH = 'RESEARCH'
CATEGORY_CONNECTED_DATA = 'CONNECTED_DATA'
CATEGORY_AUTOMATION = 'AUTOMATION'
CATEGORY_OUTREACH = 'OUTREACH'
CATEGORY_MONITORING = 'MONITORING'
ALL_CATEGORIES = (
    CATEGORY_AI_REASONING, CATEGORY_DOCUMENT_GENERATION, CATEGORY_RESEARCH,
    CATEGORY_CONNECTED_DATA, CATEGORY_AUTOMATION, CATEGORY_OUTREACH, CATEGORY_MONITORING,
)

STATUS_CHARGED = 'CHARGED'
STATUS_REFUNDED = 'REFUNDED'
STATUS_FAILED = 'FAILED'
STATUS_CREDITED = 'CREDITED'

AI_INSIGHTS_ATTEMPT_PREFIX = 'ai-insights-attempt:v1:'
AI_INSIGHTS_CREDIT_DESCRIPTION = 'AI Insights Report token usage'

CHECKOUT_STATUS_CREATING = 'CREATING'
CHECKOUT_STATUS_OPEN = 'OPEN'
CHECKOUT_STATUS_CREDITED = 'CREDITED'
CHECKOUT_STATUS_EXPIRED = 'EXPIRED'
CHECKOUT_STATUS_FAILED = 'FAILED'
CHECKOUT_STATUS_RECONCILIATION_REQUIRED = 'RECONCILIATION_REQUIRED'
CHECKOUT_BLOCKING_STATUSES = (
    CHECKOUT_STATUS_CREATING,
    CHECKOUT_STATUS_OPEN,
    CHECKOUT_STATUS_RECONCILIATION_REQUIRED,
)

# A one-time introduction lets a founder experience a transparent receipt. It
# is not a recurring subscription allowance and never unlocks feature tiers.
INTRODUCTORY_CREDITS = 50


def public_credit_description(description: str | None) -> str | None:
    """Hide internal attempt-fence keys from founder-facing receipts."""
    if (
        isinstance(description, str)
        and description.startswith(AI_INSIGHTS_ATTEMPT_PREFIX)
    ):
        return AI_INSIGHTS_CREDIT_DESCRIPTION
    return description


def billed_credits_for(actual_cost_eur: float) -> int:
    """actual cost (EUR) -> credits to charge, per the CEO markup formula."""
    billed_eur = max(0.0, actual_cost_eur) * MARKUP_MULTIPLIER
    return round(billed_eur / CREDIT_VALUE_EUR)


class CreditAccount(db.Model):
    """One row per user. balance is denormalized for fast reads; the ledger is authoritative."""
    __tablename__ = 'credit_account'

    id            = db.Column(db.Integer, primary_key=True)
    user_id       = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, unique=True, index=True)
    balance       = db.Column(db.Integer, nullable=False, default=0)
    monthly_cap   = db.Column(db.Integer, nullable=True)  # None = no cap
    monthly_spend = db.Column(db.Integer, nullable=False, default=0)
    cycle_started_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    created_at    = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at    = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            'balance': self.balance,
            'monthly_cap': self.monthly_cap,
            'monthly_spend': self.monthly_spend,
            'cycle_started_at': self.cycle_started_at.isoformat() if self.cycle_started_at else None,
        }


class CreditCheckoutIntent(db.Model):
    """Durable local counterpart of one Stripe-hosted credit Checkout Session."""
    __tablename__ = 'credit_checkout_intent'
    __table_args__ = (
        db.UniqueConstraint(
            'checkout_key',
            name='uq_credit_checkout_intent_checkout_key',
        ),
        db.UniqueConstraint(
            'provider_session_id',
            name='uq_credit_checkout_intent_provider_session_id',
        ),
        db.CheckConstraint(
            'credits > 0',
            name='ck_credit_checkout_intent_positive_credits',
        ),
        db.CheckConstraint(
            'amount_cents > 0',
            name='ck_credit_checkout_intent_positive_amount',
        ),
        db.CheckConstraint(
            "status IN ('CREATING', 'OPEN', 'CREDITED', 'EXPIRED', "
            "'FAILED', 'RECONCILIATION_REQUIRED')",
            name='ck_credit_checkout_intent_status',
        ),
        db.Index(
            'ix_credit_checkout_intent_user_status',
            'user_id',
            'status',
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    checkout_key = db.Column(db.String(64), nullable=False)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='RESTRICT'),
        nullable=False,
    )
    credits = db.Column(db.Integer, nullable=False)
    amount_cents = db.Column(db.Integer, nullable=False)
    currency = db.Column(db.String(3), nullable=False, default='eur')
    status = db.Column(
        db.String(32),
        nullable=False,
        default=CHECKOUT_STATUS_CREATING,
    )
    provider_session_id = db.Column(db.String(255), nullable=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    resolved_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )


class CreditLedgerEntry(db.Model):
    """
    Immutable usage record — CEO §8.1 "usage ledger / receipt schema" (19736-19754).
    One row per metered action, whether it succeeded, failed, or was refunded.
    """
    __tablename__ = 'credit_ledger_entry'
    __table_args__ = (
        db.Index(
            'ix_credit_ledger_entry_user_created_id',
            'user_id',
            'created_at',
            'id',
        ),
    )

    id               = db.Column(db.Integer, primary_key=True)
    user_id          = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    account_id       = db.Column(db.Integer, db.ForeignKey('credit_account.id'), nullable=False)
    action_type      = db.Column(db.String(80), nullable=False)   # e.g. 'ai_insights_report'
    category         = db.Column(db.String(40), nullable=False)   # one of ALL_CATEGORIES
    description      = db.Column(db.String(255), nullable=True)
    actual_cost_eur  = db.Column(db.Float, nullable=False, default=0.0)
    input_tokens     = db.Column(db.Integer, nullable=False, default=0)
    output_tokens    = db.Column(db.Integer, nullable=False, default=0)
    provider         = db.Column(db.String(80), nullable=True)
    model            = db.Column(db.String(160), nullable=True)
    payment_provider = db.Column(db.String(40), nullable=True)
    provider_reference = db.Column(db.String(255), nullable=True, unique=True, index=True)
    billed_credits   = db.Column(db.Integer, nullable=False, default=0)
    balance_after    = db.Column(db.Integer, nullable=False)
    status           = db.Column(db.String(20), nullable=False, default=STATUS_CHARGED)
    created_at       = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    refunded_at      = db.Column(db.DateTime, nullable=True)

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'action_type': self.action_type,
            'category': self.category,
            'description': public_credit_description(self.description),
            'actual_cost_eur': self.actual_cost_eur,
            'input_tokens': self.input_tokens,
            'output_tokens': self.output_tokens,
            'provider': self.provider,
            'model': self.model,
            'payment_provider': self.payment_provider,
            'provider_reference': self.provider_reference,
            'billed_credits': self.billed_credits,
            'balance_after': self.balance_after,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'refunded_at': self.refunded_at.isoformat() if self.refunded_at else None,
        }
