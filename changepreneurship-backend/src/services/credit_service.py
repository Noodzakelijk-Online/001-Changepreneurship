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

from contextlib import contextmanager
from datetime import datetime
from fractions import Fraction
import hashlib
import hmac
import math
import time
from typing import Optional
from sqlalchemy import or_
from src.utils.exact_amount import exact_amount, public_amount

from src.models.ai_execution import AIExecution
from src.models.assessment import db, User, lock_user_rows_for_update
from src.models.credits import (
    AI_INSIGHTS_ATTEMPT_PREFIX, CATEGORY_AI_REASONING, CHECKOUT_STATUS_CREDITED,
    CHECKOUT_STATUS_CREATING, CHECKOUT_STATUS_OPEN,
    CHECKOUT_STATUS_PARTIALLY_REVERSED,
    CHECKOUT_STATUS_RECONCILIATION_REQUIRED, CHECKOUT_STATUS_REVERSED,
    CreditAccount, CreditCheckoutIntent, CreditLedgerEntry,
    CreditPurchaseAdjustment, INTRODUCTORY_CREDITS,
    MARKUP_MULTIPLIER, STATUS_CHARGED,
    STATUS_CREDITED, STATUS_REFUNDED,
    REVERSAL_LEGACY, REVERSAL_CENT_EXACT,
    billed_credits_for,
)


_ATTEMPT_RECONCILIATION_PREFIX = (
    f'{AI_INSIGHTS_ATTEMPT_PREFIX}reconcile:'
)
_MAX_ATTEMPT_PUBLICATION_LEASE_SECONDS = 600
_MAX_RAW_ATTEMPT_IN_PROGRESS_SECONDS = 180


class UnresolvedAIExecution(RuntimeError):
    """A recovery hint cannot authorize an unresolved registered execution."""


def registered_execution_allows_transition(entry_id: int, user_id: int, *,
        require_success: bool = False, execution_claim=None, attempt_key=None) -> bool:
    """Non-committing policy; mutators must already hold the canonical User lock.

    Fresh scalar reads bypass retained ORM state. A registered receipt needs
    its exact private claim as well as known local/provider disposition. No
    registry transaction helper/commit or inverted lock acquisition occurs.
    Only an unregistered receipt with no supplied claim keeps legacy policy;
    an absent/mismatched record never downgrades an explicit claim to legacy.
    """
    execution = db.session.query(
        AIExecution.id, AIExecution.executor_claim_hash, AIExecution.request_fingerprint,
        AIExecution.local_state, AIExecution.local_exit_confirmed_at,
        AIExecution.provider_outcome,
    ).filter_by(reservation_id=entry_id, user_id=user_id).first()
    if execution is None:
        return execution_claim is None
    # Import the value type only; never call a committing registry transaction
    # inside the existing User -> account/ledger financial lock boundary.
    from src.services.ai_execution_service import ExecutionClaim
    if (not isinstance(execution_claim, ExecutionClaim)
            or execution_claim.execution_id != execution.id
            or not isinstance(execution_claim.token, str)
            or not 32 <= len(execution_claim.token) <= 128):
        return False
    try:
        digest = hashlib.sha256(execution_claim.token.encode('utf-8')).hexdigest()
        if not hmac.compare_digest(execution.executor_claim_hash, digest):
            return False
        if attempt_key is not None and (not isinstance(attempt_key, str)
                or not hmac.compare_digest(execution.request_fingerprint,
                    hashlib.sha256(attempt_key.encode('utf-8')).hexdigest())):
            return False
    except (UnicodeError, TypeError):
        return False
    return (execution.local_state == 'EXIT_CONFIRMED'
        and execution.local_exit_confirmed_at is not None
        and execution.provider_outcome in (
            ('SUCCEEDED',) if require_success else ('NOT_DISPATCHED', 'SUCCEEDED', 'REJECTED')))


def _unresolved_registered_execution(user_id: int):
    """Owner-wide, independent of ledger status; caller retains its User lock."""
    return db.session.query(AIExecution.reservation_id).join(CreditLedgerEntry,
        AIExecution.reservation_id == CreditLedgerEntry.id).filter(
        AIExecution.user_id == user_id,
        or_(AIExecution.local_exit_confirmed_at.is_(None),
            AIExecution.provider_outcome == 'UNKNOWN',
            (CreditLedgerEntry.status == STATUS_CHARGED)
            & CreditLedgerEntry.description.like(AI_INSIGHTS_ATTEMPT_PREFIX + '%')),
    ).order_by(AIExecution.id).first()


def _execution_reconciliation_block(account, user_id, action_type, required=0):
    if action_type != 'ai_insights_report':
        return None
    execution = _unresolved_registered_execution(user_id)
    if execution is None:
        return None
    return {'error': 'ACTION_MANUAL_RECONCILIATION_REQUIRED',
        'balance': public_amount(account.balance), 'required': public_amount(required),
        'pending_entry_id': execution.reservation_id}


def _lock_available_owner(user_id: int) -> bool:
    locked_owners = lock_user_rows_for_update([user_id])
    return (
        len(locked_owners) == 1
        and locked_owners[0][1] != 'DELETED'
    )


def _registered_publication_state(entry_id, user_id, attempt_key, result_digest, execution_claim):
    """Fresh owner -> execution -> account -> ledger checks; caller owns locks."""
    if not _lock_available_owner(user_id):
        return False
    execution = AIExecution.query.populate_existing().filter_by(
        reservation_id=entry_id, user_id=user_id).with_for_update().first()
    if (execution is None or execution.admission_state != 'ADMITTED'
            or execution.stop_requested_at is not None):
        return False
    account = CreditAccount.query.populate_existing().filter_by(
        user_id=user_id).with_for_update().first()
    if account is None:
        return False
    entry = CreditLedgerEntry.query.populate_existing().filter_by(
        id=entry_id, user_id=user_id, account_id=account.id).with_for_update().first()
    parsed = _parse_attempt_reconciliation_description(entry.description if entry else None)
    if (entry is None or entry.action_type != 'ai_insights_report'
            or entry.category != CATEGORY_AI_REASONING or entry.status != STATUS_CHARGED
            or entry.refunded_at is not None or entry.calculation_version != 'attributable_v2'
            or parsed is None or parsed[0] != hashlib.sha256(attempt_key.encode('utf-8')).hexdigest()
            or parsed[1] != result_digest or not _publication_lease_is_live(parsed[2])
            or not registered_execution_allows_transition(entry_id, user_id,
                require_success=True, execution_claim=execution_claim, attempt_key=attempt_key)):
        return False
    from src.models.data_consent_log import (
        CATEGORY_AI_PROCESSING, CATEGORY_SENSITIVE, get_user_consent_status,
    )
    status = get_user_consent_status(user_id)
    return status.get(CATEGORY_AI_PROCESSING, False) and status.get(CATEGORY_SENSITIVE, False)


@contextmanager
def registered_publication_boundary(entry_id, user_id, attempt_key, result_digest, *, execution_claim):
    """Own a fresh nonmutating publication transaction, never a caller transaction.

    Hold the canonical owner/erasure locks across fenced Redis write/readback.
    Fresh post-I/O SQL must still see the same server transaction and authority.
    PostgreSQL and Redis are NOT a distributed transaction: a failed guard may
    leave a Redis value, so never report 'not written' or clear a financial marker
    on control failure. Whole-request pool/connect/Redis budgets remain separate.
    """
    session = db.session()
    if session.in_transaction():
        raise ValueError('Explicit parent transaction handoff is required')
    if db.engine.url.drivername != 'postgresql+psycopg':
        raise ValueError('Registered publication requires the supported PostgreSQL driver')
    if (any(type(value) is not int or value <= 0 for value in (entry_id, user_id))
            or not isinstance(attempt_key, str)
            or not attempt_key.startswith(AI_INSIGHTS_ATTEMPT_PREFIX)
            or not _is_sha256_digest(attempt_key.removeprefix(AI_INSIGHTS_ATTEMPT_PREFIX))
            or not _is_sha256_digest(result_digest)):
        yield False
        return
    from src.models.assessment import lock_user_erasure_fences
    from src.services.ai_execution_errors import AIExecutionUncertain
    from src.services.insights_transaction_guard import _RetainedTransaction
    try:
        lock_user_erasure_fences([user_id])
        retained = _RetainedTransaction(session)
        allowed = _registered_publication_state(entry_id, user_id, attempt_key,
            result_digest, execution_claim)
        retained.require_original()
        yield allowed
        # An identity-map read, cached Redis value or a silently restarted DB
        # transaction cannot prove the original publication guard survived.
        if allowed:
            retained.require_original()
            if not _registered_publication_state(entry_id, user_id, attempt_key,
                    result_digest, execution_claim):
                raise AIExecutionUncertain('Registered publication authority is unconfirmed')
            retained.require_original()
    except AIExecutionUncertain:
        raise
    except Exception:
        raise AIExecutionUncertain('Registered publication control is unconfirmed') from None
    finally:
        try:
            session.rollback()
        except Exception:
            raise AIExecutionUncertain('Registered publication cleanup is unconfirmed') from None


def _roll_monthly_cycle(account: CreditAccount, now: datetime | None = None) -> None:
    """Reset the usage counter at the start of each UTC calendar month."""
    now = now or datetime.utcnow()
    month_start = datetime(now.year, now.month, 1)
    if account.cycle_started_at is not None and account.cycle_started_at >= month_start:
        return

    account.cycle_started_at = month_start
    ledger_amounts = (
        db.session.query(CreditLedgerEntry.billed_credits)
        .filter_by(account_id=account.id, status=STATUS_CHARGED)
        .filter(CreditLedgerEntry.created_at >= month_start)
        .all()
    )
    account.monthly_spend = sum(
        (exact_amount(amount) for (amount,) in ledger_amounts),
        Fraction(0),
    )


def _is_sha256_digest(value: object) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(
            character in '0123456789abcdef'
            for character in value
        )
    )


def _parse_attempt_reconciliation_description(
    description: object,
) -> tuple[str, str, int | None] | None:
    if (
        not isinstance(description, str)
        or not description.startswith(_ATTEMPT_RECONCILIATION_PREFIX)
    ):
        return None
    parts = description.removeprefix(
        _ATTEMPT_RECONCILIATION_PREFIX,
    ).split(':')
    if len(parts) not in {2, 3}:
        return None
    attempt_digest, result_digest = parts[:2]
    if not (
        _is_sha256_digest(attempt_digest)
        and _is_sha256_digest(result_digest)
    ):
        return None
    publication_lease_expires_at = None
    if len(parts) == 3:
        try:
            publication_lease_expires_at = int(parts[2])
        except (TypeError, ValueError):
            return None
        if (
            publication_lease_expires_at <= 0
            or publication_lease_expires_at - int(time.time())
            > _MAX_ATTEMPT_PUBLICATION_LEASE_SECONDS
        ):
            return None
    return (
        attempt_digest,
        result_digest,
        publication_lease_expires_at,
    )


def _is_attempt_reconciliation_description(description: object) -> bool:
    return _parse_attempt_reconciliation_description(description) is not None


def _publication_lease_is_live(
    publication_lease_expires_at: int | None,
) -> bool:
    if publication_lease_expires_at is None:
        return False
    remaining = publication_lease_expires_at - int(time.time())
    return 0 < remaining <= _MAX_ATTEMPT_PUBLICATION_LEASE_SECONDS


def _refund_unresolved_attempt_locked(
    entry: CreditLedgerEntry,
    account: CreditAccount,
) -> None:
    # Automatic reconciliation has no executor claim. Preflight before any
    # amount mutation, even when called outside the owner-wide marker scan.
    if (entry.approval_fingerprint is not None
            or entry.user_id != account.user_id or entry.account_id != account.id
            or db.session.query(AIExecution.id).filter_by(
                reservation_id=entry.id, user_id=entry.user_id).first() is not None):
        raise UnresolvedAIExecution('Execution approval requires original reconciliation authority')
    _roll_monthly_cycle(account)
    account.balance += entry.billed_credits
    if entry.created_at >= account.cycle_started_at:
        account.monthly_spend = max(0, account.monthly_spend - entry.billed_credits)
    entry.status = STATUS_REFUNDED
    entry.refunded_at = datetime.utcnow()


def _raw_attempt_is_stale(entry: CreditLedgerEntry) -> bool:
    created_at = entry.created_at
    if not isinstance(created_at, datetime):
        return True
    now = (
        datetime.now(created_at.tzinfo)
        if created_at.tzinfo is not None
        else datetime.utcnow()
    )
    return (
        now - created_at
    ).total_seconds() >= _MAX_RAW_ATTEMPT_IN_PROGRESS_SECONDS


def _attempt_reconciliation_prefix(attempt_key: str) -> str:
    digest = hashlib.sha256(attempt_key.encode('utf-8')).hexdigest()
    return f'{AI_INSIGHTS_ATTEMPT_PREFIX}reconcile:{digest}:'


def _attempt_reconciliation_description(
    attempt_key: str,
    result_digest: str,
    publication_lease_expires_at: int | None = None,
) -> str:
    if not _is_sha256_digest(result_digest):
        raise ValueError('Result digest must be a lowercase SHA-256 hex digest')
    description = f'{_attempt_reconciliation_prefix(attempt_key)}{result_digest}'
    if publication_lease_expires_at is None:
        return description
    if (
        isinstance(publication_lease_expires_at, bool)
        or not isinstance(publication_lease_expires_at, int)
    ):
        raise ValueError('Publication lease expiry must be an integer timestamp')
    remaining = publication_lease_expires_at - int(time.time())
    if not 0 < remaining <= _MAX_ATTEMPT_PUBLICATION_LEASE_SECONDS:
        raise ValueError('Publication lease expiry is outside the allowed window')
    return f'{description}:{publication_lease_expires_at}'


def get_reconciliation_attempt(
    user_id: int,
    action_type: str,
    attempt_key: str,
    *,
    execution_claim=None,
) -> dict | None:
    """Return a settled attempt explicitly left for synchronous recovery."""
    reconciliation_prefix = _attempt_reconciliation_prefix(attempt_key)
    entry = (
        CreditLedgerEntry.query
        .populate_existing()
        .filter_by(
            user_id=user_id,
            action_type=action_type,
            status=STATUS_CHARGED,
        )
        .filter(CreditLedgerEntry.description.like(f'{reconciliation_prefix}%'))
        .first()
    )
    if entry is None:
        return None
    if entry.approval_fingerprint is not None:
        raise UnresolvedAIExecution('Consumed approval requires original execution authority')
    if not registered_execution_allows_transition(entry.id, user_id, require_success=True,
            execution_claim=execution_claim, attempt_key=attempt_key):
        raise UnresolvedAIExecution('Registered execution requires reconciliation')
    parsed_description = _parse_attempt_reconciliation_description(
        entry.description,
    )
    expected_attempt_digest = hashlib.sha256(
        attempt_key.encode('utf-8'),
    ).hexdigest()
    if (
        parsed_description is None
        or parsed_description[0] != expected_attempt_digest
    ):
        return None
    receipt = entry.to_dict()
    receipt['reconciliation_result_digest'] = parsed_description[1]
    receipt['reconciliation_publication_lease_expires_at'] = (
        parsed_description[2]
    )
    return receipt


def get_or_create_account(user_id: int, *, for_update: bool = False) -> CreditAccount:
    # The account row may not exist yet, so serialize first creation on the
    # stable owner row before checking the unique user_id account key.
    owner = User.query.filter_by(id=user_id).with_for_update().first()
    query = CreditAccount.query.populate_existing().filter_by(user_id=user_id)
    if for_update:
        query = query.with_for_update()
    account = query.first()
    if account:
        _roll_monthly_cycle(account)
        # Retire the old tier-derived cap without granting recurring credits.
        if (
            not account.monthly_cap_user_set
            and account.monthly_cap in {50, 300, 800, 2000}
        ):
            account.monthly_cap = None
            db.session.flush()
        return account

    grant_starter = owner is None or bool(owner.email_verified)
    now = datetime.utcnow()
    account = CreditAccount(
        user_id=user_id,
        balance=INTRODUCTORY_CREDITS if grant_starter else 0,
        starter_credits_granted=grant_starter,
        monthly_cap=None,
        monthly_spend=0,
        cycle_started_at=datetime(now.year, now.month, 1),
    )
    db.session.add(account)
    db.session.flush()
    return account


def grant_starter_credits_if_eligible(user_id: int) -> CreditAccount:
    """Grant one-time verified-email starter credits idempotently under owner/account lock."""
    account = get_or_create_account(user_id, for_update=True)
    owner = db.session.get(User, user_id)
    if owner is not None and owner.email_verified and not account.starter_credits_granted:
        account.balance = exact_amount(account.balance) + INTRODUCTORY_CREDITS
        account.starter_credits_granted = True
        db.session.flush()
    return account


def set_monthly_cap(user_id: int, monthly_cap: int | None) -> dict:
    """Persist a founder-selected monthly usage cap; None explicitly means uncapped."""
    if monthly_cap is not None and (
        isinstance(monthly_cap, bool)
        or not isinstance(monthly_cap, int)
        or monthly_cap < 0
        or monthly_cap > 1_000_000
    ):
        raise ValueError('Monthly cap must be an integer from 0 to 1000000 or null')

    account = get_or_create_account(user_id, for_update=True)
    account.monthly_cap = monthly_cap
    account.monthly_cap_user_set = True
    db.session.commit()
    return account.to_dict()


def get_balance(user_id: int) -> dict:
    account = get_or_create_account(user_id, for_update=True)
    db.session.commit()
    return account.to_dict()


def get_history(user_id: int, limit: int = 50) -> list[dict]:
    limit = min(max(limit, 1), 200)
    rows = (
        CreditLedgerEntry.query
        .filter_by(user_id=user_id)
        .order_by(CreditLedgerEntry.created_at.desc(), CreditLedgerEntry.id.desc())
        .limit(limit)
        .all()
    )
    return [r.to_dict() for r in rows]


def markup_multiplier_for_user(user_id: int) -> float:
    """Return the uniform owner-approved rate; organization verification does not discount it."""
    del user_id  # Kept in the signature for existing service callers.
    return MARKUP_MULTIPLIER


def estimate_credits(
    actual_cost_eur: float,
    *,
    user_id: int | None = None,
    markup_multiplier: float | None = None,
) -> Fraction:
    if markup_multiplier is None:
        markup_multiplier = (
            markup_multiplier_for_user(user_id)
            if user_id is not None
            else MARKUP_MULTIPLIER
        )
    return billed_credits_for(actual_cost_eur, markup_multiplier)


def _reconcile_attempts_locked(
    account: CreditAccount,
    user_id: int,
    action_type: str,
    attempt_key: str,
    *,
    required: int = 0,
) -> dict | None:
    """Reconcile account-wide AI attempt markers under the account lock."""
    if not isinstance(attempt_key, str) or not attempt_key or len(attempt_key) > 255:
        raise ValueError("Attempt key must be a non-empty string of at most 255 characters")

    execution_block = _execution_reconciliation_block(account, user_id, action_type, required)
    if execution_block is not None:
        return execution_block

    reconciliation_prefix = _attempt_reconciliation_prefix(attempt_key)
    unresolved_attempts = (
        CreditLedgerEntry.query
        .populate_existing()
        .filter_by(
            user_id=user_id,
            account_id=account.id,
            action_type=action_type,
            status=STATUS_CHARGED,
        )
        .filter(
            CreditLedgerEntry.description.like(
                f'{AI_INSIGHTS_ATTEMPT_PREFIX}%'
            )
        )
        .order_by(CreditLedgerEntry.id.asc())
        .all()
    )
    current_raw_attempts = []
    current_stale_raw_attempts = []
    current_live_attempts = []
    current_reconciliation_attempts = []
    non_current_live_attempts = []
    non_current_reconciliation_attempts = []
    non_current_ambiguous_attempts = []
    for unresolved_attempt in unresolved_attempts:
        if unresolved_attempt.approval_fingerprint is not None:
            # A new request cannot take over a v2 reservation's disposition.
            # Only the original request/execution authority may finish its
            # direct settlement/refund/publication path. No timeout or replay
            # creates recovery authority, even after a prior lock was released.
            return {'error': 'ACTION_MANUAL_RECONCILIATION_REQUIRED',
                'balance': public_amount(account.balance), 'required': public_amount(required),
                'pending_entry_id': unresolved_attempt.id}
        unresolved_description = unresolved_attempt.description
        parsed_description = _parse_attempt_reconciliation_description(
            unresolved_description,
        )
        if unresolved_description == attempt_key:
            if _raw_attempt_is_stale(unresolved_attempt):
                current_stale_raw_attempts.append(unresolved_attempt)
            else:
                current_raw_attempts.append(unresolved_attempt)
        elif (
            isinstance(unresolved_description, str)
            and unresolved_description.startswith(reconciliation_prefix)
            and parsed_description is not None
        ):
            if _publication_lease_is_live(parsed_description[2]):
                current_live_attempts.append(unresolved_attempt)
            else:
                current_reconciliation_attempts.append(unresolved_attempt)
        elif parsed_description is not None:
            if _publication_lease_is_live(parsed_description[2]):
                non_current_live_attempts.append(unresolved_attempt)
            else:
                non_current_reconciliation_attempts.append(
                    unresolved_attempt,
                )
        else:
            non_current_ambiguous_attempts.append(unresolved_attempt)

    # A settled marker for another exact provider identity can no longer be
    # resolved from this request's cache key. Refund it under the same
    # owner/account lock before reusing a result or reserving more credit.
    for settled_attempt in non_current_reconciliation_attempts:
        _refund_unresolved_attempt_locked(settled_attempt, account)

    if non_current_ambiguous_attempts:
        return {
            'error': 'ACTION_MANUAL_RECONCILIATION_REQUIRED',
            'balance': public_amount(account.balance),
            'required': public_amount(required),
            'pending_entry_id': non_current_ambiguous_attempts[0].id,
        }

    if current_stale_raw_attempts:
        return {
            'error': 'ACTION_MANUAL_RECONCILIATION_REQUIRED',
            'balance': public_amount(account.balance),
            'required': public_amount(required),
            'pending_entry_id': current_stale_raw_attempts[0].id,
        }

    if non_current_live_attempts:
        return {
            'error': 'ACTION_IN_PROGRESS',
            'balance': public_amount(account.balance),
            'required': public_amount(required),
            'pending_entry_id': non_current_live_attempts[0].id,
        }

    pending_attempt = None
    reconciliation_required = False
    if current_raw_attempts:
        pending_attempt = current_raw_attempts[0]
    elif current_live_attempts:
        pending_attempt = current_live_attempts[0]
    elif current_reconciliation_attempts:
        pending_attempt = current_reconciliation_attempts[0]
        reconciliation_required = True
    if pending_attempt is None:
        return None
    return {
        'error': (
            'ACTION_RECONCILIATION_REQUIRED'
            if reconciliation_required
            else 'ACTION_IN_PROGRESS'
        ),
        'balance': public_amount(account.balance),
        'required': public_amount(required),
        'pending_entry_id': pending_attempt.id,
    }


def reconcile_attempts_before_reuse(
    user_id: int,
    action_type: str,
    attempt_key: str,
) -> dict | None:
    """Reconcile unresolved attempts before returning an unmetered result."""
    owner = (
        User.query
        .populate_existing()
        .filter_by(id=user_id)
        .with_for_update()
        .first()
    )
    if owner is None or owner.password_hash == 'DELETED':
        db.session.commit()
        return {'error': 'ACCOUNT_UNAVAILABLE'}
    account = (
        CreditAccount.query
        .populate_existing()
        .filter_by(user_id=user_id)
        .with_for_update()
        .first()
    )
    if account is None:
        db.session.commit()
        return None
    blocked = _reconcile_attempts_locked(
        account,
        user_id,
        action_type,
        attempt_key,
    )
    db.session.commit()
    return blocked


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
    attempt_key: Optional[str] = None,
    markup_multiplier: float | None = None,
    outer_binding=None,
    insights_approval=None,
) -> tuple[bool, dict]:
    """
    Attempt to charge a metered action. Returns (allowed, info).

    Whole credit amounts serialize as integers; fractional amounts are exact
    decimal strings on both success and rejection paths.

    CEO §8.1 "No incurred cost means no passed-on cost" (19980-19983): if
    actual_cost_eur is 0, the action is logged but never blocks or costs credits.
    """
    if outer_binding is not None and action_type != 'ai_insights_report':
        raise ValueError('Outer operation permit is only valid for AI insights')
    current_multiplier = markup_multiplier_for_user(user_id)
    if markup_multiplier is not None:
        # The signed quote is an integrity bound, not a caller-selected rate.
        # Historical non-standard rates may settle only from their stored
        # ledger snapshot; they cannot be used to create a new charge.
        billed_credits_for(actual_cost_eur, markup_multiplier)
        if float(markup_multiplier) != current_multiplier:
            raise ValueError('Usage quote does not match the active pricing policy')
    else:
        # Validate cost before account creation.
        billed_credits_for(actual_cost_eur)
    precise_cost = exact_amount(actual_cost_eur)
    approximate_cost = float(precise_cost)
    markup_multiplier = current_multiplier
    account = get_or_create_account(user_id, for_update=True)
    credits_needed = billed_credits_for(actual_cost_eur, markup_multiplier)

    if insights_approval is not None:
        from src.services.insights_approval import InsightsApprovalBinding
        if (action_type != 'ai_insights_report' or type(insights_approval) is not InsightsApprovalBinding
                or not insights_approval.matches(user_id=user_id, attempt_key=attempt_key,
                    actual_cost_eur=actual_cost_eur, billed_credits=credits_needed,
                    input_tokens=input_tokens, output_tokens=output_tokens, provider=provider,
                    model=model, markup_multiplier=markup_multiplier)):
            db.session.rollback()
            return False, {'error': 'AI_APPROVAL_INVALID'}
        # All statuses count: resolving/refunding a reservation never grants
        # a second execution from the same approval. Global uniqueness is the
        # final concurrent guard; no executor/receipt authority is reconstructed.
        if db.session.query(CreditLedgerEntry.id).filter_by(
                approval_fingerprint=insights_approval.fingerprint).first() is not None:
            db.session.rollback()
            return False, {'error': 'AI_APPROVAL_ALREADY_USED'}

    if action_type == 'ai_insights_report':
        from src.services.owner_http_operation_service import (
            OuterOperationUnavailable, require_admission_for_locked_owner,
        )
        try:
            require_admission_for_locked_owner(user_id, outer_binding)
        except OuterOperationUnavailable:
            db.session.commit()
            return False, {'error': 'ACTION_MANUAL_RECONCILIATION_REQUIRED',
                'balance': public_amount(account.balance), 'required': public_amount(credits_needed)}

    # This check and the reservation deduction share the stable User lock.
    # It also covers callers without attempt_key and zero-cost AI actions.
    execution_block = _execution_reconciliation_block(account, user_id, action_type, credits_needed)
    if execution_block is not None:
        db.session.commit()
        return False, execution_block

    if attempt_key is not None:
        blocked = _reconcile_attempts_locked(
            account,
            user_id,
            action_type,
            attempt_key,
            required=credits_needed,
        )
        if blocked is not None:
            # Release the account lock without changing the balance. A
            # REFUNDED attempt is intentionally retryable; a CHARGED marker is
            # cleared only after the result is durably published for reuse.
            db.session.commit()
            return False, blocked

    # Recheck after any SQL waits/reconciliation. Expiry is never renewed by
    # waiting for the account lock or by recalculating the current quote.
    if insights_approval is not None and not insights_approval.matches(
            user_id=user_id, attempt_key=attempt_key, actual_cost_eur=actual_cost_eur,
            billed_credits=credits_needed, input_tokens=input_tokens, output_tokens=output_tokens,
            provider=provider, model=model, markup_multiplier=markup_multiplier):
        db.session.rollback()
        return False, {'error': 'AI_APPROVAL_INVALID'}

    if credits_needed > 0:
        if account.balance < credits_needed:
            db.session.commit()
            return False, {
                'error': 'INSUFFICIENT_CREDITS',
                'balance': public_amount(account.balance),
                'required': public_amount(credits_needed),
            }
        if account.monthly_cap is not None and account.monthly_spend + credits_needed > account.monthly_cap:
            db.session.commit()
            return False, {
                'error': 'MONTHLY_CAP_REACHED',
                'balance': public_amount(account.balance),
                'required': public_amount(credits_needed),
                'monthly_cap': public_amount(account.monthly_cap),
                'monthly_spend': public_amount(account.monthly_spend),
            }

    account.balance -= credits_needed
    account.monthly_spend += credits_needed
    db.session.flush()

    entry = CreditLedgerEntry(
        user_id=user_id,
        account_id=account.id,
        action_type=action_type,
        category=category,
        description=attempt_key or description,
        approval_fingerprint=insights_approval.fingerprint if insights_approval is not None else None,
        actual_cost_eur=approximate_cost,
        actual_cost_eur_exact=precise_cost,
        calculation_version='attributable_v2',
        input_tokens=max(0, int(input_tokens or 0)),
        output_tokens=max(0, int(output_tokens or 0)),
        provider=provider,
        model=model,
        billed_credits=credits_needed,
        markup_multiplier=markup_multiplier,
        balance_after=account.balance,
        status=STATUS_CHARGED,
    )
    db.session.add(entry)
    db.session.commit()

    return True, {
        'entry': entry.to_dict(),
        'balance': public_amount(account.balance),
        'attempt_key': attempt_key,
    }


def resolve_attempt(
    entry_id: int,
    user_id: int,
    attempt_key: str,
    description: Optional[str] = None,
    reconciliation_result_digest: Optional[str] = None,
    *,
    execution_claim=None,
) -> bool:
    """Clear a pending-attempt fence after settlement and result publication.

    The account lock serializes this transition with ``charge()`` so another
    request either observes the CHARGED fence or its completed removal.
    """
    resolved = _resolve_attempt_in_current_transaction(entry_id, user_id, attempt_key,
        description, reconciliation_result_digest, execution_claim=execution_claim)
    if resolved:
        db.session.commit()
    else:
        db.session.rollback()
    return resolved


def _resolve_attempt_in_current_transaction(entry_id, user_id, attempt_key,
        description, reconciliation_result_digest, *, execution_claim):
    """Exact resolution policy with caller-owned transaction and single commit.

    The disclosure owner validates its original transaction before/after this
    helper, retains the marker through private ACK, and owns all failure cleanup.
    """
    if not _lock_available_owner(user_id):
        return False
    account = (
        CreditAccount.query
        .populate_existing()
        .filter_by(user_id=user_id)
        .with_for_update()
        .first()
    )
    if account is None:
        return False
    entry = (
        CreditLedgerEntry.query
        .populate_existing()
        .filter_by(
            id=entry_id,
            user_id=user_id,
            account_id=account.id,
        )
        .with_for_update()
        .first()
    )
    description_matches = entry is not None and entry.description == attempt_key
    if reconciliation_result_digest is not None:
        parsed_description = _parse_attempt_reconciliation_description(
            entry.description if entry is not None else None,
        )
        description_matches = bool(
            parsed_description is not None
            and parsed_description[0]
            == hashlib.sha256(attempt_key.encode('utf-8')).hexdigest()
            and parsed_description[1] == reconciliation_result_digest
        )
    if (
        entry is None
        or entry.status != STATUS_CHARGED
        or not description_matches
        or not registered_execution_allows_transition(entry_id, user_id, require_success=True,
            execution_claim=execution_claim, attempt_key=attempt_key)
    ):
        return False
    # Registered executions cannot use the legacy raw-key shortcut: successful
    # SDK completion alone is not actual metering settlement/publication.
    registered = db.session.query(AIExecution.id).filter_by(
        reservation_id=entry_id, user_id=user_id).first() is not None
    if registered and (reconciliation_result_digest is None
            or _parse_attempt_reconciliation_description(entry.description) is None):
        return False
    entry.description = description
    db.session.flush()
    return True


def renew_attempt_publication_lease(
    entry_id: int,
    user_id: int,
    attempt_key: str,
    reconciliation_result_digest: str,
    publication_lease_seconds: int,
    *,
    execution_claim=None,
) -> bool:
    """Extend a live settled-attempt marker from an isolated DB session.

    The account row is the serialization boundary shared with reconciliation,
    refund, and charge. The caller must treat ``False`` as ownership loss and
    compensate instead of retaining the charge.
    """
    if (
        isinstance(publication_lease_seconds, bool)
        or not isinstance(publication_lease_seconds, int)
        or not 0 < publication_lease_seconds
        <= _MAX_ATTEMPT_PUBLICATION_LEASE_SECONDS
    ):
        raise ValueError('Publication lease duration is outside the allowed window')
    if not _lock_available_owner(user_id):
        db.session.rollback()
        return False
    account = (
        CreditAccount.query
        .populate_existing()
        .filter_by(user_id=user_id)
        .with_for_update()
        .first()
    )
    if account is None:
        db.session.rollback()
        return False
    entry = (
        CreditLedgerEntry.query
        .populate_existing()
        .filter_by(
            id=entry_id,
            user_id=user_id,
            account_id=account.id,
        )
        .with_for_update()
        .first()
    )
    parsed_description = _parse_attempt_reconciliation_description(
        entry.description if entry is not None else None,
    )
    expected_attempt_digest = hashlib.sha256(
        attempt_key.encode('utf-8'),
    ).hexdigest()
    if (
        entry is None
        or entry.status != STATUS_CHARGED
        or parsed_description is None
        or parsed_description[2] is None
        or not _publication_lease_is_live(parsed_description[2])
        or parsed_description[0] != expected_attempt_digest
        or parsed_description[1] != reconciliation_result_digest
        or not registered_execution_allows_transition(entry_id, user_id, require_success=True,
            execution_claim=execution_claim, attempt_key=attempt_key)
    ):
        db.session.rollback()
        return False
    renewal_description = _attempt_reconciliation_description(
        attempt_key,
        reconciliation_result_digest,
        int(time.time()) + publication_lease_seconds,
    )
    entry.description = renewal_description
    db.session.commit()
    return True


def relinquish_attempt_publication_lease(
    entry_id: int,
    user_id: int,
    attempt_key: str,
    reconciliation_result_digest: str,
    *,
    execution_claim=None,
) -> bool:
    """Make a stopped publisher's settled marker immediately recoverable."""
    if not _lock_available_owner(user_id):
        db.session.rollback()
        return False
    account = (
        CreditAccount.query
        .populate_existing()
        .filter_by(user_id=user_id)
        .with_for_update()
        .first()
    )
    if account is None:
        db.session.rollback()
        return False
    entry = (
        CreditLedgerEntry.query
        .populate_existing()
        .filter_by(
            id=entry_id,
            user_id=user_id,
            account_id=account.id,
        )
        .with_for_update()
        .first()
    )
    parsed_description = _parse_attempt_reconciliation_description(
        entry.description if entry is not None else None,
    )
    expected_attempt_digest = hashlib.sha256(
        attempt_key.encode('utf-8'),
    ).hexdigest()
    if (
        entry is None
        or entry.status != STATUS_CHARGED
        or parsed_description is None
        or parsed_description[2] is None
        or parsed_description[0] != expected_attempt_digest
        or parsed_description[1] != reconciliation_result_digest
        or not registered_execution_allows_transition(entry_id, user_id, require_success=True,
            execution_claim=execution_claim, attempt_key=attempt_key)
    ):
        db.session.rollback()
        return False
    entry.description = _attempt_reconciliation_description(
        attempt_key,
        reconciliation_result_digest,
    )
    db.session.commit()
    return True


def settle_quote(
    entry_id: int,
    user_id: int,
    actual_cost_eur: float,
    input_tokens: int,
    output_tokens: int,
    provider: Optional[str] = None,
    model: Optional[str] = None,
    reconciliation_attempt_key: Optional[str] = None,
    reconciliation_result_digest: Optional[str] = None,
    reconciliation_publication_lease_expires_at: Optional[int] = None,
    *,
    execution_claim=None,
) -> dict | None:
    """Settle a conservative token quote to actual provider-reported usage.

    Quotes must never be increased after a provider call.  Any unused reserved
    credits are returned immediately, so the receipt shows the actual cost.
    """
    if (reconciliation_attempt_key is None) != (
        reconciliation_result_digest is None
    ):
        raise ValueError(
            'Reconciliation attempt key and result digest must be provided together'
        )
    if (
        reconciliation_attempt_key is None
        and reconciliation_publication_lease_expires_at is not None
    ):
        raise ValueError('Publication lease expiry requires an attempt key')
    entry = CreditLedgerEntry.query.filter_by(id=entry_id, user_id=user_id).first()
    if not entry:
        return None
    if not _lock_available_owner(user_id):
        db.session.rollback()
        return None
    account = CreditAccount.query.populate_existing().filter_by(id=entry.account_id).with_for_update().first()
    # The entry was read before the account lock so another settlement/refund
    # may have changed it while we waited. Refresh and validate only now.
    db.session.refresh(entry)
    if not registered_execution_allows_transition(entry_id, user_id, require_success=True,
            execution_claim=execution_claim, attempt_key=reconciliation_attempt_key):
        db.session.rollback()
        return None
    if (reconciliation_attempt_key is None and db.session.query(AIExecution.id)
            .filter_by(reservation_id=entry_id, user_id=user_id).first() is not None):
        db.session.rollback()
        return None
    if account:
        _roll_monthly_cycle(account)
    if entry.status != STATUS_CHARGED:
        return None
    if entry.calculation_version != 'attributable_v2':
        raise ValueError('Legacy usage requires explicit reconciliation, not repricing')
    reconciliation_description = None
    if reconciliation_attempt_key is not None:
        # Build and validate the absolute deadline only after the account lock.
        # A long lock wait must never commit an already-expired publisher lease.
        reconciliation_description = _attempt_reconciliation_description(
            reconciliation_attempt_key,
            reconciliation_result_digest,
            reconciliation_publication_lease_expires_at,
        )
    if isinstance(input_tokens, bool) or not isinstance(input_tokens, int):
        raise ValueError("Actual input usage must be an integer")
    if isinstance(output_tokens, bool) or not isinstance(output_tokens, int):
        raise ValueError("Actual output usage must be an integer")
    if input_tokens < 0 or output_tokens < 0:
        raise ValueError("Actual token usage must not be negative")
    if isinstance(actual_cost_eur, bool):
        raise ValueError("Actual usage cost must be finite and non-negative")
    precise_cost = exact_amount(actual_cost_eur)
    actual_credits = billed_credits_for(
        precise_cost,
        float(entry.markup_multiplier or MARKUP_MULTIPLIER),
    )
    actual_cost_eur = float(precise_cost)
    if not math.isfinite(actual_cost_eur) or actual_cost_eur < 0:
        raise ValueError("Actual usage cost must be finite and non-negative")
    if input_tokens > entry.input_tokens or output_tokens > entry.output_tokens:
        raise ValueError("Actual token usage exceeds the approved usage quote")
    reserved_cost = (
        entry.actual_cost_eur_exact if entry.actual_cost_eur_exact is not None
        else exact_amount(entry.actual_cost_eur)
    )
    if precise_cost > reserved_cost:
        raise ValueError("Actual usage cost exceeds the approved usage quote")
    if actual_credits > entry.billed_credits:
        raise ValueError("Actual usage exceeds the approved usage quote")
    if (
        reconciliation_description is not None
        and entry.description
        not in {reconciliation_attempt_key, reconciliation_description}
    ):
        raise ValueError('Attempt key does not match the reserved usage quote')

    refund_credits = entry.billed_credits - actual_credits
    if account and refund_credits:
        account.balance += refund_credits
        if entry.created_at >= account.cycle_started_at:
            account.monthly_spend = max(0, account.monthly_spend - refund_credits)

    entry.actual_cost_eur = float(precise_cost)
    entry.actual_cost_eur_exact = precise_cost
    entry.calculation_version = 'attributable_v2'
    entry.input_tokens = max(0, int(input_tokens or 0))
    entry.output_tokens = max(0, int(output_tokens or 0))
    entry.provider = provider or entry.provider
    entry.model = model or entry.model
    entry.billed_credits = actual_credits
    if reconciliation_description is not None:
        # Commit the settled-output identity in the same transaction as the
        # provider receipt. A process crash after this commit therefore leaves
        # a recoverable marker, never an active-attempt lookalike.
        entry.description = reconciliation_description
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
    *,
    commit: bool = True,
    reversal_calculation_version: str = REVERSAL_LEGACY,
) -> tuple[dict, bool]:
    """Credit a verified payment exactly once.

    The payment provider reference is unique in the ledger, making webhook
    retries safe.  Positive balance changes are recorded separately from usage
    charges and never affect the monthly usage spend.
    """
    if credits <= 0 or amount_eur <= 0 or not provider_reference:
        raise ValueError("A positive credit purchase with a provider reference is required")
    if reversal_calculation_version not in {REVERSAL_LEGACY, REVERSAL_CENT_EXACT}:
        raise ValueError('Unknown purchase reversal calculation version')

    def existing_receipt(entry: CreditLedgerEntry) -> dict:
        if (
            entry.user_id != user_id
            or entry.payment_provider != provider
            or entry.billed_credits != -credits
            or round(entry.actual_cost_eur * 100)
            != round(amount_eur * 100)
            or entry.status != STATUS_CREDITED
            or entry.reversal_calculation_version != reversal_calculation_version
        ):
            raise ValueError(
                "Provider reference does not match this credit purchase"
            )
        return entry.to_dict()

    existing = CreditLedgerEntry.query.filter_by(provider_reference=provider_reference).first()
    if existing:
        return existing_receipt(existing), False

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
        receipt = existing_receipt(existing)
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
        reversed_credits=0,
        reversal_calculation_version=reversal_calculation_version,
        reversed_amount_cents=0,
        balance_after=account.balance,
        status=STATUS_CREDITED,
    )
    db.session.add(entry)
    if commit:
        db.session.commit()
    else:
        db.session.flush()
    return entry.to_dict(), True


def sync_paid_credit_reversal(
    intent: CreditCheckoutIntent,
    *,
    owner_active: bool,
) -> dict:
    """Apply the current capped Refund/Dispute effect to a paid-credit receipt.

    The caller must already hold the User row and ``intent`` row locks.  This
    function then follows the shared billing lock order: CreditAccount before
    the purchase ledger.  A spent purchase may therefore produce a negative
    balance liability, which naturally blocks further metered provider work.
    No account or ledger is ever created for an erased owner.
    """
    active_adjustments = CreditPurchaseAdjustment.query.filter_by(
        checkout_intent_id=intent.id,
        is_active=True,
    ).all()
    effective_amount_cents = min(
        intent.amount_cents,
        sum(
            adjustment.effective_amount_cents
            for adjustment in active_adjustments
        ),
    )
    permanent_refund_amount_cents = min(
        intent.amount_cents,
        sum(
            adjustment.effective_amount_cents
            for adjustment in active_adjustments
            if adjustment.kind == 'REFUND'
            and adjustment.status == 'succeeded'
        ),
    )
    # Preserve each purchase's policy; never retrospectively reprice a legacy
    # receipt. New purchases reverse exactly the value returned/held in cents.
    if intent.reversal_calculation_version == REVERSAL_LEGACY:
        reversed_credits = (intent.credits * effective_amount_cents) // intent.amount_cents
    elif intent.reversal_calculation_version == REVERSAL_CENT_EXACT:
        reversed_credits = exact_amount(
            exact_amount(intent.credits) * effective_amount_cents / intent.amount_cents
        )
    else:
        raise ValueError('Unknown purchase reversal calculation version')

    entry = None
    account = None
    if owner_active and intent.user_id is not None:
        account = (
            CreditAccount.query
            .filter_by(user_id=intent.user_id)
            .with_for_update()
            .first()
        )
        entry = (
            CreditLedgerEntry.query
            .filter_by(
                provider_reference=intent.provider_session_id,
                payment_provider='stripe',
                status=STATUS_CREDITED,
            )
            .with_for_update()
            .first()
        )
        if entry is not None and account is None:
            raise ValueError('Paid credit receipt has no credit account')
        if entry is not None and entry.reversal_calculation_version != intent.reversal_calculation_version:
            raise ValueError('Purchase reversal calculation versions do not match')

    previous_status = intent.status
    previous_reconciliation_required = intent.reconciliation_required
    previous_reversed_credits = (
        entry.reversed_credits
        if entry is not None
        else intent.reversed_credits
    )
    if entry is not None:
        delta = reversed_credits - entry.reversed_credits
        account.balance -= delta
        entry.reversed_credits = reversed_credits
        entry.reversed_amount_cents = effective_amount_cents
        entry.balance_after = account.balance

    intent.reversed_amount_cents = effective_amount_cents
    intent.reversed_credits = reversed_credits
    net_credited_credits = max(0, intent.credits - reversed_credits)

    if entry is not None:
        # The paid-credit receipt exists and the account delta above made the
        # reversal state durable.  Only now may the payment lifecycle collapse
        # into the derived reversal status.
        intent.reconciliation_required = False
        if reversed_credits >= intent.credits:
            intent.status = CHECKOUT_STATUS_REVERSED
            intent.resolved_at = intent.resolved_at or datetime.utcnow()
        elif effective_amount_cents > 0:
            intent.status = CHECKOUT_STATUS_PARTIALLY_REVERSED
        else:
            intent.status = CHECKOUT_STATUS_CREDITED
    elif owner_active:
        # A Refund or Dispute can arrive before checkout.session.completed.
        # Record its financial effect, but keep an unresolved purchase in its
        # deletion-blocking payment state until a paid-credit receipt exists.
        # An adjustment proves provider-side payment activity, so expiration
        # alone must not make this checkout safe to erase.
        intent.reconciliation_required = True
        if previous_status not in {
            CHECKOUT_STATUS_CREATING,
            CHECKOUT_STATUS_OPEN,
        }:
            intent.status = CHECKOUT_STATUS_RECONCILIATION_REQUIRED
    else:
        # Erasure removes the account and paid-credit ledger by design.  If a
        # provisional hold later releases, positive paid value has reappeared
        # with nowhere to credit it.  Preserve that as an operator-visible
        # liability instead of silently treating the detached purchase as
        # settled.  A new post-erasure reversal of an already settled purchase
        # does not, by itself, invent a liability.
        regained_paid_value = reversed_credits < previous_reversed_credits
        had_uncredited_obligation = (
            previous_reconciliation_required
            or previous_status == CHECKOUT_STATUS_RECONCILIATION_REQUIRED
        )
        detached_hold_released = (
            previous_status in {
                CHECKOUT_STATUS_PARTIALLY_REVERSED,
                CHECKOUT_STATUS_REVERSED,
            }
            and regained_paid_value
        )
        intent.reconciliation_required = bool(
            net_credited_credits > 0
            and (had_uncredited_obligation or detached_hold_released)
        )
        if intent.reconciliation_required:
            intent.status = CHECKOUT_STATUS_RECONCILIATION_REQUIRED
        elif had_uncredited_obligation:
            # A fully effective hold currently eliminates the detached paid
            # value, but keep the reversal marker so a later release can be
            # recognized as newly positive value.
            intent.status = (
                CHECKOUT_STATUS_REVERSED
                if reversed_credits >= intent.credits
                else CHECKOUT_STATUS_PARTIALLY_REVERSED
            )
        elif (
            effective_amount_cents > 0
            and permanent_refund_amount_cents == effective_amount_cents
        ):
            # A successful Refund is terminal in the semantic state machine,
            # so reflecting it on an already-settled detached purchase cannot
            # create a later false positive when a provisional hold releases.
            intent.status = (
                CHECKOUT_STATUS_REVERSED
                if reversed_credits >= intent.credits
                else CHECKOUT_STATUS_PARTIALLY_REVERSED
            )
        elif (
            effective_amount_cents == 0
            and reversed_credits == 0
            and previous_status == CHECKOUT_STATUS_PARTIALLY_REVERSED
        ):
            # A sub-credit provisional hold can make the settled purchase look
            # partially reversed without revoking any whole credit. If it
            # releases after erasure, restore the truthful settled state. A
            # released whole-credit hold is handled above as regained value.
            intent.status = CHECKOUT_STATUS_CREDITED
        else:
            # Preserve the payment lifecycle that existed at erasure.  The
            # reversal amounts remain available for financial reconciliation
            # without rewriting CREDITED/EXPIRED into a misleading state.
            intent.status = previous_status

    return {
        'effective_amount_cents': effective_amount_cents,
        'previous_reversed_credits': previous_reversed_credits,
        'reversed_credits': reversed_credits,
        'net_credited_credits': net_credited_credits,
        'purchase_recorded': entry is not None,
    }


def refund(entry_id: int, user_id: int, *, execution_claim=None) -> bool:
    """Reverse a charge (CEO §8.1 refund rules, 19770-19786) — e.g. the action failed after billing."""
    entry = CreditLedgerEntry.query.filter_by(id=entry_id, user_id=user_id).first()
    if not entry:
        return False

    if not _lock_available_owner(user_id):
        db.session.rollback()
        return False
    account = CreditAccount.query.populate_existing().filter_by(id=entry.account_id).with_for_update().first()
    # Re-read the mutable receipt state after obtaining the shared account lock
    # so concurrent refunds cannot both credit the same charged entry.
    db.session.refresh(entry)
    if not registered_execution_allows_transition(entry_id, user_id, execution_claim=execution_claim):
        db.session.rollback()
        return False
    if account:
        _roll_monthly_cycle(account)
    if entry.status != STATUS_CHARGED:
        return False
    if account:
        account.balance += entry.billed_credits
        if entry.created_at >= account.cycle_started_at:
            account.monthly_spend = max(0, account.monthly_spend - entry.billed_credits)

    entry.status = STATUS_REFUNDED
    entry.refunded_at = datetime.utcnow()
    db.session.commit()
    return True


def is_refund_confirmed(entry_id: int, user_id: int, *, execution_claim=None) -> bool:
    """Prove that a reserved charge is already durably refunded."""
    entry = CreditLedgerEntry.query.filter_by(id=entry_id, user_id=user_id).first()
    if not entry:
        return False
    db.session.refresh(entry)
    return (entry.status == STATUS_REFUNDED
        and registered_execution_allows_transition(entry_id, user_id, execution_claim=execution_claim))
