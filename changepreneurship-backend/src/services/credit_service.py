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

from datetime import datetime, timedelta
from typing import Optional

from src.models.assessment import db
from src.models.credits import (
    CreditAccount, CreditLedgerEntry,
    TIER_MONTHLY_ALLOWANCE, STATUS_CHARGED, STATUS_REFUNDED,
    billed_credits_for,
)

CYCLE_LENGTH_DAYS = 30


def _current_tier(user_id: int) -> str:
    try:
        from src.models.subscription import UserSubscription, TIER_FREE
        sub = UserSubscription.query.filter_by(user_id=user_id).first()
        return sub.effective_tier() if sub else TIER_FREE
    except Exception:
        return 'FREE'


def get_or_create_account(user_id: int) -> CreditAccount:
    account = CreditAccount.query.filter_by(user_id=user_id).first()
    if account:
        _maybe_reset_cycle(account, user_id)
        return account

    allowance = TIER_MONTHLY_ALLOWANCE.get(_current_tier(user_id), TIER_MONTHLY_ALLOWANCE['FREE'])
    account = CreditAccount(
        user_id=user_id,
        balance=allowance,
        monthly_cap=allowance,
        monthly_spend=0,
        cycle_started_at=datetime.utcnow(),
    )
    db.session.add(account)
    db.session.flush()
    return account


def _maybe_reset_cycle(account: CreditAccount, user_id: int) -> None:
    """Roll the monthly allowance forward if the 30-day cycle has elapsed."""
    if datetime.utcnow() - account.cycle_started_at < timedelta(days=CYCLE_LENGTH_DAYS):
        return
    allowance = TIER_MONTHLY_ALLOWANCE.get(_current_tier(user_id), TIER_MONTHLY_ALLOWANCE['FREE'])
    account.balance = allowance
    account.monthly_cap = allowance
    account.monthly_spend = 0
    account.cycle_started_at = datetime.utcnow()
    db.session.flush()


def get_balance(user_id: int) -> dict:
    account = get_or_create_account(user_id)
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
) -> tuple[bool, dict]:
    """
    Attempt to charge a metered action. Returns (allowed, info).

    info on success: {'entry': dict, 'balance': int}
    info on rejection: {'error': str, 'balance': int, 'required': int}

    CEO §8.1 "No incurred cost means no passed-on cost" (19980-19983): if
    actual_cost_eur is 0, the action is logged but never blocks or costs credits.
    """
    account = get_or_create_account(user_id)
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
        billed_credits=credits_needed,
        balance_after=account.balance,
        status=STATUS_CHARGED,
    )
    db.session.add(entry)
    db.session.commit()

    return True, {'entry': entry.to_dict(), 'balance': account.balance}


def refund(entry_id: int, user_id: int) -> bool:
    """Reverse a charge (CEO §8.1 refund rules, 19770-19786) — e.g. the action failed after billing."""
    entry = CreditLedgerEntry.query.filter_by(id=entry_id, user_id=user_id).first()
    if not entry or entry.status != STATUS_CHARGED:
        return False

    account = CreditAccount.query.filter_by(id=entry.account_id).first()
    if account:
        account.balance += entry.billed_credits
        account.monthly_spend = max(0, account.monthly_spend - entry.billed_credits)

    entry.status = STATUS_REFUNDED
    entry.refunded_at = datetime.utcnow()
    db.session.commit()
    return True
