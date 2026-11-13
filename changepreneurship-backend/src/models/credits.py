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
from fractions import Fraction
import sqlalchemy as sa
from sqlalchemy import DDL, event

from src.models.assessment import db
from src.services.ai_execution_policy import AI_INSIGHTS_ATTEMPT_PREFIX, CATEGORY_AI_REASONING
from src.utils.exact_amount import ExactAmount, decimal_amount, exact_amount, public_amount

MARKUP_MULTIPLIER = 2.5
# The former 1.75x institutional rate is retained only to settle historical
# quotes whose approved ledger entry already captured that rate. New quotes
# use the uniform, owner-approved 2.5x formula for every account.
LEGACY_INSTITUTIONAL_MARKUP_MULTIPLIER = 1.75
INSTITUTIONAL_MARKUP_MULTIPLIER = MARKUP_MULTIPLIER  # compatibility alias
ALLOWED_MARKUP_MULTIPLIERS = frozenset({
    MARKUP_MULTIPLIER,
    LEGACY_INSTITUTIONAL_MARKUP_MULTIPLIER,
})
CREDIT_VALUE_EUR = 0.10  # 1 credit = EUR 0.10 of billed price
REVERSAL_LEGACY = 'legacy_whole_credit'
REVERSAL_CENT_EXACT = 'cent_exact_v2'

INSTITUTIONAL_TYPES = frozenset({'UNIVERSITY', 'INCUBATOR', 'NONPROFIT'})
INSTITUTIONAL_VERIFICATION_STATUSES = frozenset({
    'PENDING', 'VERIFIED', 'REJECTED', 'REVOKED',
})

# CEO §8.1 action-type categories (19443-19530).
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

AI_INSIGHTS_CREDIT_DESCRIPTION = 'AI Insights Report token usage'

CHECKOUT_STATUS_CREATING = 'CREATING'
CHECKOUT_STATUS_OPEN = 'OPEN'
CHECKOUT_STATUS_CREDITED = 'CREDITED'
CHECKOUT_STATUS_EXPIRED = 'EXPIRED'
CHECKOUT_STATUS_FAILED = 'FAILED'
CHECKOUT_STATUS_RECONCILIATION_REQUIRED = 'RECONCILIATION_REQUIRED'
CHECKOUT_STATUS_PARTIALLY_REVERSED = 'PARTIALLY_REVERSED'
CHECKOUT_STATUS_REVERSED = 'REVERSED'
CHECKOUT_BLOCKING_STATUSES = (
    CHECKOUT_STATUS_CREATING,
    CHECKOUT_STATUS_OPEN,
    CHECKOUT_STATUS_RECONCILIATION_REQUIRED,
)

# A one-time introduction lets a founder experience a transparent receipt. It
# is not a recurring subscription allowance and never unlocks feature tiers.
INTRODUCTORY_CREDITS = 15


def public_credit_description(description: str | None) -> str | None:
    """Hide internal attempt-fence keys from founder-facing receipts."""
    if (
        isinstance(description, str)
        and description.startswith(AI_INSIGHTS_ATTEMPT_PREFIX)
    ):
        return AI_INSIGHTS_CREDIT_DESCRIPTION
    return description


def billed_credits_for(
    actual_cost_eur: float,
    markup_multiplier: float = MARKUP_MULTIPLIER,
) -> Fraction:
    """Convert attributable EUR cost to credits with deterministic rounding.

    Exact zero remains free. Positive costs are billed proportionally, without
    imposing a minimum whole-credit charge. Fraction arithmetic preserves the
    exact decimal input across the pricing boundary.
    """
    if isinstance(markup_multiplier, bool):
        raise ValueError('Markup multiplier is not an approved pricing tier')
    try:
        multiplier = exact_amount(markup_multiplier)
    except (TypeError, ValueError) as exc:
        raise ValueError('Markup multiplier is not an approved pricing tier') from exc
    if multiplier not in {
        exact_amount(value) for value in ALLOWED_MARKUP_MULTIPLIERS
    }:
        raise ValueError('Markup multiplier is not an approved pricing tier')
    if isinstance(actual_cost_eur, bool):
        raise ValueError('Actual usage cost must be finite and non-negative')
    try:
        cost = exact_amount(actual_cost_eur)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            'Actual usage cost must be finite and non-negative'
        ) from exc
    if cost < 0:
        raise ValueError('Actual usage cost must be finite and non-negative')
    if cost == 0:
        return 0
    credits = cost * multiplier / exact_amount(CREDIT_VALUE_EUR)
    if multiplier == exact_amount(LEGACY_INSTITUTIONAL_MARKUP_MULTIPLIER):
        # Historical quotes under the retired rate were settled in whole
        # credits. Preserve that contract only for those stored snapshots;
        # current 2.5x pricing remains exact and proportional.
        return Fraction(
            (credits.numerator + credits.denominator - 1) // credits.denominator,
            1,
        )
    return credits


class InstitutionalVerificationRequest(db.Model):
    """Human-reviewed organization verification; it does not change usage pricing."""
    __tablename__ = 'institutional_verification_request'
    __table_args__ = (
        db.CheckConstraint(
            "institution_type IN ('UNIVERSITY', 'INCUBATOR', 'NONPROFIT')",
            name='ck_institutional_verification_type',
        ),
        db.CheckConstraint(
            "status IN ('PENDING', 'VERIFIED', 'REJECTED', 'REVOKED')",
            name='ck_institutional_verification_status',
        ),
        db.Index(
            'ix_institutional_verification_status_submitted',
            'status', 'submitted_at',
        ),
        db.Index(
            'ix_institutional_verification_user_submitted',
            'user_id', 'submitted_at', 'id',
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    institution_type = db.Column(db.String(20), nullable=False)
    organization_name = db.Column(db.String(200), nullable=False)
    official_website = db.Column(db.String(500), nullable=False)
    status = db.Column(db.String(20), nullable=False, default='PENDING')
    submitted_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    reviewer_user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='SET NULL'),
        nullable=True,
    )
    review_note = db.Column(db.String(500), nullable=True)

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'institution_type': self.institution_type,
            'organization_name': self.organization_name,
            'official_website': self.official_website,
            'status': self.status,
            'submitted_at': self.submitted_at.isoformat() if self.submitted_at else None,
            'reviewed_at': self.reviewed_at.isoformat() if self.reviewed_at else None,
            'review_note': self.review_note,
        }


class CreditAccount(db.Model):
    """One row per user. balance is denormalized for fast reads; the ledger is authoritative."""
    __tablename__ = 'credit_account'

    id            = db.Column(db.Integer, primary_key=True)
    user_id       = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, unique=True, index=True)
    balance       = db.Column(ExactAmount(), nullable=False, default=0)
    monthly_cap   = db.Column(ExactAmount(), nullable=True)  # None = no cap
    monthly_cap_user_set = db.Column(db.Boolean, nullable=False, default=False)
    monthly_spend = db.Column(ExactAmount(), nullable=False, default=0)
    starter_credits_granted = db.Column(db.Boolean, nullable=False, default=True, server_default=sa.true())
    cycle_started_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    created_at    = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at    = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            'balance': public_amount(self.balance),
            'monthly_cap': public_amount(self.monthly_cap),
            'monthly_cap_user_set': self.monthly_cap_user_set,
            'monthly_spend': public_amount(self.monthly_spend),
            'starter_credits_granted': bool(self.starter_credits_granted),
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
            'reversed_amount_cents >= 0 '
            'AND reversed_amount_cents <= amount_cents',
            name='ck_credit_checkout_intent_reversed_amount',
        ),
        db.CheckConstraint(
            'CAST(reversed_credits AS NUMERIC) >= 0 AND CAST(reversed_credits AS NUMERIC) <= credits',
            name='ck_credit_checkout_intent_reversed_credits',
        ),
        db.CheckConstraint(
            "status IN ('CREATING', 'OPEN', 'CREDITED', 'EXPIRED', "
            "'FAILED', 'RECONCILIATION_REQUIRED', "
            "'PARTIALLY_REVERSED', 'REVERSED')",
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
        db.ForeignKey(
            'user.id',
            name='fk_credit_checkout_intent_user_id',
            ondelete='SET NULL',
        ),
        nullable=True,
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
    provider_payment_intent_id = db.Column(
        db.String(255),
        nullable=True,
        unique=True,
        index=True,
    )
    provider_charge_id = db.Column(
        db.String(255),
        nullable=True,
        unique=True,
        index=True,
    )
    provider_livemode = db.Column(db.Boolean, nullable=True)
    reversed_amount_cents = db.Column(
        db.Integer,
        nullable=False,
        default=0,
    )
    reversed_credits = db.Column(
        ExactAmount(),
        nullable=False,
        default=0,
    )
    # Historical purchases retain their original policy, including late events.
    # Only creation of a new hosted checkout explicitly selects cent_exact_v2.
    reversal_calculation_version = db.Column(
        db.String(32), nullable=False, default=REVERSAL_LEGACY,
        server_default=REVERSAL_LEGACY,
    )
    reconciliation_required = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
    )
    expires_at = db.Column(db.DateTime, nullable=False)
    resolved_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )


class CreditPurchaseAdjustment(db.Model):
    """Minimal semantic Refund/Dispute state for one credit purchase.

    Provider payloads are never retained.  The direct owner link exists only
    while the account is active and is nulled during erasure; the opaque
    checkout link remains for late financial reconciliation.
    """
    __tablename__ = 'credit_purchase_adjustment'
    __table_args__ = (
        db.UniqueConstraint(
            'provider_object_id',
            name='uq_credit_purchase_adjustment_provider_object_id',
        ),
        db.CheckConstraint(
            "kind IN ('REFUND', 'DISPUTE')",
            name='ck_credit_purchase_adjustment_kind',
        ),
        db.CheckConstraint(
            'amount_cents > 0',
            name='ck_credit_purchase_adjustment_positive_amount',
        ),
        db.CheckConstraint(
            'effective_amount_cents >= 0 '
            'AND effective_amount_cents <= amount_cents',
            name='ck_credit_purchase_adjustment_effective_amount',
        ),
        db.Index(
            'ix_credit_purchase_adjustment_intent_kind',
            'checkout_intent_id',
            'kind',
        ),
        db.Index(
            'ix_credit_purchase_adjustment_user_created',
            'user_id',
            'created_at',
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    checkout_intent_id = db.Column(
        db.Integer,
        db.ForeignKey(
            'credit_checkout_intent.id',
            name='fk_credit_purchase_adjustment_checkout_intent_id',
            ondelete='RESTRICT',
        ),
        nullable=False,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey(
            'user.id',
            name='fk_credit_purchase_adjustment_user_id',
            ondelete='SET NULL',
        ),
        nullable=True,
    )
    provider_object_id = db.Column(db.String(255), nullable=False)
    provider_charge_id = db.Column(db.String(255), nullable=True, index=True)
    kind = db.Column(db.String(16), nullable=False)
    status = db.Column(db.String(64), nullable=False)
    amount_cents = db.Column(db.Integer, nullable=False)
    effective_amount_cents = db.Column(
        db.Integer,
        nullable=False,
        default=0,
    )
    is_active = db.Column(db.Boolean, nullable=False, default=False)
    provider_event_id = db.Column(db.String(255), nullable=False)
    last_event_created = db.Column(db.BigInteger, nullable=False, default=0)
    last_financial_event_created = db.Column(
        db.BigInteger,
        nullable=False,
        default=0,
    )
    last_financial_event_type = db.Column(db.String(64), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )


class StripeWebhookEvent(db.Model):
    """Transactional inbox entry for one verified Stripe Event delivery."""
    __tablename__ = 'stripe_webhook_event'

    event_id = db.Column(db.String(255), primary_key=True)
    event_type = db.Column(db.String(128), nullable=False)
    livemode = db.Column(db.Boolean, nullable=False)
    event_created = db.Column(db.BigInteger, nullable=False, default=0)
    result = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    processed_at = db.Column(db.DateTime, nullable=True)


class CreditLedgerEntry(db.Model):
    """
    Immutable usage record — CEO §8.1 "usage ledger / receipt schema" (19736-19754).
    One row per metered action, whether it succeeded, failed, or was refunded.
    """
    __tablename__ = 'credit_ledger_entry'
    __table_args__ = (
        db.UniqueConstraint('approval_fingerprint', name='uq_credit_approval_fingerprint'),
        db.CheckConstraint('approval_fingerprint IS NULL OR '
            "(length(approval_fingerprint) = 64 AND action_type = 'ai_insights_report')",
            name='ck_credit_approval_fingerprint'),
        db.Index('uq_credit_ledger_entry_id_user', 'id', 'user_id', unique=True),
        db.Index(
            'ix_credit_ledger_entry_user_created_id',
            'user_id',
            'created_at',
            'id',
        ),
        db.CheckConstraint(
            'CAST(reversed_credits AS NUMERIC) >= 0',
            name='ck_credit_ledger_entry_reversed_credits',
        ),
        db.CheckConstraint(
            'reversed_amount_cents >= 0',
            name='ck_credit_ledger_entry_reversed_amount',
        ),
    )

    id               = db.Column(db.Integer, primary_key=True)
    user_id          = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    account_id       = db.Column(db.Integer, db.ForeignKey('credit_account.id'), nullable=False)
    action_type      = db.Column(db.String(80), nullable=False)   # e.g. 'ai_insights_report'
    category         = db.Column(db.String(40), nullable=False)   # one of ALL_CATEGORIES
    description      = db.Column(db.String(255), nullable=True)
    # Nullable historical rows are never backfilled with invented approvals.
    approval_fingerprint = db.Column(db.String(64), nullable=True)
    actual_cost_eur  = db.Column(db.Float, nullable=False, default=0.0)
    actual_cost_eur_exact = db.Column(ExactAmount(), nullable=True)
    calculation_version = db.Column(db.String(32), nullable=False, default='legacy_whole_credit')
    input_tokens     = db.Column(db.Integer, nullable=False, default=0)
    output_tokens    = db.Column(db.Integer, nullable=False, default=0)
    provider         = db.Column(db.String(80), nullable=True)
    model            = db.Column(db.String(160), nullable=True)
    payment_provider = db.Column(db.String(40), nullable=True)
    provider_reference = db.Column(db.String(255), nullable=True, unique=True, index=True)
    billed_credits   = db.Column(ExactAmount(), nullable=False, default=0)
    markup_multiplier = db.Column(db.Numeric(4, 2), nullable=False, default=MARKUP_MULTIPLIER)
    reversed_credits = db.Column(ExactAmount(), nullable=False, default=0)
    reversal_calculation_version = db.Column(
        db.String(32), nullable=False, default=REVERSAL_LEGACY,
        server_default=REVERSAL_LEGACY,
    )
    reversed_amount_cents = db.Column(db.Integer, nullable=False, default=0)
    balance_after    = db.Column(ExactAmount(), nullable=False)
    status           = db.Column(db.String(20), nullable=False, default=STATUS_CHARGED)
    created_at       = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    refunded_at      = db.Column(db.DateTime, nullable=True)

    def to_dict(self) -> dict:
        purchased_credits = (
            abs(self.billed_credits)
            if self.payment_provider and self.status == STATUS_CREDITED
            else None
        )
        reversal_status = None
        if purchased_credits is not None and self.reversed_credits:
            reversal_status = (
                CHECKOUT_STATUS_REVERSED
                if self.reversed_credits >= purchased_credits
                else CHECKOUT_STATUS_PARTIALLY_REVERSED
            )
        return {
            'id': self.id,
            'action_type': self.action_type,
            'category': self.category,
            'description': public_credit_description(self.description),
            'actual_cost_eur': self.actual_cost_eur,
            'actual_cost_eur_exact': (
                decimal_amount(self.actual_cost_eur_exact)
                if self.actual_cost_eur_exact is not None else None
            ),
            'calculation_version': self.calculation_version,
            'input_tokens': self.input_tokens,
            'output_tokens': self.output_tokens,
            'provider': self.provider,
            'model': self.model,
            'payment_provider': self.payment_provider,
            'provider_reference': self.provider_reference,
            'billed_credits': public_amount(self.billed_credits),
            'markup_multiplier': float(self.markup_multiplier or MARKUP_MULTIPLIER),
            'reversed_credits': public_amount(self.reversed_credits),
            'reversed_amount_eur': self.reversed_amount_cents / 100,
            'net_credited_credits': (
                public_amount(purchased_credits - self.reversed_credits)
                if purchased_credits is not None
                else None
            ),
            'reversal_status': reversal_status,
            'balance_after': public_amount(self.balance_after),
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'refunded_at': self.refunded_at.isoformat() if self.refunded_at else None,
        }


APPROVAL_GUARD = """
CREATE FUNCTION cp_credit_approval_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.approval_fingerprint IS DISTINCT FROM OLD.approval_fingerprint THEN
    RAISE EXCEPTION 'Consumed approval identity is immutable' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END $$
"""
for statement in (APPROVAL_GUARD, 'CREATE TRIGGER credit_approval_immutable BEFORE UPDATE '
        'ON credit_ledger_entry FOR EACH ROW EXECUTE FUNCTION cp_credit_approval_guard()'):
    event.listen(CreditLedgerEntry.__table__, 'after_create', DDL(statement).execute_if(dialect='postgresql'))
event.listen(CreditLedgerEntry.__table__, 'after_drop',
    DDL('DROP FUNCTION cp_credit_approval_guard()').execute_if(dialect='postgresql'))
event.listen(CreditLedgerEntry.__table__, 'after_create', DDL(
    'CREATE TRIGGER credit_approval_immutable BEFORE UPDATE OF approval_fingerprint '
    'ON credit_ledger_entry WHEN NEW.approval_fingerprint IS NOT OLD.approval_fingerprint '
    "BEGIN SELECT RAISE(ABORT, 'Consumed approval identity is immutable'); END"
).execute_if(dialect='sqlite'))
