"""
AI Consensus API Routes
Multi-LLM business insights endpoints
"""
from contextlib import contextmanager
from enum import Enum
import hashlib
import json
import time
from datetime import UTC, timedelta
from uuid import uuid4
from threading import Event, Lock, Thread

from flask import Blueprint, current_app, jsonify, request
from itsdangerous import BadSignature, URLSafeTimedSerializer
from werkzeug.exceptions import BadRequest
from src.services.ai_consensus import AIConsensusService
from src.services.ai_execution_errors import AIExecutionUncertain
from src.services.insights_report_identity import snapshot_insights_report
from src.services.insights_report_service import (
    InsightsContextUnavailableError,
    InsightsReportService,
)
from src.services.personal_cache_service import PersonalCacheState
from src.services.ai_confidence_service import AIConfidenceService
from src.services.phase_summary_service import PhaseSummaryService
from src.models.assessment import (
    Assessment,
    AssessmentResponse,
    User,
    db,
    lock_user_erasure_fences,
    lock_user_rows_for_update,
)
from src.utils.auth import verify_session_token
from src.utils.assessment_collector import collect_assessment_data
from src.services import credit_service
from src.models.credits import (
    AI_INSIGHTS_ATTEMPT_PREFIX,
    AI_INSIGHTS_CREDIT_DESCRIPTION,
    CATEGORY_AI_REASONING,
    CREDIT_VALUE_EUR,
    CreditLedgerEntry,
    STATUS_REFUNDED,
)
from src.services.token_pricing import configured as token_pricing_configured, cost_eur, quote
from src.services.mvp_policies import SpendingCapService
from src.models.data_consent_log import (
    CATEGORY_AI_PROCESSING,
    CATEGORY_SENSITIVE,
    get_user_consent_status,
    has_consent,
)
from src.utils.limiter import limiter, authenticated_user_or_ip
from src.utils.operator_safety_stop import AI_PROVIDER, is_capability_stopped
from src.utils.exact_amount import exact_amount, public_amount
from src.utils.public_error import public_error_message
from src.utils.redis_client import get_redis_client
from src.services.agentic_build_orchestrator import (
    AGENTIC_BUILD_VALIDATION_ERRORS,
    AgenticBuildOrchestrator,
)
import os
import logging

logger = logging.getLogger(__name__)

ai_bp = Blueprint('ai', __name__, url_prefix='/api/ai')

INSIGHTS_REPORT_MAX_OUTPUT_TOKENS = InsightsReportService.MAX_OUTPUT_TOKENS
INSIGHTS_REPORT_GENERATION_LOCK_TTL = InsightsReportService.GENERATION_LOCK_TTL
# The request has exactly two chat messages. This bound covers Groq/Llama role
# headers, separators, and assistant priming beyond the UTF-8 content bound.
INSIGHTS_REPORT_CHAT_FRAMING_TOKEN_BOUND = 256
INSIGHTS_ATTEMPT_PUBLICATION_LEASE_MAX_SECONDS = 600
INSIGHTS_QUOTE_MAX_AGE_SECONDS = 600


@contextmanager
def _insights_generation_boundary(service, user_id, prompt):
    """Serialize an exact provider request across workers before charging."""
    lock_factory = getattr(service, 'generation_lock', None)
    if not callable(lock_factory):
        # Compatibility for narrow test doubles; the production service always
        # provides the distributed boundary.
        yield lambda: True
        return

    lock = lock_factory(user_id, prompt)
    if lock is None:
        yield None
        return

    try:
        acquired = lock.acquire(blocking=True)
    except Exception as exc:
        logger.error(
            "[InsightsReport] generation lock acquisition failed error_type=%s",
            type(exc).__name__,
        )
        yield None
        return

    if not acquired:
        yield None
        return

    renewal_stop = None
    renewal_thread = None
    renewal_started = False
    boundary_error = None
    try:
        extend = getattr(lock, 'extend', None)
        if not callable(extend):
            yield None
            return

        renewal_stop = Event()
        renewal_failed = Event()
        renewal_interval = max(
            0.05,
            min(float(service.GENERATION_LOCK_TTL) / 3, 30.0),
        )

        def renew_ownership():
            if renewal_failed.is_set():
                return False
            try:
                renewed = extend(
                    service.GENERATION_LOCK_TTL,
                    replace_ttl=True,
                )
            except Exception as exc:
                renewal_failed.set()
                logger.error(
                    "[InsightsReport] generation lock renewal failed "
                    "error_type=%s",
                    type(exc).__name__,
                )
                return False
            if not renewed:
                renewal_failed.set()
                logger.error("[InsightsReport] generation lock renewal failed")
                return False
            return True

        def renew_lock():
            while not renewal_stop.wait(renewal_interval):
                if not renew_ownership():
                    return

        renewal_thread = Thread(
            target=renew_lock,
            name='insights-generation-lock-renewal',
            daemon=True,
        )
        renewal_thread.start()
        renewal_started = True
        yield renew_ownership
    except BaseException as exc:
        boundary_error = exc
        raise
    finally:
        cleanup_error = None
        try:
            try:
                if renewal_stop is not None:
                    renewal_stop.set()
            except Exception as exc:
                cleanup_error = exc
            finally:
                try:
                    if renewal_started:
                        renewal_thread.join(timeout=1)
                except Exception as exc:
                    if cleanup_error is None:
                        cleanup_error = exc
        finally:
            # Ownership cleanup covers failed setup and interrupted stop/join.
            try:
                lock.release()
            except Exception as exc:
                logger.error(
                    "[InsightsReport] generation lock release failed error_type=%s",
                    type(exc).__name__,
                )
        if cleanup_error is not None:
            logger.error(
                "[InsightsReport] generation renewal cleanup failed error_type=%s",
                type(cleanup_error).__name__,
            )
            if boundary_error is None:
                raise cleanup_error
            boundary_error.add_note(
                "Generation renewal cleanup failed: " + type(cleanup_error).__name__
            )


def _insights_publication_lease_seconds(service) -> int:
    try:
        configured_ttl = int(float(getattr(
            service,
            'GENERATION_LOCK_TTL',
            INSIGHTS_REPORT_GENERATION_LOCK_TTL,
        )))
    except (TypeError, ValueError, OverflowError):
        configured_ttl = int(INSIGHTS_REPORT_GENERATION_LOCK_TTL)
    return max(
        2,
        min(
            INSIGHTS_ATTEMPT_PUBLICATION_LEASE_MAX_SECONDS,
            configured_ttl,
        ),
    )


class _InsightsPublicationLeaseHeartbeat:
    """Keep a settled marker live while its result is being published."""

    def __init__(
        self,
        entry_id: int,
        user_id: int,
        attempt_key: str,
        result_digest: str,
        lease_seconds: int,
        *,
        execution_claim=None,
    ):
        self._app = current_app._get_current_object()
        self._entry_id = entry_id
        self._user_id = user_id
        self._attempt_key = attempt_key
        self._result_digest = result_digest
        self._lease_seconds = lease_seconds
        self._execution_claim = execution_claim
        self._renewal_interval = max(
            0.25,
            min(float(lease_seconds) / 3, 30.0),
        )
        self._stop_event = Event()
        self._failed_event = Event()
        self._thread = Thread(
            target=self._run,
            name='insights-publication-lease-renewal',
            daemon=True,
        )
        self._started = False
        self._stop_result = None

    def _renew(self) -> bool:
        if self._failed_event.is_set():
            return False
        try:
            with self._app.app_context():
                try:
                    renewed = (
                        credit_service.renew_attempt_publication_lease(
                            self._entry_id,
                            self._user_id,
                            self._attempt_key,
                            self._result_digest,
                            self._lease_seconds,
                            **_execution_claim_arguments(self._execution_claim),
                        )
                    )
                finally:
                    db.session.remove()
        except Exception as exc:
            renewed = False
            logger.error(
                "[InsightsReport] publication lease renewal failed "
                "error_type=%s",
                type(exc).__name__,
            )
        if not renewed:
            self._failed_event.set()
            return False
        return True

    def _run(self) -> None:
        while not self._stop_event.wait(self._renewal_interval):
            if not self._renew():
                return

    def start(self):
        self._started = True
        self._thread.start()
        return self

    def __enter__(self):
        return self.start()

    def stop(self) -> bool:
        if self._stop_result is not None:
            return self._stop_result
        self._stop_event.set()
        if self._started:
            self._thread.join(timeout=1)
            if self._thread.is_alive():
                self._failed_event.set()
                logger.error(
                    "[InsightsReport] publication lease renewal did not stop"
                )
        self._stop_result = not self._failed_event.is_set()
        return self._stop_result

    def __exit__(self, _exc_type, _exc_value, _traceback):
        self.stop()


def _probe_insights_cache(service, user_id, prompt):
    """Return ``(available, report)`` without conflating Redis errors and misses."""
    cache_probe = getattr(service, 'probe_cached_report', None)
    if callable(cache_probe):
        return cache_probe(user_id, prompt)

    cache_reader = getattr(service, 'get_cached_report', None)
    if callable(cache_reader):
        return True, cache_reader(user_id, prompt)

    return True, None


def _insights_attempt_key(service, user_id, prompt) -> str:
    """Fingerprint the exact request for the durable credit-ledger fence."""
    cache_key_factory = getattr(service, '_cache_key', None)
    if callable(cache_key_factory):
        identity = cache_key_factory(user_id, prompt)
    else:
        # Compatibility for narrow provider doubles. The production service's
        # cache key includes the complete provider request and context identity.
        identity = '\0'.join((
            str(user_id),
            str(getattr(service, 'groq_model', '')),
            str(getattr(prompt, 'quote_text', prompt)),
        ))
    fingerprint = hashlib.sha256(identity.encode('utf-8')).hexdigest()
    return f'{AI_INSIGHTS_ATTEMPT_PREFIX}{fingerprint}'


def _insights_report_digest(report: dict) -> str:
    """Fingerprint exactly the provider report that may be cached for reuse."""
    return snapshot_insights_report(report)[1]


def _insights_approval_serializer():
    return URLSafeTimedSerializer(
        current_app.config['SECRET_KEY'],
        salt='changepreneurship-ai-insights-approval-v1',
    )


def _insights_cost_quote(user_id, attempt_key, force_refresh, service, usage_quote, *, issue_approval=True):
    """Build the server-authoritative quote and bind it to this exact report."""
    markup_multiplier = credit_service.markup_multiplier_for_user(user_id)
    credits = credit_service.estimate_credits(
        usage_quote['actual_cost_eur'],
        user_id=user_id,
        markup_multiplier=markup_multiplier,
    )
    billed_price_eur = credits * exact_amount(CREDIT_VALUE_EUR)
    cap_check = SpendingCapService().check_per_action_cap(
        user_id=user_id,
        venture_id=None,
        billed_price=billed_price_eur,
    )
    cap = cap_check.get('cap') or {}
    cap_currency = cap.get('currency', 'EUR')
    cap_is_supported = cap_currency == 'EUR'
    cap_can_be_approved = bool(cap_check.get('requires_approval'))
    cap_blocked = bool(
        not cap_is_supported
        or cap_check.get('reason') == 'Stored per-action cap is invalid.'
        or (not cap_check.get('allowed') and not cap_can_be_approved)
    )
    balance = credit_service.get_balance(user_id)
    monthly_cap = balance.get('monthly_cap')
    numeric_balance = exact_amount(balance.get('balance', 0))
    monthly_spend = exact_amount(balance.get('monthly_spend', 0))
    monthly_remaining = (
        max(0, exact_amount(monthly_cap) - monthly_spend)
        if monthly_cap is not None
        else None
    )
    balance_sufficient = numeric_balance >= credits
    monthly_sufficient = (
        monthly_remaining is None or monthly_remaining >= credits
    )
    payload = {
        'version': 2,
        'approval_id': str(uuid4()) if issue_approval else None,
        'user_id': user_id,
        'attempt_key': attempt_key,
        'refresh': force_refresh,
        'provider': 'groq',
        'model': service.groq_model,
        'input_tokens': usage_quote['input_tokens'],
        'output_tokens': usage_quote['output_tokens'],
        'actual_cost_eur': public_amount(usage_quote['actual_cost_eur']),
        'billed_credits': public_amount(credits),
        'markup_multiplier': markup_multiplier,
        'per_action_cap_id': cap.get('id'),
        'per_action_cap_amount': cap.get('amount'),
        'per_action_cap_currency': cap_currency,
        'per_action_cap_requires_approval': cap_can_be_approved,
    }
    approval_token = _insights_approval_serializer().dumps(payload) if issue_approval else None
    return {
        'approval_token': approval_token,
        'refresh': force_refresh,
        'expires_in_seconds': INSIGHTS_QUOTE_MAX_AGE_SECONDS,
        'currency': 'EUR',
        'max_billed_credits': public_amount(credits),
        'markup_multiplier': markup_multiplier,
        'max_billed_price_eur': public_amount(billed_price_eur),
        'max_actual_cost_eur': public_amount(usage_quote['actual_cost_eur']),
        'input_token_bound': usage_quote['input_tokens'],
        'output_token_bound': usage_quote['output_tokens'],
        'credit_balance': balance.get('balance'),
        'monthly_cap': monthly_cap,
        'monthly_spend': balance.get('monthly_spend'),
        'monthly_cap_remaining': public_amount(monthly_remaining),
        'sufficient_credits': balance_sufficient,
        'within_monthly_cap': monthly_sufficient,
        'per_action_cap': cap if cap else None,
        'per_action_cap_exceeded': not cap_check.get('allowed', False),
        'requires_per_action_cap_approval': cap_can_be_approved,
        'blocked_by_per_action_cap': cap_blocked,
    }


def _insights_approval_is_valid(
    approval_token,
    *,
    user_id,
    attempt_key,
    force_refresh,
    service,
    usage_quote,
    cost_quote,
):
    if not isinstance(approval_token, str) or not approval_token:
        return False
    try:
        approved = _insights_approval_serializer().loads(
            approval_token,
            max_age=INSIGHTS_QUOTE_MAX_AGE_SECONDS,
        )
    except BadSignature:
        return False
    from src.services.insights_approval import approval_fingerprint
    try:
        if not isinstance(approved, dict):
            return False
        approval_fingerprint(approved.get('approval_id'))
    except (ValueError, TypeError, AttributeError):
        return False
    expected = {
        'version': 2,
        'approval_id': approved['approval_id'],
        'user_id': user_id,
        'attempt_key': attempt_key,
        'refresh': force_refresh,
        'provider': 'groq',
        'model': service.groq_model,
        'input_tokens': usage_quote['input_tokens'],
        'output_tokens': usage_quote['output_tokens'],
        'actual_cost_eur': public_amount(usage_quote['actual_cost_eur']),
        'billed_credits': cost_quote['max_billed_credits'],
        'markup_multiplier': cost_quote['markup_multiplier'],
        'per_action_cap_id': (
            cost_quote['per_action_cap'].get('id')
            if cost_quote['per_action_cap']
            else None
        ),
        'per_action_cap_amount': (
            cost_quote['per_action_cap'].get('amount')
            if cost_quote['per_action_cap']
            else None
        ),
        'per_action_cap_currency': (
            cost_quote['per_action_cap'].get('currency', 'EUR')
            if cost_quote['per_action_cap']
            else 'EUR'
        ),
        'per_action_cap_requires_approval': (
            cost_quote['requires_per_action_cap_approval']
        ),
    }
    return approved == expected


def _insights_approval_binding(approval_token, **expected):
    """Only a verified exact quote can become a private reservation binding."""
    if not _insights_approval_is_valid(approval_token, **expected):
        return None
    from src.services.insights_approval import InsightsApprovalBinding, approval_fingerprint
    approved, issued_at = _insights_approval_serializer().loads(approval_token,
        max_age=INSIGHTS_QUOTE_MAX_AGE_SECONDS, return_timestamp=True)
    return InsightsApprovalBinding(
        user_id=approved['user_id'], attempt_key=approved['attempt_key'],
        fingerprint=approval_fingerprint(approved['approval_id']),
        expires_at=issued_at.astimezone(UTC) + timedelta(seconds=INSIGHTS_QUOTE_MAX_AGE_SECONDS),
        actual_cost_eur=exact_amount(approved['actual_cost_eur']),
        billed_credits=exact_amount(approved['billed_credits']),
        input_tokens=approved['input_tokens'], output_tokens=approved['output_tokens'],
        provider=approved['provider'], model=approved['model'],
        markup_multiplier=exact_amount(approved['markup_multiplier']))


def _insights_approval_rejected(error_code):
    return jsonify(success=False, error='This approval cannot authorize another AI request. Review its status before requesting a new estimate.',
        error_code=error_code, retryable=False), 409


def _insights_approval_was_consumed(user_id, approval_token):
    """Read-only replay denial before any legacy compensation/cache recovery.

    Signature/owner/UUID are sufficient only to DENY a consumed identity. This
    never validates a new approval, extends expiry or recreates execution claims.
    Even an expired, genuinely signed consumed token cannot trigger recovery.
    """
    if not isinstance(approval_token, str) or not approval_token:
        return False
    from src.services.insights_approval import approval_fingerprint
    try:
        payload = _insights_approval_serializer().loads(approval_token)
        if (not isinstance(payload, dict) or payload.get('version') != 2
                or payload.get('user_id') != user_id):
            return False
        fingerprint = approval_fingerprint(payload.get('approval_id'))
    except (BadSignature, ValueError, TypeError, AttributeError):
        return False
    return db.session.query(CreditLedgerEntry.id).filter_by(
        approval_fingerprint=fingerprint).first() is not None


def _generate_insights_report(
    service,
    user_id,
    assessment_data,
    *,
    prompt,
    allow_provider_dispatch,
    bypass_cache=False,
):
    kwargs = {
        'prompt': prompt,
        'allow_provider_dispatch': allow_provider_dispatch,
    }
    if hasattr(service, 'get_cached_report'):
        kwargs['bypass_cache'] = bypass_cache
    return service.generate_report(user_id, assessment_data, **kwargs)


def _execution_claim_arguments(execution_claim) -> dict:
    """Keep a trusted executor value out of reports and legacy API call shapes.

    None retains the claimless legacy policy; it cannot authorize a registered
    record. An explicit wrong/stale value is passed through, never discarded
    or replaced by a claimless retry.
    """
    return {} if execution_claim is None else {'execution_claim': execution_claim}


def _refund_reserved_charge(entry_id: int, user_id: int, *, execution_claim=None) -> bool:
    authority = _execution_claim_arguments(execution_claim)
    return (
        credit_service.refund(entry_id, user_id, **authority)
        or credit_service.is_refund_confirmed(entry_id, user_id, **authority)
    )


def _lock_ai_data_access(
    user_id: int,
    *,
    require_ai_processing: bool = False,
) -> str | None:
    """Serialize sensitive-context reads with consent revocation and erasure."""
    lock_user_erasure_fences([user_id])
    consent = get_user_consent_status(user_id, for_update=True)
    locked_user = db.session.get(User, user_id, populate_existing=True)
    if locked_user is None or locked_user.password_hash == 'DELETED':
        return 'ACCOUNT_UNAVAILABLE'
    if require_ai_processing and not consent.get(CATEGORY_AI_PROCESSING, False):
        return 'AI_PROCESSING_CONSENT_REQUIRED'
    if not consent.get(CATEGORY_SENSITIVE, False):
        return 'SENSITIVE_DATA_CONSENT_REQUIRED'
    return None


def _lock_metered_ai_dispatch(user_id: int) -> str | None:
    """Lock and recheck consent immediately before a live provider call.

    The caller keeps the owner lock through provider dispatch and final credit
    settlement/refund, so consent revocation cannot race the provider call.
    """
    return _lock_ai_data_access(user_id, require_ai_processing=True)


def _refund_after_dispatch_failure(entry_id: int, user_id: int, *, execution_claim=None) -> bool:
    """Refund while retaining, or after safely reacquiring, the owner lock."""
    try:
        return _refund_reserved_charge(entry_id, user_id,
            **_execution_claim_arguments(execution_claim))
    except Exception:
        # A failed database statement can invalidate the transaction. Reacquire
        # the stable owner boundary before trying the refund in a fresh one.
        db.session.rollback()
        _lock_metered_ai_dispatch(user_id)
        return _refund_reserved_charge(entry_id, user_id,
            **_execution_claim_arguments(execution_claim))


class _SettledCompensationOutcome(str, Enum):
    """Durable disposition of a settled result that cannot be disclosed."""

    REFUNDED = 'refunded'
    ERASED = 'erased'
    UNRESOLVED = 'unresolved'


def _locked_settled_compensation_state(
    entry_id: int,
    user_id: int,
    *,
    execution_claim=None,
) -> _SettledCompensationOutcome | None:
    """Inspect one settled charge under the canonical erasure lock order."""
    lock_user_erasure_fences([user_id])
    locked_owners = lock_user_rows_for_update([user_id])
    locked_owner = locked_owners[0] if locked_owners else None
    entry = (
        CreditLedgerEntry.query
        .populate_existing()
        .filter_by(id=entry_id, user_id=user_id)
        .first()
    )
    if locked_owner is not None and locked_owner.password_hash == 'DELETED':
        if entry is None:
            return _SettledCompensationOutcome.ERASED
        return _SettledCompensationOutcome.UNRESOLVED
    if not credit_service.registered_execution_allows_transition(entry_id, user_id,
            **_execution_claim_arguments(execution_claim)):
        return _SettledCompensationOutcome.UNRESOLVED
    if entry is not None and entry.status == STATUS_REFUNDED:
        return _SettledCompensationOutcome.REFUNDED
    if (
        locked_owner is not None
        and locked_owner.password_hash != 'DELETED'
        and entry is not None
    ):
        return None
    return _SettledCompensationOutcome.UNRESOLVED


def _compensate_settled_attempt(
    entry_id: int,
    user_id: int,
    *,
    execution_claim=None,
) -> _SettledCompensationOutcome:
    """Refund a hidden settlement or prove erasure already discharged it."""
    user_id = int(user_id)
    try:
        # Repair an aborted transaction and release any earlier row locks before
        # acquiring the advisory fence. The only safe order is advisory -> User
        # -> account/ledger rows, matching account deletion.
        db.session.rollback()
        initial_state = _locked_settled_compensation_state(entry_id, user_id,
            **_execution_claim_arguments(execution_claim))
        if initial_state is not None:
            return initial_state
        if _refund_after_dispatch_failure(entry_id, user_id,
                **_execution_claim_arguments(execution_claim)):
            return _SettledCompensationOutcome.REFUNDED
    except Exception as exc:
        logger.error(
            "[InsightsReport] settled-attempt compensation raised "
            "error_type=%s",
            type(exc).__name__,
        )

    try:
        # A deletion may win while the refund waits or recovers from a failed
        # statement. Re-establish one clean, advisory-first snapshot before a
        # manual billing alarm is allowed.
        db.session.rollback()
        final_state = _locked_settled_compensation_state(entry_id, user_id,
            **_execution_claim_arguments(execution_claim))
        return final_state or _SettledCompensationOutcome.UNRESOLVED
    except Exception as exc:
        logger.error(
            "[InsightsReport] final privacy compensation check failed "
            "error_type=%s",
            type(exc).__name__,
        )
        return _SettledCompensationOutcome.UNRESOLVED


def _relinquish_settled_attempt(
    entry_id: int,
    user_id: int,
    attempt_key: str,
    result_digest: str,
    *,
    execution_claim=None,
) -> bool:
    """Release a stopped publisher's lease after compensation could not run."""
    try:
        return credit_service.relinquish_attempt_publication_lease(
            entry_id,
            user_id,
            attempt_key,
            result_digest,
            **_execution_claim_arguments(execution_claim),
        )
    except Exception as exc:
        logger.error(
            "[InsightsReport] publication lease relinquish failed "
            "error_type=%s",
            type(exc).__name__,
        )
        db.session.rollback()
        return False


def _refunded_usage_receipt(entry_id: int, user_id: int, *, execution_claim=None) -> dict | None:
    entry = (
        CreditLedgerEntry.query
        .filter_by(id=entry_id, user_id=user_id)
        .first()
    )
    if entry is None:
        return None
    db.session.refresh(entry)
    if (entry.status != STATUS_REFUNDED
            or not credit_service.registered_execution_allows_transition(entry_id, user_id,
                **_execution_claim_arguments(execution_claim))):
        return None
    receipt = entry.to_dict()
    receipt['description'] = AI_INSIGHTS_CREDIT_DESCRIPTION
    receipt.pop('reconciliation_result_digest', None)
    receipt.pop('reconciliation_publication_lease_expires_at', None)
    return receipt


def _billing_integrity_failure(*, retryable: bool = False):
    return jsonify({
        'success': False,
        'error': 'The reserved credit refund could not be verified.',
        'error_code': 'BILLING_RECONCILIATION_REQUIRED',
        'retryable': retryable,
        'reconciliation_required': True,
    }), 503


def _manual_billing_reconciliation_failure():
    return jsonify({
        'success': False,
        'error': 'An earlier AI credit reservation requires reconciliation.',
        'error_code': 'BILLING_RECONCILIATION_REQUIRED',
        'retryable': False,
        'reconciliation_required': True,
    }), 503


def _insights_execution_unconfirmed():
    """Payload-free response: no DB refresh, refund or invented stop evidence."""
    return jsonify({
        'success': False,
        'error': 'AI execution could not be confirmed. The reservation requires reconciliation before retrying.',
        'error_code': 'AI_EXECUTION_UNCONFIRMED',
        'execution_status': 'pending',
        'retryable': False,
        'reconciliation_required': True,
    }), 503


def _insights_deduplication_failure():
    return jsonify({
        'success': False,
        'error': 'AI request deduplication is temporarily unavailable.',
        'error_code': 'AI_DEDUPLICATION_UNAVAILABLE',
        'retryable': True,
        'credits_charged': False,
    }), 503


def _rollback_failed_reconciliation_lookup() -> None:
    try:
        db.session.rollback()
    except Exception as exc:
        logger.error(
            "[InsightsReport] reconciliation lookup rollback failed "
            "error_type=%s",
            type(exc).__name__,
        )


def _reconcile_insights_attempts_before_reuse(
    user_id: int,
    attempt_key: str,
):
    try:
        blocked_attempt = credit_service.reconcile_attempts_before_reuse(
            user_id,
            'ai_insights_report',
            attempt_key,
        )
    except Exception as exc:
        logger.error(
            "[InsightsReport] account-wide reconciliation failed "
            "error_type=%s",
            type(exc).__name__,
        )
        _rollback_failed_reconciliation_lookup()
        return _insights_deduplication_failure()
    if blocked_attempt is None:
        return None
    if blocked_attempt.get('error') == (
        'ACTION_MANUAL_RECONCILIATION_REQUIRED'
    ):
        return _manual_billing_reconciliation_failure()
    if blocked_attempt.get('error') != 'ACTION_RECONCILIATION_REQUIRED':
        return _insights_deduplication_failure()
    return None


def _metering_is_verifiable(metering) -> bool:
    if not isinstance(metering, dict):
        return False
    return all(
        isinstance(metering.get(key), int)
        and not isinstance(metering.get(key), bool)
        and metering[key] > 0
        for key in ('input_tokens', 'output_tokens')
    )


def _insights_confidence(assessment_data: dict) -> dict:
    """Label a provider report from the amount of real assessment context used."""
    phases = assessment_data.get('phases') or []
    responses = [
        response for items in (assessment_data.get('responses') or {}).values()
        for response in (items or [])
    ]
    answer_count = len(responses)
    completed_count = sum(1 for phase in phases if phase.get('completed'))
    problem = next(
        (
            str(response.get('response_value') or '')
            for response in responses
            if 'problem' in str(response.get('question_id') or response.get('question_text') or '').lower()
        ),
        '',
    )
    assessment = AIConfidenceService().assess_confidence(
        'INSIGHTS_REPORT',
        {
            'assessment_responses': f'{answer_count} assessment responses' if answer_count else '',
            'completed_phases': f'{completed_count} completed phases' if completed_count else '',
            'problem': problem,
        },
        output='AI insights report',
        context_richness=min(10, completed_count + min(answer_count, 7)),
    )
    return assessment.to_dict()


def _insights_governance_metadata(prepared_prompt) -> dict:
    governance_meta = {'label': 'AI_INTERPRETATION'}
    context_metadata = getattr(prepared_prompt, 'context', None)
    if context_metadata is None:
        return governance_meta
    return {
        'label': 'AI_INTERPRETATION',
        'source_version': context_metadata.source_version,
        'evidence_count': context_metadata.evidence_count,
        'blockers_remain': context_metadata.blockers_remain,
        'cannot_override': list(context_metadata.cannot_override),
    }


def _insights_success_response(
    report,
    *,
    governance,
    ai_confidence,
    usage_receipt,
    from_cache,
):
    """Serialize the complete success response before publishing fresh cache."""
    return jsonify({
        'success': True,
        'report': report,
        'governance': governance,
        'ai_confidence': ai_confidence,
        'usage_receipt': usage_receipt,
        'from_cache': from_cache,
    })


def _final_insights_privacy_boundary_available(service, user_id: int) -> bool:
    """Serialize a final founder-data disclosure with account erasure."""
    user_id = int(user_id)
    try:
        # All success data is already materialized. Start a clean transaction so
        # no earlier read/row lock can invert the canonical advisory -> User
        # order, then retain both locks through response teardown.
        db.session.rollback()
        lock_user_erasure_fences([user_id])
        locked_owners = lock_user_rows_for_update([user_id])
        owner = locked_owners[0] if locked_owners else None
    except Exception as exc:
        logger.error(
            "[InsightsReport] final founder owner probe failed error_type=%s",
            type(exc).__name__,
        )
        return False
    if owner is None or owner.password_hash == 'DELETED':
        logger.warning(
            "[InsightsReport] success disclosure blocked because founder "
            "account is unavailable"
        )
        return False
    try:
        consent = get_user_consent_status(user_id)
    except Exception as exc:
        logger.error(
            "[InsightsReport] final consent probe failed error_type=%s",
            type(exc).__name__,
        )
        return False
    if not consent.get(CATEGORY_SENSITIVE, False):
        logger.info(
            "[InsightsReport] success disclosure blocked because sensitive-data consent is inactive"
        )
        return False
    probe = getattr(service, 'probe_personal_cache_state', None)
    if not callable(probe):
        logger.error(
            "[InsightsReport] final founder-data boundary probe is missing"
        )
        return False
    try:
        state = probe(user_id)
    except Exception as exc:
        logger.error(
            "[InsightsReport] final founder-data boundary probe failed "
            "error_type=%s",
            type(exc).__name__,
        )
        state = PersonalCacheState.UNAVAILABLE
    if state is PersonalCacheState.AVAILABLE:
        return True
    logger.warning(
        "[InsightsReport] success disclosure blocked by final founder-data "
        "boundary state=%s",
        getattr(state, 'value', 'unavailable'),
    )
    return False


def _insights_personal_data_unavailable():
    """Return one public response for either erasure fencing or cache failure."""
    return jsonify({
        'success': False,
        'error': 'AI insights are temporarily unavailable.',
        'error_code': 'AI_INSIGHTS_UNAVAILABLE',
        'retryable': True,
        'credits_charged': False,
    }), 503


def _guard_insights_success(service, user_id: int, response):
    if not _final_insights_privacy_boundary_available(service, user_id):
        return _insights_personal_data_unavailable()
    return response, 200


@ai_bp.route('/consensus', methods=['GET'])
def get_consensus():
    """Retire the unmetered legacy provider-consensus endpoint.

    Live AI generation is available only through ``POST /insights-report``,
    where consent, provider pricing, credit reservation, settlement, and
    refund behavior are enforced as one boundary.
    """
    _user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    return jsonify({
        'success': False,
        'error': 'This endpoint is retired',
        'error_code': 'AI_CONSENSUS_ENDPOINT_RETIRED',
        'detail': (
            'Use POST /api/ai/insights-report for consented, metered AI '
            'insights.'
        ),
        'replacement': '/api/ai/insights-report',
        'retryable': False,
        'credits_charged': False,
    }), 410


@ai_bp.route('/executive-summary', methods=['GET'])
def get_executive_summary():
    """Retired alias for the unmetered consensus endpoint."""
    return get_consensus()

@ai_bp.route('/dashboard/executive-summary', methods=['GET'])
def get_dashboard_executive_summary():
    """Retired dashboard alias for the unmetered consensus endpoint."""
    return get_consensus()


def health_check():
    """Check AI service health and available LLMs"""
    service = AIConsensusService()

    # Sprint 4: service._available is the list of (provider, label) with a
    # configured key — this also fixes a pre-existing bug where this endpoint
    # read service.hf_key, an attribute that never existed (always AttributeError -> 500).
    available_llms = [label for _provider, label in service._available]

    return jsonify({
        'status': 'healthy',
        'available_llms': available_llms,
        'llm_count': len(available_llms),
        'fallback_enabled': True
    }), 200


# ---------------------------------------------------------------------------
# Full AI Insights Report (Entrepreneur + Venture + Alignment)
# ---------------------------------------------------------------------------

@ai_bp.route('/insights-report', methods=['GET', 'POST'])
@limiter.limit('10 per hour', key_func=authenticated_user_or_ip)
def get_insights_report():
    """
    Generate the full AI-powered Entrepreneur & Venture insights report.

    The report is built by sending all assessment responses to the Groq LLM
    (llama-3.3-70b-versatile) with a structured JSON prompt, so every score,
    insight, sweet-spot and risk-zone is AI-reasoned — not deterministic.

    JSON body:
        {"refresh": true}  — bypass Redis cache and regenerate

    Returns:
        {
          success: true,
          report: { entrepreneur, venture, alignment, readiness, consensus, ... }
        }
    """
    from src.services.insights_owned_auth import owned_early_response
    early = owned_early_response()
    if early is not None:
        return early
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    # Flask also dispatches implicit HEAD requests to this GET-enabled route.
    # Only POST may enter consent, preparation, generation or billing work.
    if request.method != 'POST':
        response = jsonify({
            'success': False,
            'error': 'Use POST to generate AI insights',
        })
        response.headers['Allow'] = 'POST'
        return response, 405

    # Serialize the first sensitive-data read with consent revocation. A later
    # metered dispatch repeats this lock/check after reservation and before the
    # provider call.
    try:
        read_block = _lock_ai_data_access(
            user.id,
            require_ai_processing=True,
        )
    except Exception as exc:
        db.session.rollback()
        logger.error(
            "[InsightsReport] initial consent boundary failed error_type=%s",
            type(exc).__name__,
        )
        return jsonify({
            'success': False,
            'error': 'AI insights are temporarily unavailable.',
            'error_code': 'AI_CONSENT_STATE_UNAVAILABLE',
            'retryable': True,
            'credits_charged': False,
        }), 503
    if read_block == 'ACCOUNT_UNAVAILABLE':
        return jsonify({
            'success': False,
            'error': 'The account is no longer available.',
            'error_code': read_block,
            'retryable': False,
            'credits_charged': False,
        }), 401
    if read_block:
        category = (
            CATEGORY_SENSITIVE
            if read_block == 'SENSITIVE_DATA_CONSENT_REQUIRED'
            else CATEGORY_AI_PROCESSING
        )
        return jsonify({
            'success': False,
            'error': f'{category} consent is required before generating AI insights',
            'error_code': read_block,
            'consent_required': [category],
            'retryable': False,
            'credits_charged': False,
        }), 403

    charge_entry_id = None
    settled_entry_id = None
    settled_result_digest = None
    attempt_key = None
    publication_lease_heartbeat = None
    try:
        raw_body = request.get_data(cache=True)
        if not raw_body:
            data = {}
        elif not request.is_json:
            return jsonify({
                'success': False,
                'error': 'Content-Type must be application/json',
            }), 415
        else:
            try:
                data = request.get_json(silent=False)
            except BadRequest:
                return jsonify({
                    'success': False,
                    'error': 'Request body contains invalid JSON',
                }), 400
        if not isinstance(data, dict):
            return jsonify({
                'success': False,
                'error': 'Request body must be a JSON object',
            }), 400
        force_refresh = data.get('refresh', False)
        if not isinstance(force_refresh, bool):
            return jsonify({
                'success': False,
                'error': 'refresh must be a boolean',
            }), 400
        approved = data.get('approved', False)
        if not isinstance(approved, bool):
            return jsonify({
                'success': False,
                'error': 'approved must be a boolean',
            }), 400
        approval_token = data.get('approval_token')
        if approval_token is not None and not isinstance(approval_token, str):
            return jsonify({
                'success': False,
                'error': 'approval_token must be a string',
            }), 400
        if approved and _insights_approval_was_consumed(user.id, approval_token):
            db.session.rollback()
            return _insights_approval_rejected('AI_APPROVAL_ALREADY_USED')
        from src.services.insights_http_runtime import _is_pending_transport
        if _is_pending_transport(current_app):
            # Only the fixed owned worker can install the private invocation.
            # Never fall through to legacy generation/recovery, even on error.
            from src.services.insights_owned_operation import run_owned_approved
            return run_owned_approved(user.id, data)
        service = InsightsReportService()
        assessment_data = collect_assessment_data(user.id)
        ai_confidence = _insights_confidence(assessment_data)
        prepared_prompt = None
        cached_before = None
        cache_available = True
        cache_hit = False
        cache_reader = getattr(service, 'get_cached_report', None)
        cache_probe = getattr(service, 'probe_cached_report', None)
        if callable(cache_reader) or callable(cache_probe):
            prepared_prompt = service.build_prompt(user.id, assessment_data)
            cache_available, cached_before = _probe_insights_cache(
                service,
                user.id,
                prepared_prompt,
            )
            cache_hit = cached_before is not None
        else:
            cache_hit = service.will_hit_cache(
                user.id,
                assessment_data,
            )
        usage_receipt = None
        from_cache = False
        governance_meta = _insights_governance_metadata(prepared_prompt)
        reconciliation_hint = None
        if prepared_prompt is None:
            prompt_builder = getattr(service, 'build_prompt', None)
            if callable(prompt_builder):
                prepared_prompt = prompt_builder(
                    user.id,
                    assessment_data,
                )
                governance_meta = _insights_governance_metadata(
                    prepared_prompt,
                )
        attempt_key = _insights_attempt_key(
            service,
            user.id,
            prepared_prompt,
        )
        reconciliation_failure = _reconcile_insights_attempts_before_reuse(
            user.id,
            attempt_key,
        )
        if reconciliation_failure is not None:
            return reconciliation_failure
        try:
            reconciliation_hint = credit_service.get_reconciliation_attempt(
                user.id,
                'ai_insights_report',
                attempt_key,
            )
        except credit_service.UnresolvedAIExecution:
            _rollback_failed_reconciliation_lookup()
            return _manual_billing_reconciliation_failure()
        except Exception as exc:
            logger.error(
                "[InsightsReport] attempt reconciliation lookup failed "
                "error_type=%s",
                type(exc).__name__,
            )
            _rollback_failed_reconciliation_lookup()
            return _insights_deduplication_failure()

        if (
            cache_hit
            and not force_refresh
            and cached_before is not None
            and reconciliation_hint is None
        ):
            report = dict(cached_before)
            report['_from_cache'] = True
        elif (
            cache_hit
            and not force_refresh
            and reconciliation_hint is None
        ):
            report = _generate_insights_report(
                service,
                user.id,
                assessment_data,
                prompt=prepared_prompt,
                allow_provider_dispatch=False,
            )
        elif (
            (
                not bool(service.groq_key)
                or is_capability_stopped(AI_PROVIDER)
            )
            and reconciliation_hint is None
        ):
            report = _generate_insights_report(
                service,
                user.id,
                assessment_data,
                prompt=prepared_prompt,
                allow_provider_dispatch=False,
                bypass_cache=force_refresh,
            )
        else:
            if prepared_prompt is None:
                prepared_prompt = service.build_prompt(
                    user.id,
                    assessment_data,
                )
                governance_meta = _insights_governance_metadata(
                    prepared_prompt,
                )
            if attempt_key is None:
                attempt_key = _insights_attempt_key(
                    service,
                    user.id,
                    prepared_prompt,
                )

            if not cache_available:
                return jsonify({
                    'success': False,
                    'error': 'AI request deduplication is temporarily unavailable.',
                    'error_code': 'AI_DEDUPLICATION_UNAVAILABLE',
                    'retryable': True,
                    'credits_charged': False,
                }), 503

            baseline_revision = None
            cache_revision = getattr(service, 'cache_revision', None)
            if callable(cache_revision):
                baseline_revision = cache_revision(cached_before)

            with _insights_generation_boundary(
                service,
                user.id,
                prepared_prompt,
            ) as renew_generation_boundary:
                if not callable(renew_generation_boundary):
                    return jsonify({
                        'success': False,
                        'error': 'AI request deduplication is temporarily unavailable.',
                        'error_code': 'AI_DEDUPLICATION_UNAVAILABLE',
                        'retryable': True,
                        'credits_charged': False,
                    }), 503

                (
                    current_cache_available,
                    current_cached,
                ) = _probe_insights_cache(
                    service,
                    user.id,
                    prepared_prompt,
                )
                if not current_cache_available:
                    return jsonify({
                        'success': False,
                        'error': 'AI request deduplication is temporarily unavailable.',
                        'error_code': 'AI_DEDUPLICATION_UNAVAILABLE',
                        'retryable': True,
                        'credits_charged': False,
                    }), 503
                current_revision = (
                    cache_revision(current_cached)
                    if callable(cache_revision)
                    else None
                )
                use_current_cache = (
                    current_cached is not None
                    and (
                        not force_refresh
                        or current_revision != baseline_revision
                    )
                )
                rejected_reconciliation_cache_visible = False
                rejected_reconciliation_cache_digest = None

                reconciliation_failure = (
                    _reconcile_insights_attempts_before_reuse(
                        user.id,
                        attempt_key,
                    )
                )
                if reconciliation_failure is not None:
                    return reconciliation_failure

                try:
                    reconciliation_attempt = (
                        credit_service.get_reconciliation_attempt(
                            user.id,
                            'ai_insights_report',
                            attempt_key,
                        )
                    )
                except credit_service.UnresolvedAIExecution:
                    _rollback_failed_reconciliation_lookup()
                    return _manual_billing_reconciliation_failure()
                except Exception as exc:
                    logger.error(
                        "[InsightsReport] locked reconciliation lookup failed "
                        "error_type=%s",
                        type(exc).__name__,
                    )
                    _rollback_failed_reconciliation_lookup()
                    return _insights_deduplication_failure()
                if reconciliation_attempt is not None:
                    reconciliation_entry_id = reconciliation_attempt.get('id')
                    reconciliation_result_digest = reconciliation_attempt.get(
                        'reconciliation_result_digest',
                    )
                    if (
                        not reconciliation_entry_id
                        or not reconciliation_result_digest
                        or not renew_generation_boundary()
                    ):
                        return jsonify({
                            'success': False,
                            'error': 'AI request deduplication is temporarily unavailable.',
                            'error_code': 'AI_DEDUPLICATION_UNAVAILABLE',
                            'retryable': True,
                            'credits_charged': False,
                        }), 503

                    reconciliation_cache_matches = False
                    current_cache_digest = None
                    if current_cached is not None:
                        try:
                            current_cache_digest = _insights_report_digest(
                                current_cached,
                            )
                            reconciliation_cache_matches = (
                                current_cache_digest
                                == reconciliation_result_digest
                            )
                        except (TypeError, ValueError) as exc:
                            logger.error(
                                "[InsightsReport] reconciliation cache "
                                "fingerprint failed error_type=%s",
                                type(exc).__name__,
                            )

                    if reconciliation_cache_matches:
                        cached_response = dict(current_cached)
                        recovery_receipt = dict(reconciliation_attempt)
                        recovery_receipt.pop(
                            'reconciliation_result_digest',
                            None,
                        )
                        recovery_receipt.pop(
                            'reconciliation_publication_lease_expires_at',
                            None,
                        )
                        recovery_receipt['description'] = (
                            AI_INSIGHTS_CREDIT_DESCRIPTION
                        )
                        success_response = _insights_success_response(
                            cached_response,
                            governance=governance_meta,
                            ai_confidence=ai_confidence,
                            usage_receipt=recovery_receipt,
                            from_cache=True,
                        )
                        try:
                            reconciled = credit_service.resolve_attempt(
                                reconciliation_entry_id,
                                user.id,
                                attempt_key,
                                AI_INSIGHTS_CREDIT_DESCRIPTION,
                                reconciliation_result_digest,
                            )
                        except Exception as exc:
                            reconciled = False
                            logger.error(
                                "[InsightsReport] retry reconciliation "
                                "resolution raised error_type=%s",
                                type(exc).__name__,
                            )

                        if not reconciled:
                            compensation = _compensate_settled_attempt(
                                reconciliation_entry_id,
                                user.id,
                            )
                            if (
                                compensation
                                is _SettledCompensationOutcome.UNRESOLVED
                            ):
                                return _billing_integrity_failure(
                                    retryable=True,
                                )
                            if compensation is _SettledCompensationOutcome.ERASED:
                                return _insights_personal_data_unavailable()
                            logger.warning(
                                "[InsightsReport] exact cached settlement was "
                                "refunded because durable fence release could "
                                "not be confirmed"
                            )
                            return _insights_deduplication_failure()

                        if not _final_insights_privacy_boundary_available(
                            service,
                            user.id,
                        ):
                            compensation = _compensate_settled_attempt(
                                reconciliation_entry_id,
                                user.id,
                            )
                            if (
                                compensation
                                is _SettledCompensationOutcome.UNRESOLVED
                            ):
                                return _billing_integrity_failure(
                                    retryable=True,
                                )
                            return _insights_personal_data_unavailable()
                        return success_response, 200

                    compensation = _compensate_settled_attempt(
                        reconciliation_entry_id,
                        user.id,
                    )
                    if compensation is _SettledCompensationOutcome.UNRESOLVED:
                        return _billing_integrity_failure(retryable=True)
                    if compensation is _SettledCompensationOutcome.ERASED:
                        return _insights_personal_data_unavailable()
                    # A visible cache entry with a different digest predates
                    # this settled provider result. Treat it as a miss so its
                    # stale content can never justify retaining the charge.
                    rejected_reconciliation_cache_visible = (
                        current_cached is not None
                    )
                    rejected_reconciliation_cache_digest = (
                        current_cache_digest
                    )
                    use_current_cache = False

                if use_current_cache:
                    report = dict(current_cached)
                    report['_from_cache'] = True
                else:
                    if (
                        not bool(service.groq_key)
                        or is_capability_stopped(AI_PROVIDER)
                    ):
                        return jsonify({
                            'success': False,
                            'error': 'No usable AI result is currently available.',
                            'error_code': 'PROVIDER_UNAVAILABLE',
                            'retryable': True,
                            'credits_charged': False,
                        }), 503
                    if not token_pricing_configured():
                        return jsonify({
                            'success': False,
                            'error': 'Token pricing must be configured before live provider usage is enabled.',
                        }), 503
                    usage_quote = quote(
                        prepared_prompt.quote_text,
                        INSIGHTS_REPORT_MAX_OUTPUT_TOKENS,
                        framing_tokens=INSIGHTS_REPORT_CHAT_FRAMING_TOKEN_BOUND,
                    )
                    cost_quote = _insights_cost_quote(
                        user.id,
                        attempt_key,
                        force_refresh,
                        service,
                        usage_quote,
                        issue_approval=False,
                    )
                    if cost_quote['blocked_by_per_action_cap']:
                        return jsonify({
                            'success': False,
                            'approval_required': False,
                            'error': 'The configured per-action spending cap blocks this report.',
                            'error_code': 'PER_ACTION_SPENDING_CAP_BLOCKED',
                            'quote': {
                                key: value
                                for key, value in cost_quote.items()
                                if key != 'approval_token'
                            },
                            'credits_charged': False,
                        }), 403
                    if (
                        approved is not True
                        or not _insights_approval_is_valid(
                            approval_token,
                            user_id=user.id,
                            attempt_key=attempt_key,
                            force_refresh=force_refresh,
                            service=service,
                            usage_quote=usage_quote,
                            cost_quote=cost_quote,
                        )
                    ):
                        cost_quote = _insights_cost_quote(user.id, attempt_key,
                            force_refresh, service, usage_quote)
                        return jsonify({
                            'success': False,
                            'approval_required': True,
                            'error': 'Review and approve the estimated usage before generating this report.',
                            'error_code': 'AI_USAGE_APPROVAL_REQUIRED',
                            'quote': cost_quote,
                            'credits_charged': False,
                        }), 428
                    approval_binding = _insights_approval_binding(approval_token,
                        user_id=user.id, attempt_key=attempt_key, force_refresh=force_refresh,
                        service=service, usage_quote=usage_quote, cost_quote=cost_quote)
                    if approval_binding is None:
                        return _insights_approval_rejected('AI_APPROVAL_INVALID')
                    charge_request = {
                        'insights_approval': approval_binding,
                        'user_id': user.id,
                        'action_type': 'ai_insights_report',
                        'category': CATEGORY_AI_REASONING,
                        'actual_cost_eur': usage_quote['actual_cost_eur'],
                        'description': AI_INSIGHTS_CREDIT_DESCRIPTION,
                        'input_tokens': usage_quote['input_tokens'],
                        'output_tokens': usage_quote['output_tokens'],
                        'provider': 'groq',
                        'model': service.groq_model,
                        'attempt_key': attempt_key,
                        'markup_multiplier': cost_quote['markup_multiplier'],
                    }
                    allowed, info = credit_service.charge(**charge_request)
                    if (
                        not allowed
                        and info.get('error')
                        == 'ACTION_RECONCILIATION_REQUIRED'
                    ):
                        reconciliation_entry_id = info.get(
                            'pending_entry_id',
                        )
                        if not reconciliation_entry_id:
                            return _billing_integrity_failure(retryable=True)
                        compensation = _compensate_settled_attempt(
                            reconciliation_entry_id,
                            user.id,
                        )
                        if (
                            compensation
                            is _SettledCompensationOutcome.UNRESOLVED
                        ):
                            return _billing_integrity_failure(retryable=True)
                        if compensation is _SettledCompensationOutcome.ERASED:
                            return _insights_personal_data_unavailable()
                        allowed, info = credit_service.charge(**charge_request)
                    if not allowed:
                        if info.get('error') in ('AI_APPROVAL_ALREADY_USED', 'AI_APPROVAL_INVALID'):
                            return _insights_approval_rejected(info['error'])
                        if info.get('error') == 'ACTION_IN_PROGRESS':
                            return jsonify({
                                'success': False,
                                'error': 'AI request deduplication is temporarily unavailable.',
                                'error_code': 'AI_DEDUPLICATION_UNAVAILABLE',
                                'retryable': True,
                                'credits_charged': False,
                            }), 503
                        if (
                            info.get('error')
                            == 'ACTION_MANUAL_RECONCILIATION_REQUIRED'
                        ):
                            return _manual_billing_reconciliation_failure()
                        return jsonify({
                            'success': False,
                            'error': info.get('error', 'INSUFFICIENT_CREDITS'),
                            'balance': info.get('balance'),
                            'required_credits': info.get('required'),
                        }), 402
                    charge_entry_id = info.get('entry', {}).get('id')
                    attempt_fenced = info.get('attempt_key') == attempt_key
                    if not charge_entry_id:
                        raise RuntimeError(
                            "Reserved credit entry was not confirmed"
                        )

                    dispatch_block = _lock_metered_ai_dispatch(user.id)
                    if dispatch_block:
                        charge_still_exists = (
                            CreditLedgerEntry.query
                            .filter_by(
                                id=charge_entry_id,
                                user_id=user.id,
                            )
                            .first()
                            is not None
                        )
                        # Account deletion purges the owner's ledger and balance
                        # before committing its tombstone. An absent reservation
                        # is already discharged only on this locked path.
                        if (
                            charge_still_exists
                            and not _refund_reserved_charge(
                                charge_entry_id,
                                user.id,
                            )
                        ):
                            return _billing_integrity_failure()
                        if (
                            not charge_still_exists
                            and dispatch_block != 'ACCOUNT_UNAVAILABLE'
                        ):
                            return _billing_integrity_failure()
                        if dispatch_block == 'ACCOUNT_UNAVAILABLE':
                            return jsonify({
                                'success': False,
                                'error': 'The account is no longer available.',
                                'error_code': dispatch_block,
                                'retryable': False,
                                'credits_charged': False,
                            }), 401
                        return jsonify({
                            'success': False,
                            'error': (
                                'SENSITIVE_DATA consent is required before generating AI insights'
                                if dispatch_block == 'SENSITIVE_DATA_CONSENT_REQUIRED'
                                else 'AI_PROCESSING consent is required before generating AI insights'
                            ),
                            'error_code': dispatch_block,
                            'consent_required': [
                                CATEGORY_SENSITIVE
                                if dispatch_block == 'SENSITIVE_DATA_CONSENT_REQUIRED'
                                else CATEGORY_AI_PROCESSING
                            ],
                            'retryable': False,
                            'credits_charged': False,
                        }), 403

                    if not renew_generation_boundary():
                        if not _refund_reserved_charge(
                            charge_entry_id,
                            user.id,
                        ):
                            return _billing_integrity_failure()
                        charge_entry_id = None
                        return jsonify({
                            'success': False,
                            'error': 'AI request deduplication is temporarily unavailable.',
                            'error_code': 'AI_DEDUPLICATION_UNAVAILABLE',
                            'retryable': True,
                            'credits_charged': False,
                        }), 503

                    (
                        final_cache_available,
                        final_cached,
                    ) = _probe_insights_cache(
                        service,
                        user.id,
                        prepared_prompt,
                    )
                    if not final_cache_available:
                        if not _refund_reserved_charge(
                            charge_entry_id,
                            user.id,
                        ):
                            return _billing_integrity_failure()
                        charge_entry_id = None
                        return jsonify({
                            'success': False,
                            'error': 'AI request deduplication is temporarily unavailable.',
                            'error_code': 'AI_DEDUPLICATION_UNAVAILABLE',
                            'retryable': True,
                            'credits_charged': False,
                        }), 503

                    final_revision = (
                        cache_revision(final_cached)
                        if callable(cache_revision)
                        else None
                    )
                    if rejected_reconciliation_cache_visible:
                        try:
                            final_cache_digest = _insights_report_digest(
                                final_cached,
                            )
                        except (TypeError, ValueError):
                            final_cache_digest = None
                        use_final_cache = bool(
                            final_cached is not None
                            and rejected_reconciliation_cache_digest is not None
                            and final_cache_digest
                            != rejected_reconciliation_cache_digest
                        )
                    else:
                        use_final_cache = (
                            final_cached is not None
                            and (
                                not force_refresh
                                or final_revision != baseline_revision
                            )
                        )
                    if use_final_cache:
                        if not _refund_reserved_charge(
                            charge_entry_id,
                            user.id,
                        ):
                            return _billing_integrity_failure()
                        charge_entry_id = None
                        cached_response = dict(final_cached)
                        success_response = _insights_success_response(
                            cached_response,
                            governance=governance_meta,
                            ai_confidence=ai_confidence,
                            usage_receipt=None,
                            from_cache=True,
                        )
                        return _guard_insights_success(
                            service,
                            user.id,
                            success_response,
                        )

                    if is_capability_stopped(AI_PROVIDER):
                        if not _refund_reserved_charge(
                            charge_entry_id,
                            user.id,
                        ):
                            return _billing_integrity_failure()
                        charge_entry_id = None
                        return jsonify({
                            'success': False,
                            'error': 'No usable AI result is currently available.',
                            'error_code': 'PROVIDER_UNAVAILABLE',
                            'retryable': True,
                            'credits_charged': False,
                        }), 503

                    report = _generate_insights_report(
                        service,
                        user.id,
                        assessment_data,
                        prompt=prepared_prompt,
                        allow_provider_dispatch=True,
                        bypass_cache=True,
                    )

                    usage_unverifiable = bool(
                        report.pop('_usage_unverifiable', False)
                    )
                    metering = report.pop('_metering', None)
                    if (
                        not report.get('_fallback')
                        and not _metering_is_verifiable(metering)
                    ):
                        usage_unverifiable = True
                        metering = None

                    if report.get('_fallback') or usage_unverifiable:
                        if not _refund_reserved_charge(
                            charge_entry_id,
                            user.id,
                        ):
                            return _billing_integrity_failure()
                        charge_entry_id = None
                    else:
                        actual_cost = cost_eur(
                            metering['input_tokens'],
                            metering['output_tokens'],
                        )
                        settled_result_digest = _insights_report_digest(report)
                        publication_lease_seconds = (
                            _insights_publication_lease_seconds(service)
                        )
                        publication_lease_expires_at = (
                            int(time.time()) + publication_lease_seconds
                        )
                        usage_receipt = credit_service.settle_quote(
                            charge_entry_id,
                            user.id,
                            actual_cost,
                            metering['input_tokens'],
                            metering['output_tokens'],
                            metering.get('provider'),
                            metering.get('model'),
                            reconciliation_attempt_key=attempt_key,
                            reconciliation_result_digest=(
                                settled_result_digest
                            ),
                            reconciliation_publication_lease_expires_at=(
                                publication_lease_expires_at
                            ),
                        )
                        if not usage_receipt:
                            raise RuntimeError(
                                "Reserved credit settlement was not confirmed"
                            )
                        settled_entry_id = charge_entry_id
                        # The provider usage is now durably settled. Keep its
                        # output-bound marker and id available for recovery
                        # until response serialization, cache durability, and
                        # fence release have all completed.
                        charge_entry_id = None
                        if attempt_fenced:
                            publication_lease_heartbeat = (
                                _InsightsPublicationLeaseHeartbeat(
                                    settled_entry_id,
                                    user.id,
                                    attempt_key,
                                    settled_result_digest,
                                    publication_lease_seconds,
                                ).start()
                            )
                        if attempt_fenced:
                            usage_receipt = dict(usage_receipt)
                            usage_receipt['description'] = (
                                AI_INSIGHTS_CREDIT_DESCRIPTION
                            )
                        success_response = _insights_success_response(
                            report,
                            governance=governance_meta,
                            ai_confidence=ai_confidence,
                            usage_receipt=usage_receipt,
                            from_cache=False,
                        )

                        cache_publisher = getattr(
                            service,
                            'publish_cached_report',
                            None,
                        )
                        publication_confirmed = False
                        if callable(cache_publisher):
                            try:
                                publication_confirmed = bool(
                                    cache_publisher(
                                        user.id,
                                        prepared_prompt,
                                        report,
                                    )
                                )
                            except Exception as exc:
                                logger.error(
                                    "[InsightsReport] cache publication "
                                    "raised after settlement error_type=%s",
                                    type(exc).__name__,
                                )
                            if not publication_confirmed:
                                logger.warning(
                                    "[InsightsReport] settled result cache "
                                    "publication was not confirmed"
                                )

                        if not publication_confirmed and attempt_fenced:
                            try:
                                (
                                    verification_available,
                                    cached_after_publication,
                                ) = _probe_insights_cache(
                                    service,
                                    user.id,
                                    prepared_prompt,
                                )
                                verified_cache_digest = (
                                    _insights_report_digest(cached_after_publication)
                                    if verification_available and cached_after_publication is not None
                                    else None
                                )
                            except Exception as exc:
                                verification_available = False
                                cached_after_publication = None
                                verified_cache_digest = None
                                logger.error(
                                    "[InsightsReport] cache publication "
                                    "verification raised error_type=%s",
                                    type(exc).__name__,
                                )
                            publication_confirmed = bool(
                                verification_available
                                # Python equality accepts 0 == 0.0 == -0.0.
                                # Only the immutable digest recorded at
                                # settlement can confirm this publication.
                                and verified_cache_digest == settled_result_digest
                            )
                            if publication_confirmed:
                                logger.info(
                                    "[InsightsReport] settled result cache "
                                    "visibility confirmed after publication "
                                    "failure"
                                )

                        publication_lease_healthy = True
                        if publication_lease_heartbeat is not None:
                            publication_lease_healthy = (
                                publication_lease_heartbeat.stop()
                            )
                            publication_lease_heartbeat = None
                        if not publication_lease_healthy:
                            publication_confirmed = False

                        resolved = not attempt_fenced
                        if publication_confirmed and attempt_fenced:
                            try:
                                resolved = credit_service.resolve_attempt(
                                    settled_entry_id,
                                    user.id,
                                    attempt_key,
                                    AI_INSIGHTS_CREDIT_DESCRIPTION,
                                    settled_result_digest,
                                )
                            except Exception as exc:
                                resolved = False
                                logger.error(
                                    "[InsightsReport] durable attempt fence "
                                    "resolution raised error_type=%s",
                                    type(exc).__name__,
                                )
                            if not resolved:
                                logger.error(
                                    "[InsightsReport] durable attempt fence "
                                    "remains after cache publication"
                                )

                        if attempt_fenced and (
                            not publication_confirmed or not resolved
                        ):
                            compensation = _compensate_settled_attempt(
                                settled_entry_id,
                                user.id,
                            )
                            if (
                                compensation
                                is _SettledCompensationOutcome.UNRESOLVED
                            ):
                                _relinquish_settled_attempt(
                                    settled_entry_id,
                                    user.id,
                                    attempt_key,
                                    settled_result_digest,
                                )
                                return _billing_integrity_failure(
                                    retryable=True,
                                )
                            if compensation is _SettledCompensationOutcome.ERASED:
                                settled_entry_id = None
                                return _insights_personal_data_unavailable()

                            logger.warning(
                                "[InsightsReport] settled attempt was refunded "
                                "because durable reuse or fence release could "
                                "not be confirmed"
                            )
                            settled_entry_id = None
                            return _insights_deduplication_failure()
                        if not _final_insights_privacy_boundary_available(
                            service,
                            user.id,
                        ):
                            compensation = _compensate_settled_attempt(
                                settled_entry_id,
                                user.id,
                            )
                            if (
                                compensation
                                is _SettledCompensationOutcome.UNRESOLVED
                            ):
                                return _billing_integrity_failure(
                                    retryable=True,
                                )
                            settled_entry_id = None
                            return _insights_personal_data_unavailable()
                        settled_entry_id = None
                        return success_response, 200

                    if usage_unverifiable:
                        return jsonify({
                            'success': False,
                            'error': 'The AI provider returned unverifiable usage. No AI result was accepted.',
                            'error_code': 'PROVIDER_USAGE_UNVERIFIABLE',
                            'retryable': True,
                            'credits_charged': False,
                        }), 502

                    if report.get('_fallback'):
                        return jsonify({
                            'success': False,
                            'error': 'No usable AI result is currently available.',
                            'error_code': 'PROVIDER_UNAVAILABLE',
                            'retryable': True,
                            'credits_charged': False,
                        }), 503

        from_cache = bool(report.pop('_from_cache', False))

        if report.get('_fallback'):
            return jsonify({
                'success': False,
                'error': 'No usable AI result is currently available.',
                'error_code': 'PROVIDER_UNAVAILABLE',
                'retryable': True,
                'credits_charged': False,
            }), 503

        success_response = _insights_success_response(
            report,
            governance=governance_meta,
            ai_confidence=ai_confidence,
            usage_receipt=usage_receipt,
            from_cache=from_cache,
        )
        return _guard_insights_success(
            service,
            user.id,
            success_response,
        )

    except AIExecutionUncertain:
        # The executor owns native cleanup and durable uncertainty. Do not
        # reach either the fallback refund or the generic compensation path,
        # read expired ORM user state, or disclose arbitrary exception text.
        logger.warning('[InsightsReport] execution status unconfirmed')
        if publication_lease_heartbeat is not None:
            try:
                publication_lease_heartbeat.stop()
            except Exception:
                logger.error('[InsightsReport] pending execution lease cleanup unconfirmed')
            publication_lease_heartbeat = None
        return _insights_execution_unconfirmed()
    except InsightsContextUnavailableError as exc:
        logger.error(
            "[InsightsReport] request blocked before dispatch because "
            "canonical context is unavailable error_type=%s",
            type(exc.__cause__).__name__ if exc.__cause__ else type(exc).__name__,
        )
        return jsonify({
            'success': False,
            'error': (
                'Canonical venture context is temporarily unavailable. '
                'No AI request was sent.'
            ),
            'error_code': 'AI_CONTEXT_UNAVAILABLE',
            'retryable': True,
            'credits_charged': False,
        }), 503
    except Exception as exc:
        logger.error(
            "[InsightsReport] request failed error_type=%s",
            type(exc).__name__,
        )
        if publication_lease_heartbeat is not None:
            publication_lease_heartbeat.stop()
            publication_lease_heartbeat = None
        if settled_entry_id:
            compensation = _compensate_settled_attempt(
                settled_entry_id,
                user.id,
            )
            if compensation is _SettledCompensationOutcome.UNRESOLVED:
                if attempt_key and settled_result_digest:
                    _relinquish_settled_attempt(
                        settled_entry_id,
                        user.id,
                        attempt_key,
                        settled_result_digest,
                    )
                return _billing_integrity_failure(retryable=True)
            if compensation is _SettledCompensationOutcome.ERASED:
                settled_entry_id = None
                return _insights_personal_data_unavailable()
            settled_entry_id = None
        elif charge_entry_id:
            try:
                if not _refund_after_dispatch_failure(charge_entry_id, user.id):
                    return _billing_integrity_failure()
            except Exception as refund_exc:
                logger.error(
                    "[InsightsReport] reserved-charge refund failed error_type=%s",
                    type(refund_exc).__name__,
                )
                return _billing_integrity_failure()
        return jsonify({
            'success': False,
            'error': 'Unable to generate AI insights',
        }), 500


# ---------------------------------------------------------------------------
# Phase Completion Summary
# ---------------------------------------------------------------------------

@ai_bp.route('/phase-summary', methods=['POST'])
def get_phase_summary():
    """
    Generate a brief rule-based summary for a single completed assessment phase.
    Called immediately after the user finishes a phase.

    Request body:
        { "phase_id": "self_discovery" }

    Returns:
        {
          success: true,
          summary: { phase_id, score, headline, summary, key_findings, next_focus }
        }
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    data = request.get_json() or {}
    phase_id = (data.get('phase_id') or '').strip()
    if not phase_id:
        return jsonify({'success': False, 'error': 'phase_id is required'}), 400

    assessment = Assessment.query.filter_by(
        user_id=user.id, phase_id=phase_id
    ).first()
    if not assessment:
        return jsonify({
            'success': False,
            'error': f'No assessment found for phase: {phase_id}',
        }), 404

    responses = AssessmentResponse.query.filter_by(
        assessment_id=assessment.id
    ).all()

    service = PhaseSummaryService()
    summary = service.generate_summary(phase_id, assessment.phase_name, responses, user_id=user.id)

    return jsonify({'success': True, 'summary': summary}), 200


# ---------------------------------------------------------------------------
# GET /api/ai/context  — S7-1: Structured AI input contract inspection endpoint
# ---------------------------------------------------------------------------
@ai_bp.route('/context', methods=['GET'])
def get_ai_context():
    """
    S7-1: Returns the canonical context that will be injected into all AI
    generation for this user. Useful for debugging and transparency.

    Returns:
      { venture_context: {...}, context_prompt: str (first 500 chars preview) }
    """
    from src.utils.auth import verify_session_token
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    try:
        read_block = _lock_ai_data_access(user.id)
    except Exception as exc:
        db.session.rollback()
        logger.error(
            "[AIContext] consent boundary failed error_type=%s",
            type(exc).__name__,
        )
        return jsonify({
            'success': False,
            'error': 'AI context is temporarily unavailable.',
            'error_code': 'AI_CONSENT_STATE_UNAVAILABLE',
            'retryable': True,
        }), 503
    if read_block == 'ACCOUNT_UNAVAILABLE':
        return jsonify({
            'success': False,
            'error': 'The account is no longer available.',
            'error_code': read_block,
        }), 401
    if read_block:
        return jsonify({
            'success': False,
            'error': 'SENSITIVE_DATA consent is required to read founder AI context',
            'consent_required': [CATEGORY_SENSITIVE],
        }), 403

    from src.services.ai_context_builder import ai_context_builder
    ctx = ai_context_builder.build_venture_context(user.id)
    prompt_preview = ai_context_builder.format_context_for_prompt(ctx)

    return jsonify({
        'venture_context': ctx,
        # Return full prompt for developer debugging; first 500 chars for API consumers
        'context_prompt_preview': prompt_preview[:500],
        'context_prompt_full': prompt_preview,
        'governance': ctx.get('governance', {}),
    }), 200


# ---------------------------------------------------------------------------
# M1-2: Agentic Build Mode (#227, #243, #244, [FEAT-AI-05])
# ---------------------------------------------------------------------------

def _agentic_build_approval_serializer():
    return URLSafeTimedSerializer(
        current_app.config['SECRET_KEY'],
        salt='changepreneurship-agentic-build-approval-v1',
    )


_AGENTIC_BUILD_USER_LOCKS: dict[int, Lock] = {}
_AGENTIC_BUILD_USER_LOCKS_GUARD = Lock()


class _LocalGenerationLock:
    """In-process per-user lock adapter when REDIS_URL is unconfigured."""

    def __init__(self, lock: Lock):
        self._lock = lock

    def acquire(self, blocking: bool = True) -> bool:
        return self._lock.acquire(blocking=blocking)

    def extend(self, _additional_time, *, replace_ttl: bool = False) -> bool:
        del replace_ttl
        return True

    def release(self) -> None:
        self._lock.release()


class _AgenticBuildLockProxy:
    """Adapter allowing `_insights_generation_boundary` to serialize builds cleanly."""

    GENERATION_LOCK_TTL = INSIGHTS_REPORT_GENERATION_LOCK_TTL

    def __init__(self):
        redis_url = os.getenv('REDIS_URL', '')
        self._redis = get_redis_client() if redis_url else None
        if not redis_url:
            self.generation_lock = self._acquire_local_lock
        else:
            self.generation_lock = self._acquire_redis_lock

    def _acquire_local_lock(self, user_id: int, _attempt_key: str):
        uid = int(user_id)
        with _AGENTIC_BUILD_USER_LOCKS_GUARD:
            user_lock = _AGENTIC_BUILD_USER_LOCKS.get(uid)
            if user_lock is None:
                user_lock = Lock()
                _AGENTIC_BUILD_USER_LOCKS[uid] = user_lock
        return _LocalGenerationLock(user_lock)

    def _acquire_redis_lock(self, user_id: int, attempt_key: str):
        if not self._redis:
            return None
        digest = hashlib.sha256(str(attempt_key).encode('utf-8')).hexdigest()
        return self._redis.lock(
            f'agentic_build:generation:{int(user_id)}:{digest}',
            timeout=self.GENERATION_LOCK_TTL,
            blocking_timeout=self.GENERATION_LOCK_TTL,
            thread_local=False,
        )


def _agentic_build_cost_quote(
    user_id: int,
    attempt_key: str,
    orchestrator: AgenticBuildOrchestrator,
    usage_quote: dict,
    params: dict,
    venture_id: int | None,
    *,
    issue_approval: bool = True,
) -> dict:
    markup_multiplier = credit_service.markup_multiplier_for_user(user_id)
    credits = credit_service.estimate_credits(
        usage_quote['actual_cost_eur'],
        user_id=user_id,
        markup_multiplier=markup_multiplier,
    )
    billed_price_eur = credits * exact_amount(CREDIT_VALUE_EUR)
    cap_svc = SpendingCapService()
    cap_check = (
        cap_svc.check_per_action_cap(
            user_id=user_id,
            venture_id=venture_id,
            billed_price=billed_price_eur,
        )
        if venture_id is not None
        else {'allowed': True, 'requires_approval': False, 'cap': None}
    )
    if not cap_check.get('cap') and cap_check.get('allowed', True):
        cap_check = cap_svc.check_per_action_cap(
            user_id=user_id,
            venture_id=None,
            billed_price=billed_price_eur,
        )
    cap = cap_check.get('cap') or {}
    cap_currency = cap.get('currency', 'EUR')
    cap_is_supported = cap_currency == 'EUR'
    cap_can_be_approved = bool(cap_check.get('requires_approval'))
    cap_blocked = bool(
        not cap_is_supported
        or cap_check.get('reason') == 'Stored per-action cap is invalid.'
        or (not cap_check.get('allowed') and not cap_can_be_approved)
    )
    balance = credit_service.get_balance(user_id)
    monthly_cap = balance.get('monthly_cap')
    numeric_balance = exact_amount(balance.get('balance', 0))
    monthly_spend = exact_amount(balance.get('monthly_spend', 0))
    monthly_remaining = (
        max(0, exact_amount(monthly_cap) - monthly_spend)
        if monthly_cap is not None
        else None
    )
    balance_sufficient = numeric_balance >= credits
    monthly_sufficient = (
        monthly_remaining is None or monthly_remaining >= credits
    )
    payload = {
        'version': 1,
        'approval_id': str(uuid4()) if issue_approval else None,
        'user_id': user_id,
        'attempt_key': attempt_key,
        'pillars': list(params['pillars']),
        'max_steps': params['max_steps'],
        'provider': 'groq',
        'model': orchestrator.groq_model,
        'input_tokens': usage_quote['input_tokens'],
        'output_tokens': usage_quote['output_tokens'],
        'actual_cost_eur': public_amount(usage_quote['actual_cost_eur']),
        'billed_credits': public_amount(credits),
        'markup_multiplier': markup_multiplier,
        'per_action_cap_id': cap.get('id'),
        'per_action_cap_amount': cap.get('amount'),
        'per_action_cap_currency': cap_currency,
        'per_action_cap_requires_approval': cap_can_be_approved,
    }
    approval_token = (
        _agentic_build_approval_serializer().dumps(payload)
        if issue_approval
        else None
    )
    return {
        'approval_token': approval_token,
        'expires_in_seconds': INSIGHTS_QUOTE_MAX_AGE_SECONDS,
        'currency': 'EUR',
        'max_billed_credits': public_amount(credits),
        'markup_multiplier': markup_multiplier,
        'max_billed_price_eur': public_amount(billed_price_eur),
        'max_actual_cost_eur': public_amount(usage_quote['actual_cost_eur']),
        'input_token_bound': usage_quote['input_tokens'],
        'output_token_bound': usage_quote['output_tokens'],
        'step_quotes': usage_quote.get('step_quotes', []),
        'credit_balance': balance.get('balance'),
        'monthly_cap': monthly_cap,
        'monthly_spend': balance.get('monthly_spend'),
        'monthly_cap_remaining': public_amount(monthly_remaining),
        'sufficient_credits': balance_sufficient,
        'within_monthly_cap': monthly_sufficient,
        'per_action_cap': cap if cap else None,
        'per_action_cap_exceeded': not cap_check.get('allowed', False),
        'requires_per_action_cap_approval': cap_can_be_approved,
        'blocked_by_per_action_cap': cap_blocked,
        'deterministic_fallback_available': True,
    }


def _validate_agentic_build_approval(
    approval_token: str | None,
    *,
    user_id: int,
    attempt_key: str,
    orchestrator: AgenticBuildOrchestrator,
    usage_quote: dict,
    cost_quote: dict,
    params: dict,
) -> tuple[str | None, str | None]:
    """Return ``(approval_id, error_code)``."""
    if not isinstance(approval_token, str) or not approval_token:
        return None, 'AI_USAGE_APPROVAL_REQUIRED'
    try:
        approved = _agentic_build_approval_serializer().loads(
            approval_token,
            max_age=INSIGHTS_QUOTE_MAX_AGE_SECONDS,
        )
    except BadSignature:
        return None, 'AI_USAGE_APPROVAL_REQUIRED'
    if not isinstance(approved, dict):
        return None, 'AI_USAGE_APPROVAL_REQUIRED'
    approval_id = approved.get('approval_id')
    if not isinstance(approval_id, str) or not approval_id:
        return None, 'AI_USAGE_APPROVAL_REQUIRED'
    if approved.get('user_id') == user_id and orchestrator.is_approval_consumed(user_id, approval_id):
        return None, 'AI_APPROVAL_ALREADY_USED'
    expected = {
        'version': 1,
        'approval_id': approval_id,
        'user_id': user_id,
        'attempt_key': attempt_key,
        'pillars': list(params['pillars']),
        'max_steps': params['max_steps'],
        'provider': 'groq',
        'model': orchestrator.groq_model,
        'input_tokens': usage_quote['input_tokens'],
        'output_tokens': usage_quote['output_tokens'],
        'actual_cost_eur': public_amount(usage_quote['actual_cost_eur']),
        'billed_credits': cost_quote['max_billed_credits'],
        'markup_multiplier': cost_quote['markup_multiplier'],
        'per_action_cap_id': (
            cost_quote['per_action_cap'].get('id')
            if cost_quote['per_action_cap']
            else None
        ),
        'per_action_cap_amount': (
            cost_quote['per_action_cap'].get('amount')
            if cost_quote['per_action_cap']
            else None
        ),
        'per_action_cap_currency': (
            cost_quote['per_action_cap'].get('currency', 'EUR')
            if cost_quote['per_action_cap']
            else 'EUR'
        ),
        'per_action_cap_requires_approval': (
            cost_quote['requires_per_action_cap_approval']
        ),
    }
    if approved != expected:
        return None, 'AI_USAGE_APPROVAL_REQUIRED'
    return approval_id, None


@ai_bp.route('/agentic-build', methods=['POST'])
@limiter.limit('15 per hour', key_func=authenticated_user_or_ip)
def run_agentic_build():
    """Synthesize up to 5 editable launch pillars + deterministic reality checks."""
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    raw_body = request.get_data(cache=True)
    if not raw_body:
        data = {}
    elif not request.is_json:
        return jsonify({'success': False, 'error': 'Content-Type must be application/json'}), 415
    else:
        try:
            data = request.get_json(silent=False)
        except BadRequest:
            return jsonify({'success': False, 'error': 'Request body contains invalid JSON'}), 400

    if not isinstance(data, dict):
        return jsonify({'success': False, 'error': 'Request body must be a JSON object'}), 400

    orchestrator = AgenticBuildOrchestrator()

    # Zero-credit section edit / draft acceptance inside an existing build job
    if data.get('action') == 'update_pillar':
        try:
            read_block = _lock_ai_data_access(user.id, require_ai_processing=False)
        except Exception as exc:
            db.session.rollback()
            logger.error('[AgenticBuild] consent check failed error_type=%s', type(exc).__name__)
            return jsonify({
                'success': False,
                'error': 'Agentic build is temporarily unavailable.',
                'error_code': 'AI_CONSENT_STATE_UNAVAILABLE',
            }), 503
        if read_block == 'ACCOUNT_UNAVAILABLE':
            return jsonify({'success': False, 'error': 'The account is no longer available.', 'error_code': read_block}), 401
        if read_block:
            return jsonify({
                'success': False,
                'error': f'{CATEGORY_SENSITIVE} consent is required to update venture drafts',
                'error_code': read_block,
                'consent_required': [CATEGORY_SENSITIVE],
            }), 403
        try:
            updated_job = orchestrator.update_pillar_draft(
                user.id,
                raw_job_id=data.get('job_id', ''),
                pillar_id=data.get('pillar_id', ''),
                sections=data.get('sections'),
                summary=data.get('summary'),
                accepted=data.get('accepted'),
            )
            return jsonify({'success': True, 'job': updated_job, 'credits_charged': False}), 200
        except ValueError as exc:
            db.session.rollback()
            msg = public_error_message(exc, AGENTIC_BUILD_VALIDATION_ERRORS, 'Invalid pillar update request')
            code = 404 if 'not found' in msg.lower() else 400
            return jsonify({'success': False, 'error': msg, 'error_code': 'INVALID_AGENTIC_BUILD_REQUEST'}), code
        except Exception as exc:
            db.session.rollback()
            logger.error('[AgenticBuild] pillar update failed error_type=%s', type(exc).__name__)
            return jsonify({'success': False, 'error': 'Unable to update pillar draft'}), 500

    try:
        params = orchestrator.validate_build_request(data)
    except ValueError as exc:
        return jsonify({
            'success': False,
            'error': public_error_message(exc, AGENTIC_BUILD_VALIDATION_ERRORS, 'Invalid agentic build parameters'),
            'error_code': 'INVALID_AGENTIC_BUILD_REQUEST',
            'credits_charged': False,
        }), 400

    require_ai = params['mode'] == 'ai_synthesis'
    try:
        read_block = _lock_ai_data_access(user.id, require_ai_processing=require_ai)
    except Exception as exc:
        db.session.rollback()
        logger.error('[AgenticBuild] consent check failed error_type=%s', type(exc).__name__)
        return jsonify({
            'success': False,
            'error': 'Agentic build is temporarily unavailable.',
            'error_code': 'AI_CONSENT_STATE_UNAVAILABLE',
            'retryable': True,
            'credits_charged': False,
        }), 503
    if read_block == 'ACCOUNT_UNAVAILABLE':
        return jsonify({
            'success': False,
            'error': 'The account is no longer available.',
            'error_code': read_block,
            'credits_charged': False,
        }), 401
    if read_block:
        category = CATEGORY_SENSITIVE if read_block == 'SENSITIVE_DATA_CONSENT_REQUIRED' else CATEGORY_AI_PROCESSING
        return jsonify({
            'success': False,
            'error': f'{category} consent is required before running Agentic Build Mode',
            'error_code': read_block,
            'consent_required': [category],
            'deterministic_fallback_available': True,
            'credits_charged': False,
        }), 403

    # 0-credit deterministic template fallback
    if params['mode'] == 'deterministic_template':
        try:
            job = orchestrator.execute_deterministic_build(user.id, params)
            return jsonify({'success': True, 'job': job, 'credits_charged': False}), 200
        except Exception as exc:
            db.session.rollback()
            logger.error('[AgenticBuild] deterministic fallback failed error_type=%s', type(exc).__name__)
            return jsonify({
                'success': False,
                'error': 'Unable to generate deterministic launch package.',
                'credits_charged': False,
            }), 500

    # AI synthesis path: input guardrails + provider/pricing checks + 2.5x quote/approval + bounded run
    input_ok, input_flags = orchestrator.check_input_guardrails(user.id, params)
    if not input_ok:
        return jsonify({
            'success': False,
            'error': 'Agentic build request was blocked by AI safety guardrails.',
            'error_code': 'AI_INPUT_GUARDRAIL_BLOCKED',
            'guardrail_flags': input_flags,
            'deterministic_fallback_available': True,
            'credits_charged': False,
        }), 422

    if not bool(orchestrator.groq_key) or is_capability_stopped(AI_PROVIDER):
        return jsonify({
            'success': False,
            'error': 'AI provider is unavailable. Use the 0-credit deterministic template fallback.',
            'error_code': 'PROVIDER_UNAVAILABLE',
            'deterministic_fallback_available': True,
            'retryable': True,
            'credits_charged': False,
        }), 503

    if not token_pricing_configured():
        return jsonify({
            'success': False,
            'error': 'Token pricing must be configured before live provider usage is enabled.',
            'error_code': 'TOKEN_PRICING_UNCONFIGURED',
            'deterministic_fallback_available': True,
            'credits_charged': False,
        }), 503

    try:
        plan = orchestrator.build_synthesis_plan(user.id, params, include_ai_context=True)
        usage_quote = orchestrator.compute_usage_quote(plan)
        cost_quote = _agentic_build_cost_quote(
            user.id,
            plan['attempt_key'],
            orchestrator,
            usage_quote,
            params,
            plan['venture_id'],
            issue_approval=False,
        )
        if cost_quote['blocked_by_per_action_cap']:
            return jsonify({
                'success': False,
                'approval_required': False,
                'error': 'The configured per-action spending cap blocks this build package.',
                'error_code': 'PER_ACTION_SPENDING_CAP_BLOCKED',
                'quote': {k: v for k, v in cost_quote.items() if k != 'approval_token'},
                'deterministic_fallback_available': True,
                'credits_charged': False,
            }), 403

        if params['approved'] is not True:
            signed_quote = _agentic_build_cost_quote(
                user.id,
                plan['attempt_key'],
                orchestrator,
                usage_quote,
                params,
                plan['venture_id'],
                issue_approval=True,
            )
            return jsonify({
                'success': False,
                'approval_required': True,
                'error': 'Review and approve the 2.5x estimated usage cap or choose the 0-credit deterministic fallback.',
                'error_code': 'AI_USAGE_APPROVAL_REQUIRED',
                'quote': signed_quote,
                'deterministic_fallback_available': True,
                'credits_charged': False,
            }), 428

        approval_id, approval_err = _validate_agentic_build_approval(
            params['approval_token'],
            user_id=user.id,
            attempt_key=plan['attempt_key'],
            orchestrator=orchestrator,
            usage_quote=usage_quote,
            cost_quote=cost_quote,
            params=params,
        )
        if approval_err == 'AI_APPROVAL_ALREADY_USED':
            return _insights_approval_rejected('AI_APPROVAL_ALREADY_USED')
        if approval_err is not None or not approval_id:
            signed_quote = _agentic_build_cost_quote(
                user.id,
                plan['attempt_key'],
                orchestrator,
                usage_quote,
                params,
                plan['venture_id'],
                issue_approval=True,
            )
            return jsonify({
                'success': False,
                'approval_required': True,
                'error': 'Approval token is missing, expired, or stale. Review the updated estimate.',
                'error_code': 'AI_USAGE_APPROVAL_REQUIRED',
                'quote': signed_quote,
                'deterministic_fallback_available': True,
                'credits_charged': False,
            }), 428

        lock_proxy = _AgenticBuildLockProxy()
        with _insights_generation_boundary(lock_proxy, user.id, plan['attempt_key']) as renew_boundary:
            if not callable(renew_boundary):
                return jsonify({
                    'success': False,
                    'error': 'AI request deduplication is temporarily unavailable.',
                    'error_code': 'AI_DEDUPLICATION_UNAVAILABLE',
                    'retryable': True,
                    'credits_charged': False,
                }), 503
            if orchestrator.is_approval_consumed(user.id, approval_id):
                return _insights_approval_rejected('AI_APPROVAL_ALREADY_USED')
            payload, code = orchestrator.execute_metered_build(
                user.id,
                params,
                plan,
                usage_quote,
                cost_quote,
                approval_id,
            )
            return jsonify(payload), code
    except Exception as exc:
        db.session.rollback()
        logger.error('[AgenticBuild] build execution failed error_type=%s', type(exc).__name__)
        return jsonify({
            'success': False,
            'error': 'Unable to complete Agentic Build synthesis.',
            'error_code': 'AGENTIC_BUILD_FAILED',
        }), 500


@ai_bp.route('/agentic-build/<job_id>', methods=['GET'])
def get_agentic_build_job(job_id):
    """Poll durable Agentic Build job state & editable DRAFT pillars across workers."""
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        read_block = _lock_ai_data_access(user.id, require_ai_processing=False)
    except Exception as exc:
        db.session.rollback()
        logger.error('[AgenticBuild] poll consent check failed error_type=%s', type(exc).__name__)
        return jsonify({
            'success': False,
            'error': 'Agentic build status is temporarily unavailable.',
            'error_code': 'AI_CONSENT_STATE_UNAVAILABLE',
        }), 503
    if read_block == 'ACCOUNT_UNAVAILABLE':
        return jsonify({'success': False, 'error': 'The account is no longer available.', 'error_code': read_block}), 401
    if read_block:
        return jsonify({
            'success': False,
            'error': f'{CATEGORY_SENSITIVE} consent is required to read venture drafts',
            'error_code': read_block,
            'consent_required': [CATEGORY_SENSITIVE],
        }), 403

    job = AgenticBuildOrchestrator().get_job(user.id, job_id)
    if job is None:
        return jsonify({'success': False, 'error': 'Agentic build job not found', 'error_code': 'JOB_NOT_FOUND'}), 404
    return jsonify({'success': True, 'job': job}), 200


@ai_bp.route('/agentic-build/<job_id>/rollback', methods=['POST'])
def rollback_agentic_build_job(job_id):
    """Roll back an Agentic Build job cleanly to its pre-build PostgreSQL snapshot."""
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        read_block = _lock_ai_data_access(user.id, require_ai_processing=False)
    except Exception as exc:
        db.session.rollback()
        logger.error('[AgenticBuild] rollback consent check failed error_type=%s', type(exc).__name__)
        return jsonify({
            'success': False,
            'error': 'Agentic build rollback is temporarily unavailable.',
            'error_code': 'AI_CONSENT_STATE_UNAVAILABLE',
        }), 503
    if read_block == 'ACCOUNT_UNAVAILABLE':
        return jsonify({'success': False, 'error': 'The account is no longer available.', 'error_code': read_block}), 401
    if read_block:
        return jsonify({
            'success': False,
            'error': f'{CATEGORY_SENSITIVE} consent is required to manage venture drafts',
            'error_code': read_block,
            'consent_required': [CATEGORY_SENSITIVE],
        }), 403

    try:
        job = AgenticBuildOrchestrator().rollback_job(user.id, job_id)
    except Exception as exc:
        db.session.rollback()
        logger.error('[AgenticBuild] rollback failed error_type=%s', type(exc).__name__)
        return jsonify({'success': False, 'error': 'Unable to roll back agentic build job'}), 500

    if job is None:
        return jsonify({'success': False, 'error': 'Agentic build job not found', 'error_code': 'JOB_NOT_FOUND'}), 404
    return jsonify({'success': True, 'job': job}), 200
