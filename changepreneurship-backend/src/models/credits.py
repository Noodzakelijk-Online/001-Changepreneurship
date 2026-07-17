"""
Credit ledger models — Sprint 2 (CEO §8.1 "Venture Credits")
=============================================================
CEO §8.1 is explicit that a flat all-inclusive subscription must NOT be the
platform's primary monetization model. The mandated model is resource-metered
usage priced at actual cost x 2.5, paid for with a credit balance ("Venture
Credits"), on top of a thin subscription layer that only grants dashboard
access + a monthly credit allowance (CEO's "hybrid subscription+metered model").

This file adds the metering layer without removing UserSubscription — the
tier system still gates *phase access*; CreditAccount/CreditLedgerEntry gate
*resource-consuming actions* within whatever phases the tier already allows.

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

# Starter monthly credit allowance per subscription tier — the "hybrid
# subscription+metered model" base layer (CEO §8.1 19790-19805). Deliberately
# simple defaults; institutional/custom allowances are a separate feature.
TIER_MONTHLY_ALLOWANCE = {
    'FREE': 50,
    'EXPLORER': 300,
    'BUILDER': 800,
    'PRO': 2000,
}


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


class CreditLedgerEntry(db.Model):
    """
    Immutable usage record — CEO §8.1 "usage ledger / receipt schema" (19736-19754).
    One row per metered action, whether it succeeded, failed, or was refunded.
    """
    __tablename__ = 'credit_ledger_entry'

    id               = db.Column(db.Integer, primary_key=True)
    user_id          = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    account_id       = db.Column(db.Integer, db.ForeignKey('credit_account.id'), nullable=False)
    action_type      = db.Column(db.String(80), nullable=False)   # e.g. 'ai_insights_report'
    category         = db.Column(db.String(40), nullable=False)   # one of ALL_CATEGORIES
    description      = db.Column(db.String(255), nullable=True)
    actual_cost_eur  = db.Column(db.Float, nullable=False, default=0.0)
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
            'description': self.description,
            'actual_cost_eur': self.actual_cost_eur,
            'billed_credits': self.billed_credits,
            'balance_after': self.balance_after,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'refunded_at': self.refunded_at.isoformat() if self.refunded_at else None,
        }
