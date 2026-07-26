"""
Credit service — Sprint 2
==========================
Owns all balance math for the Venture Credits ledger (src/models/credits.py).
Callers never touch CreditAccount.balance directly — they go through
charge()/refund() so the ledger and the denormalized balance never drift apart.

CEO §8.1 non-negotiable (19863-19879): a metered action must be blocked (not
silently allowed and billed later) if it would exceed the user's balance or
monthly cap — no hidden meter, no surprise debt.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from src.models.assessment import db, User
from src.models.credits import (
    CreditAccount, CreditLedgerEntry,
    INTRODUCTORY_CREDITS, STATUS_CHARGED, STATUS_CREDITED, STATUS_REFUNDED,
    billed_credits_for,
)

def get_or_create_account(user_id: int, *, for_update: bool = False) -> CreditAccount:
    # The account row may not exist yet, so serialize first creation on the
    # stable owner row before checking the unique user_id account key.
    User.query.filter_by(id=user_id).with_for_update().first()
    query = CreditAccount.query.filter_by(user_id=user_id)
    if for_update:
        query = query.with_for_update()
    account = query.first()
    if account:
        # Retire the old tier-derived cap without granting recurring credits.
        if account.monthly_cap in {50, 300, 800, 2000}:
            account.monthly_cap = None
            db.session.flush()
        return account

    account = CreditAccount(
        user_id=user_id,
        balance=INTRODUCTORY_CREDITS,
        monthly_cap=None,
        monthly_spend=0,
        cycle_started_at=datetime.utcnow(),
    )
    db.session.add(account)
    db.session.flush()
    return account


def get_balance(user_id: int) -> dict:
    account = get_or_create_account(user_id, for_update=True)
    db.session.commit()
    return account.to_dict()


def get_history(user_id: int, limit: int = 50) -> list[dict]:
    rows = (
        CreditLedgerEntry.query
        .filter_by(user_id=user_id)
        .order_by(CreditLedgerEntry.created_at.desc())
        .limit(limit)
        .all()
    )
    return [r.to_dict() for r in rows]


def estimate_credits(actual_cost_eur: float) -> int:
    return billed_credits_for(actual_cost_eur)


def charge(
    user_id: int,
    action_type: str,
    category: str,
    actual_cost_eur: float,
    description: Optional[str] = None,
    input_tokens: int = 0,
    output_tokens: int = 0,
    provider: Optional[str] = None,
    model: Optional[str] = None,
) -> tuple[bool, dict]:
    """
    Attempt to charge a metered action. Returns (allowed, info).

    info on success: {'entry': dict, 'balance': int}
    info on rejection: {'error': str, 'balance': int, 'required': int}

    CEO §8.1 "No incurred cost means no passed-on cost" (19980-19983): if
    actual_cost_eur is 0, the action is logged but never blocks or costs credits.
    """
    account = get_or_create_account(user_id, for_update=True)
    credits_needed = billed_credits_for(actual_cost_eur)

    if credits_needed > 0:
        if account.balance < credits_needed:
            db.session.commit()
            return False, {
                'error': 'INSUFFICIENT_CREDITS',
                'balance': account.balance,
                'required': credits_needed,
            }
        if account.monthly_cap is not None and account.monthly_spend + credits_needed > account.monthly_cap:
            db.session.commit()
            return False, {
                'error': 'MONTHLY_CAP_REACHED',
                'balance': account.balance,
                'required': credits_needed,
                'monthly_cap': account.monthly_cap,
                'monthly_spend': account.monthly_spend,
            }

    account.balance -= credits_needed
    account.monthly_spend += credits_needed
    db.session.flush()

    entry = CreditLedgerEntry(
        user_id=user_id,
        account_id=account.id,
        action_type=action_type,
        category=category,
        description=description,
        actual_cost_eur=actual_cost_eur,
        input_tokens=max(0, int(input_tokens or 0)),
        output_tokens=max(0, int(output_tokens or 0)),
        provider=provider,
        model=model,
        billed_credits=credits_needed,
        balance_after=account.balance,
        status=STATUS_CHARGED,
    )
    db.session.add(entry)
    db.session.commit()

    return True, {'entry': entry.to_dict(), 'balance': account.balance}


def settle_quote(
    entry_id: int,
    user_id: int,
    actual_cost_eur: float,
    input_tokens: int,
    output_tokens: int,
    provider: Optional[str] = None,
    model: Optional[str] = None,
) -> dict | None:
    """Settle a conservative token quote to actual provider-reported usage.

    Quotes must never be increased after a provider call.  Any unused reserved
    credits are returned immediately, so the receipt shows the actual cost.
    """
    entry = CreditLedgerEntry.query.filter_by(id=entry_id, user_id=user_id).first()
    if not entry:
        return None
    account = CreditAccount.query.filter_by(id=entry.account_id).with_for_update().first()
    # The entry was read before the account lock so another settlement/refund
    # may have changed it while we waited. Refresh and validate only now.
    db.session.refresh(entry)
    if entry.status != STATUS_CHARGED:
        return None
    actual_credits = billed_credits_for(actual_cost_eur)
    if actual_credits > entry.billed_credits:
        raise ValueError("Actual usage exceeds the approved usage quote")

    refund_credits = entry.billed_credits - actual_credits
    if account and refund_credits:
        account.balance += refund_credits
        account.monthly_spend = max(0, account.monthly_spend - refund_credits)

    entry.actual_cost_eur = actual_cost_eur
    entry.input_tokens = max(0, int(input_tokens or 0))
    entry.output_tokens = max(0, int(output_tokens or 0))
    entry.provider = provider or entry.provider
    entry.model = model or entry.model
    entry.billed_credits = actual_credits
    if account:
        entry.balance_after = account.balance
    db.session.commit()
    return entry.to_dict()


def grant_paid_credits(
    user_id: int,
    credits: int,
    amount_eur: float,
    provider: str,
    provider_reference: str,
) -> tuple[dict, bool]:
    """Credit a verified payment exactly once.

    The payment provider reference is unique in the ledger, making webhook
    retries safe.  Positive balance changes are recorded separately from usage
    charges and never affect the monthly usage spend.
    """
    if credits <= 0 or amount_eur <= 0 or not provider_reference:
        raise ValueError("A positive credit purchase with a provider reference is required")
    existing = CreditLedgerEntry.query.filter_by(provider_reference=provider_reference).first()
    if existing:
        return existing.to_dict(), False

    account = get_or_create_account(user_id, for_update=True)
    # A concurrent webhook may have committed the same provider reference
    # while this request waited for the account row lock.  Re-check the unique
    # idempotency key inside that lock before mutating the balance.
    existing = (
        CreditLedgerEntry.query
        .filter_by(provider_reference=provider_reference)
        .with_for_update()
        .first()
    )
    if existing:
        receipt = existing.to_dict()
        db.session.rollback()
        return receipt, False

    account.balance += credits
    entry = CreditLedgerEntry(
        user_id=user_id,
        account_id=account.id,
        action_type="credit_replenishment",
        category="CREDIT_PURCHASE",
        description=f"Prepaid {credits} credits via {provider}",
        actual_cost_eur=amount_eur,
        payment_provider=provider,
        provider_reference=provider_reference,
        # Negative means balance was funded, not that a metered action charged
        # the founder.  The receipt remains in the same immutable ledger.
        billed_credits=-credits,
        balance_after=account.balance,
        status=STATUS_CREDITED,
    )
    db.session.add(entry)
    db.session.commit()
    return entry.to_dict(), True


def refund(entry_id: int, user_id: int) -> bool:
    """Reverse a charge (CEO §8.1 refund rules, 19770-19786) — e.g. the action failed after billing."""
    entry = CreditLedgerEntry.query.filter_by(id=entry_id, user_id=user_id).first()
    if not entry:
        return False

    account = CreditAccount.query.filter_by(id=entry.account_id).with_for_update().first()
    # Re-read the mutable receipt state after obtaining the shared account lock
    # so concurrent refunds cannot both credit the same charged entry.
    db.session.refresh(entry)
    if entry.status != STATUS_CHARGED:
        return False
    if account:
        account.balance += entry.billed_credits
        account.monthly_spend = max(0, account.monthly_spend - entry.billed_credits)

    entry.status = STATUS_REFUNDED
    entry.refunded_at = datetime.utcnow()
    db.session.commit()
    return True
