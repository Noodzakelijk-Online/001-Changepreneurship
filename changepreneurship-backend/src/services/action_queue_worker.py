"""Redis-backed worker for approved live :class:`UserAction` work.

The queue deliberately contains only action identifiers.  Database state is
the source of truth: duplicate messages are harmless once an action reaches a
terminal state, and retried work retains ``EXECUTING`` until it succeeds or
hits the bounded attempt cap.

Run the built-in adapter in a separate process with::

    python -m src.services.action_queue_worker --once

Production integrations may instead call ``run_forever`` with their own
handler.  Handlers receive a stable ``idempotency_key`` and must pass it to
the external provider when that provider supports idempotency.
"""
from __future__ import annotations

import argparse
import json
import logging
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from sqlalchemy import inspect as sqlalchemy_inspect

from src.utils.operator_safety_stop import (
    EXTERNAL_ACTIONS,
    OperatorSafetyStopActive,
    is_capability_stopped,
)

logger = logging.getLogger(__name__)

QUEUE_KEY = 'changepreneurship:action_queue'
PROCESSING_KEY = 'changepreneurship:action_processing'
WORKER_LOCK_KEY = 'changepreneurship:action_worker_lock'
WORKER_HEARTBEAT_KEY = 'changepreneurship:action_worker_heartbeat'
RETRY_KEY_PREFIX = 'changepreneurship:action_retry:'
MAX_RETRIES = 3  # Historical name; this is the maximum total attempts.
BACKOFF_SECONDS = [60, 120, 240]
# ponytail: global worker lock; replace with per-claim leases if parallel throughput matters.
WORKER_LOCK_TTL_SECONDS = 300
ACTION_EXECUTION_FAILED = 'ACTION_EXECUTION_FAILED'
ACTION_NOT_RETRYABLE = 'ACTION_NOT_RETRYABLE'
ACTION_DELIVERY_REVIEW_REQUIRED = 'ACTION_DELIVERY_REVIEW_REQUIRED'
ACTION_TYPE_NOT_EXECUTABLE = 'ACTION_TYPE_NOT_EXECUTABLE'
POLICY_FAILURE_CODES = {
    'operator_safety_stop': 'ACTION_OPERATOR_STOPPED',
    'stale_action': 'ACTION_STALE',
    'no_live_executor': 'ACTION_EXECUTOR_UNAVAILABLE',
    'missing_connection': 'ACTION_CONNECTION_REQUIRED',
    'missing_account_connection_consent': 'ACTION_ACCOUNT_CONNECTION_CONSENT_REQUIRED',
    'missing_outreach_consent': 'ACTION_OUTREACH_CONSENT_REQUIRED',
    'insufficient_permission': 'ACTION_CONNECTION_PERMISSION_REQUIRED',
    'token_expired': 'ACTION_CONNECTION_REAUTHENTICATION_REQUIRED',
}
NON_RETRYABLE_ERROR_CODES = {
    ACTION_NOT_RETRYABLE,
    ACTION_DELIVERY_REVIEW_REQUIRED,
    ACTION_TYPE_NOT_EXECUTABLE,
    *POLICY_FAILURE_CODES.values(),
}

ActionHandler = Callable[..., dict[str, Any]]
ActionLoader = Callable[[int], Any]
ActionClaimer = Callable[[int, int, str, str], Any]
ActionClaimVerifier = Callable[[int, int, str], Any]
ActionReconciler = Callable[[Any], Optional[dict[str, Any]]]
PendingActionLoader = Callable[[], list[int]]
RetryActionLoader = Callable[[], list[Any]]
Persistence = Callable[[], None]


class QueuePayload(dict):
    """Decoded queue payload retaining its exact Redis representation for ACKs."""

    def __init__(self, payload: dict[str, Any], raw: Any):
        super().__init__(payload)
        self.raw = raw


class NonRetryableActionError(Exception):
    """Raised by a handler when retrying cannot change the outcome."""

    def __init__(self, error_code: str = ACTION_NOT_RETRYABLE):
        self.error_code = (
            error_code
            if error_code in NON_RETRYABLE_ERROR_CODES
            else ACTION_NOT_RETRYABLE
        )
        super().__init__(self.error_code)


class ActionQueueWorker:
    """Queue mechanics plus one-at-a-time, bounded action execution.

    The worker intentionally receives database and handler dependencies as
    callables.  That keeps the queue logic testable and prevents a queue
    message from selecting an executor or bypassing approval policy.

    Database-backed callers must provide an atomic ``claim_action``. The local
    transition fallback exists only for unmapped, in-memory test doubles.
    """

    def __init__(self, redis_client=None):
        self._redis = redis_client
        self._worker_token = uuid.uuid4().hex
        self._lease_lost = threading.Event()
        self._heartbeat_stop = threading.Event()
        self._heartbeat: Optional[threading.Thread] = None
        self._lock_held = False

    def enqueue(self, action_id: int) -> bool:
        """Push an action onto the queue for its first (and only) attempt."""
        if not self._redis:
            logger.warning("ActionQueueWorker: Redis not connected, skipping enqueue")
            return False
        try:
            payload = json.dumps({'action_id': action_id, 'attempt': 1})
            # LPUSH + BRPOPLPUSH is FIFO while retaining an atomic processing claim.
            self._redis.lpush(QUEUE_KEY, payload)
            logger.info("ActionQueueWorker: enqueued action_id=%s", action_id)
            return True
        except Exception as exc:
            logger.error(
                "ActionQueueWorker enqueue failed error_code=QUEUE_ENQUEUE_FAILED "
                "(error_type=%s)",
                type(exc).__name__,
            )
            return False

    def ensure_enqueued(self, action_id: int) -> bool:
        """Ensure one logical first-attempt notice exists for ``action_id``."""
        if not self._redis:
            logger.warning("ActionQueueWorker: Redis not connected, skipping enqueue")
            return False
        payload = json.dumps({'action_id': action_id, 'attempt': 1})
        try:
            result = int(self._redis.eval(
                """
                if redis.call('zscore', KEYS[3], ARGV[1]) then
                    return 1
                end
                for _, key in ipairs({KEYS[1], KEYS[2]}) do
                    for _, item in ipairs(redis.call('lrange', key, 0, -1)) do
                        if item == ARGV[1] then
                            return 1
                        end
                    end
                end
                redis.call('lpush', KEYS[1], ARGV[1])
                return 2
                """,
                3,
                QUEUE_KEY,
                PROCESSING_KEY,
                f'{RETRY_KEY_PREFIX}scheduled',
                payload,
            ))
            if result == 2:
                logger.info("ActionQueueWorker: enqueued action_id=%s", action_id)
            return result in {1, 2}
        except Exception as exc:
            logger.error(
                "ActionQueueWorker atomic enqueue failed "
                "error_code=QUEUE_ENQUEUE_FAILED (error_type=%s)",
                type(exc).__name__,
            )
            return False

    def dequeue(self, timeout: int = 5) -> Optional[dict[str, int]]:
        """Claim one job into the processing queue, returning its JSON payload."""
        if not self._redis:
            return None
        try:
            timeout = min(max(int(timeout), 1), 5)
            data = self._redis.brpoplpush(QUEUE_KEY, PROCESSING_KEY, timeout=timeout)
            if data:
                raw = data
                try:
                    serialized = data.decode('utf-8') if isinstance(data, bytes) else data
                    payload = json.loads(serialized)
                    if not isinstance(payload, dict):
                        raise ValueError('queue payload must be an object')
                except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError):
                    logger.warning('ActionQueueWorker: claimed malformed queue payload')
                    return QueuePayload({}, raw)
                return QueuePayload(payload, raw)
        except Exception as exc:
            logger.error(
                "ActionQueueWorker dequeue failed error_code=QUEUE_DEQUEUE_FAILED "
                "(error_type=%s)",
                type(exc).__name__,
            )
        return None

    def acknowledge(self, payload: dict[str, int]) -> bool:
        """Remove a completed claim only after its durable outcome is recorded."""
        if not self._redis:
            return False
        raw = getattr(payload, 'raw', json.dumps(payload))
        return self._acknowledge_raw(raw)

    def _acknowledge_raw(self, raw: Any) -> bool:
        """Remove one exact processing-list entry, including malformed claims."""
        try:
            return bool(self._redis.lrem(PROCESSING_KEY, 1, raw))
        except Exception as exc:
            logger.error(
                'ActionQueueWorker acknowledgement failed '
                'error_code=QUEUE_ACKNOWLEDGEMENT_FAILED (error_type=%s)',
                type(exc).__name__,
            )
            return False

    def recover_inflight(
        self,
        *,
        load_action: ActionLoader,
        persist: Persistence,
        rollback: Optional[Persistence] = None,
        reconcile_action: Optional[ActionReconciler] = None,
        allow_implicit_precontact_recovery: bool = False,
    ) -> int:
        """Recover dead-worker claims from durable action and receipt state."""
        if not self._redis:
            return 0
        recovered = 0
        try:
            payloads = self._redis.lrange(PROCESSING_KEY, 0, -1)
        except Exception as exc:
            logger.error(
                'ActionQueueWorker could not inspect inflight work '
                'error_code=QUEUE_INSPECTION_FAILED (error_type=%s)',
                type(exc).__name__,
            )
            return 0

        # BRPOPLPUSH stores the newest claim on the left. Recover right-to-left
        # so LPUSH restores the original FIFO order.
        for raw in reversed(payloads):
            try:
                payload = json.loads(raw)
                if not isinstance(payload, dict):
                    raise ValueError('queue payload must be an object')
                action_id = int(payload['action_id'])
                attempt = int(payload['attempt'])
                if action_id < 1 or not 1 <= attempt <= MAX_RETRIES:
                    raise ValueError('out-of-range queue payload')
            except (
                UnicodeDecodeError,
                json.JSONDecodeError,
                KeyError,
                TypeError,
                ValueError,
                OverflowError,
            ) as exc:
                logger.warning(
                    'ActionQueueWorker discarded malformed inflight payload '
                    'error_code=QUEUE_PAYLOAD_INVALID (error_type=%s)',
                    type(exc).__name__,
                )
                recovered += int(self._acknowledge_raw(raw))
                continue

            try:
                action = load_action(action_id)
                if action is None:
                    logger.warning('ActionQueueWorker discarded claim for missing action_id=%s', action_id)
                    recovered += int(self._acknowledge_raw(raw))
                    continue
                status = getattr(action, 'approval_status', None)
                if status in {
                    'EXECUTED', 'OUTCOME_RECORDED', 'FAILED', 'CANCELLED',
                    'STALE', 'EXPIRED', 'REJECTED',
                }:
                    recovered += int(self.acknowledge(QueuePayload(payload, raw)))
                    continue
                if status == 'APPROVED':
                    if getattr(action, 'queued_at', None) is None:
                        # Approval is inert. Drop stale or forged Redis work
                        # that has no durable explicit-Execute marker.
                        recovered += int(
                            self.acknowledge(QueuePayload(payload, raw))
                        )
                        continue
                    # No executor claim was durably recorded, so no provider
                    # call was authorized. Restore attempt one and let the
                    # atomic database claimer arbitrate cancellation.
                    moved = self._move_processing_to_queue(
                        raw,
                        {'action_id': action_id, 'attempt': 1},
                    )
                    recovered += int(bool(moved))
                    continue
                if status != 'EXECUTING':
                    logger.error('ActionQueueWorker cannot recover action_id=%s state=%s', action_id, status)
                    continue
                if getattr(action, 'queued_at', None) is None:
                    recovered += int(
                        self.acknowledge(QueuePayload(payload, raw))
                    )
                    continue

                reconciled = (
                    reconcile_action(action)
                    if reconcile_action is not None
                    else None
                )
                reconciliation = self._apply_reconciled_result(
                    action,
                    attempt,
                    reconciled,
                    recovered=True,
                )
                if reconciliation in {'executed', 'failed'}:
                    if not self._persist(persist, rollback):
                        continue
                    self._discard_scheduled_retry_notices(action_id)
                    recovered += int(self._acknowledge_raw(raw))
                    continue
                if reconciliation == 'invalid':
                    logger.error(
                        'ActionQueueWorker could not apply durable reconciliation '
                        'action_id=%s attempt=%s',
                        action_id,
                        attempt,
                    )
                    continue
                if reconciliation == 'pre_contact':
                    if not self._schedule_same_attempt_retry(
                        action,
                        attempt,
                        persist=persist,
                        rollback=rollback,
                        reason='Provider contact did not begin',
                        reconciled=reconciled,
                        recovered=True,
                        due_at=time.time(),
                    ):
                        continue
                    recovered += int(self._acknowledge_raw(raw))
                    continue

                scheduled = self._latest_retry_schedule(action)
                if scheduled is not None:
                    next_attempt, due_at = scheduled
                    if not self._schedule_retry_at(
                        action_id,
                        next_attempt,
                        due_at,
                        ignore_processing=True,
                    ):
                        logger.error(
                            'ActionQueueWorker preserved inflight claim after retry scheduling failure '
                            'action_id=%s attempt=%s',
                            action_id,
                            next_attempt,
                        )
                        continue
                    recovered += int(self._acknowledge_raw(raw))
                    continue

                if (
                    reconcile_action is not None
                    and not allow_implicit_precontact_recovery
                ):
                    if not self._reconcile_final_recovery(
                        action,
                        attempt,
                        lambda _action: None,
                    ):
                        continue
                    if not self._persist(persist, rollback):
                        continue
                    self._discard_scheduled_retry_notices(action_id)
                    recovered += int(self._acknowledge_raw(raw))
                    continue

                if attempt < MAX_RETRIES:
                    next_attempt = attempt + 1
                    due_at = self._retry_due_at(next_attempt)
                    self._append_audit(action, 'RETRY_SCHEDULED', {
                        'attempt': next_attempt,
                        'due_at': due_at,
                        'reason': 'Worker stopped before completing its claim',
                        'recovered': True,
                    })
                    if not self._persist(persist, rollback):
                        logger.error(
                            'ActionQueueWorker preserved inflight claim after retry audit failure '
                            'action_id=%s attempt=%s',
                            action_id,
                            attempt,
                        )
                        continue
                    if not self._schedule_retry_at(
                        action_id,
                        next_attempt,
                        due_at,
                        ignore_processing=True,
                    ):
                        logger.error(
                            'ActionQueueWorker preserved inflight claim after retry scheduling failure '
                            'action_id=%s attempt=%s',
                            action_id,
                            next_attempt,
                        )
                        continue
                    recovered += int(self._acknowledge_raw(raw))
                    continue

                if not self._reconcile_final_recovery(
                    action,
                    attempt,
                    lambda _action: None,
                ):
                    logger.error(
                        'ActionQueueWorker cannot reconcile final recovery action_id=%s',
                        action_id,
                    )
                    continue
                if not self._persist(persist, rollback):
                    logger.error('ActionQueueWorker preserved final recovery claim action_id=%s', action_id)
                    continue
                recovered += int(self.acknowledge(QueuePayload(payload, raw)))
            except Exception as exc:
                logger.error(
                    'ActionQueueWorker preserved valid inflight payload after recovery failure '
                    'action_id=%s error_code=QUEUE_RECOVERY_FAILED (error_type=%s)',
                    action_id,
                    type(exc).__name__,
                )
                if rollback:
                    try:
                        rollback()
                    except Exception as rollback_exc:
                        logger.error(
                            'ActionQueueWorker could not roll back failed inflight recovery '
                            'action_id=%s error_code=QUEUE_ROLLBACK_FAILED (error_type=%s)',
                            action_id,
                            type(rollback_exc).__name__,
                        )
        return recovered

    def _move_processing_to_queue(
        self,
        raw: Any,
        payload: dict[str, int],
    ) -> bool:
        try:
            return bool(self._redis.eval(
                """
                if redis.call('lrem', KEYS[1], 1, ARGV[1]) == 1 then
                    redis.call('lpush', KEYS[2], ARGV[2])
                    return 1
                end
                return 0
                """,
                2,
                PROCESSING_KEY,
                QUEUE_KEY,
                raw,
                json.dumps(payload),
            ))
        except Exception as exc:
            logger.error(
                'ActionQueueWorker preserved inflight payload after requeue failure '
                'error_code=QUEUE_REQUEUE_FAILED (error_type=%s)',
                type(exc).__name__,
            )
            return False

    def _reconcile_final_recovery(
        self,
        action: Any,
        attempt: int,
        reconcile_action: Optional[ActionReconciler],
    ) -> bool:
        reconciled = reconcile_action(action) if reconcile_action else None
        outcome = self._apply_reconciled_result(
            action,
            attempt,
            reconciled,
            recovered=True,
        )
        if outcome in {'executed', 'failed'}:
            return True
        if outcome == 'pre_contact':
            return False

        reason = (
            (reconciled or {}).get('reason')
            or 'Delivery outcome is unknown after an interrupted final attempt; manual review required'
        )
        recovery = {
            'artifact_type': 'ACTION_DELIVERY_RECOVERY',
            'execution_mode': 'LIVE_EXTERNAL_SEND',
            'delivery_status': 'AMBIGUOUS',
            'requires_manual_resolution': True,
            'manual_confirmation_required': False,
            'reason': reason,
            **(reconciled or {}),
        }
        return self._apply_reconciled_result(
            action,
            attempt,
            recovery,
            recovered=True,
        ) == 'failed'

    def _apply_reconciled_result(
        self,
        action: Any,
        attempt: int,
        reconciled: Optional[dict[str, Any]],
        *,
        recovered: bool,
    ) -> str:
        """Apply an explicit durable delivery state without redispatching."""
        if not reconciled:
            return 'none'
        if self._is_retryable_pre_contact(reconciled):
            return 'pre_contact'

        if reconciled.get('requires_manual_resolution') is True:
            reason = (
                reconciled.get('reason')
                or 'Delivery outcome is ambiguous; manual review required'
            )
            action.result_data = {
                'artifact_type': 'ACTION_DELIVERY_RECOVERY',
                'execution_mode': 'LIVE_EXTERNAL_SEND',
                'delivery_status': 'AMBIGUOUS',
                'requires_manual_resolution': True,
                'manual_confirmation_required': False,
                'reason': reason,
                **reconciled,
            }
            action.failure_reason = reason
            action.execution_finished_at = datetime.utcnow()
            transitioned = action.transition(
                'FAILED',
                actor='action_queue_worker',
                data={
                    'attempt': attempt,
                    'reason': ACTION_DELIVERY_REVIEW_REQUIRED,
                    'recovered': recovered,
                },
            )
            return 'failed' if transitioned else 'invalid'

        if not self._is_reconciled_delivery(reconciled):
            return 'invalid'

        action.result_data = {
            **reconciled,
            'idempotency_key': self._idempotency_key(action.id),
        }
        action.execution_finished_at = datetime.utcnow()
        transitioned = action.transition(
            'EXECUTED',
            actor='action_queue_worker',
            data={
                'attempt': attempt,
                'idempotency_key': self._idempotency_key(action.id),
                'recovered': recovered,
                'reconciled_delivery': True,
            },
        )
        return 'executed' if transitioned else 'invalid'

    def _acquire_worker_lock(self) -> bool:
        try:
            acquired = bool(self._redis.set(
                WORKER_LOCK_KEY,
                self._worker_token,
                nx=True,
                ex=WORKER_LOCK_TTL_SECONDS,
            ))
            if acquired:
                heartbeat_set = self._redis.set(
                    WORKER_HEARTBEAT_KEY,
                    self._worker_token,
                    ex=WORKER_LOCK_TTL_SECONDS,
                )
                if not heartbeat_set:
                    self._release_worker_lock()
                    return False
                self._lock_held = True
            return acquired
        except Exception as exc:
            logger.error(
                'ActionQueueWorker could not acquire worker lock '
                'error_code=WORKER_LOCK_ACQUIRE_FAILED (error_type=%s)',
                type(exc).__name__,
            )
            return False

    def _owns_worker_lock(self) -> bool:
        if not self._lock_held:
            return True
        # Atomically prove ownership and extend the lease for the bounded
        # provider timeout immediately before dispatch.
        return self._refresh_worker_lock()

    def _refresh_worker_lock(self) -> bool:
        try:
            return bool(self._redis.eval(
                """
                if redis.call('get', KEYS[1]) == ARGV[1] then
                    redis.call('expire', KEYS[1], ARGV[2])
                    redis.call('set', KEYS[2], ARGV[1], 'EX', ARGV[2])
                    return 1
                end
                return 0
                """,
                2,
                WORKER_LOCK_KEY,
                WORKER_HEARTBEAT_KEY,
                self._worker_token,
                WORKER_LOCK_TTL_SECONDS,
            ))
        except Exception as exc:
            logger.error(
                'ActionQueueWorker could not refresh worker lock '
                'error_code=WORKER_LOCK_REFRESH_FAILED (error_type=%s)',
                type(exc).__name__,
            )
            return False

    def _release_worker_lock(self) -> None:
        try:
            self._redis.eval(
                """
                if redis.call('get', KEYS[1]) == ARGV[1] then
                    redis.call('del', KEYS[1])
                    if redis.call('get', KEYS[2]) == ARGV[1] then
                        redis.call('del', KEYS[2])
                    end
                    return 1
                end
                return 0
                """,
                2,
                WORKER_LOCK_KEY,
                WORKER_HEARTBEAT_KEY,
                self._worker_token,
            )
        except Exception as exc:
            logger.error(
                'ActionQueueWorker could not release worker lock '
                'error_code=WORKER_LOCK_RELEASE_FAILED (error_type=%s)',
                type(exc).__name__,
            )
        finally:
            self._lock_held = False

    def _start_heartbeat(self) -> None:
        self._lease_lost.clear()
        self._heartbeat_stop.clear()

        def refresh() -> None:
            while not self._heartbeat_stop.wait(WORKER_LOCK_TTL_SECONDS / 3):
                if not self._refresh_worker_lock():
                    self._lease_lost.set()
                    return

        self._heartbeat = threading.Thread(
            target=refresh,
            name='action-queue-worker-lock-heartbeat',
            daemon=True,
        )
        self._heartbeat.start()

    def _stop_heartbeat(self) -> None:
        self._heartbeat_stop.set()
        if self._heartbeat:
            self._heartbeat.join(timeout=1)
            self._heartbeat = None

    def requeue_with_backoff(self, action_id: int, attempt: int) -> bool:
        """Schedule ``attempt`` (not an additional retry) with backoff."""
        if not self._redis or not 1 < attempt <= MAX_RETRIES:
            return False
        due_at = self._retry_due_at(attempt)
        return self._schedule_retry_at(action_id, attempt, due_at)

    @staticmethod
    def _retry_delay(attempt: int) -> int:
        return BACKOFF_SECONDS[min(attempt - 1, len(BACKOFF_SECONDS) - 1)]

    @classmethod
    def _retry_due_at(cls, attempt: int, now: Optional[float] = None) -> float:
        return (time.time() if now is None else now) + cls._retry_delay(attempt)

    def _schedule_retry_at(
        self,
        action_id: int,
        attempt: int,
        due_at: float,
        *,
        ignore_processing: bool = False,
    ) -> bool:
        if not self._redis or not 1 <= attempt <= MAX_RETRIES:
            return False
        payload = json.dumps({'action_id': action_id, 'attempt': attempt})
        try:
            if self._retry_payload_present(
                payload,
                include_processing=not ignore_processing,
            ):
                return True
            self._redis.zadd(
                f'{RETRY_KEY_PREFIX}scheduled',
                {payload: due_at},
            )
            logger.info(
                "ActionQueueWorker: action_id=%s scheduled attempt=%s due_at=%s",
                action_id, attempt, due_at,
            )
            return True
        except Exception as exc:
            logger.error(
                "ActionQueueWorker requeue failed error_code=QUEUE_REQUEUE_FAILED "
                "(error_type=%s)",
                type(exc).__name__,
            )
            return False

    def _discard_scheduled_retry_notices(
        self,
        action_id: int,
        *,
        keep_attempt: Optional[int] = None,
    ) -> None:
        """Best-effort cleanup; durable lifecycle state still fences stale notices."""
        if not self._redis:
            return
        try:
            for attempt in range(1, MAX_RETRIES + 1):
                if attempt != keep_attempt:
                    self._redis.zrem(
                        f'{RETRY_KEY_PREFIX}scheduled',
                        json.dumps({'action_id': action_id, 'attempt': attempt}),
                    )
        except Exception as exc:
            logger.warning(
                'ActionQueueWorker could not discard stale retry notices '
                'action_id=%s error_code=QUEUE_RETRY_CLEANUP_FAILED (error_type=%s)',
                action_id,
                type(exc).__name__,
            )

    def _schedule_same_attempt_retry(
        self,
        action: Any,
        attempt: int,
        *,
        persist: Persistence,
        rollback: Optional[Persistence],
        reason: str,
        reconciled: Optional[dict[str, Any]] = None,
        recovered: bool = False,
        due_at: Optional[float] = None,
    ) -> bool:
        """Persist and publish a definitely-unsent attempt without consuming it."""
        scheduled = self._latest_retry_schedule(action)
        if scheduled is not None and scheduled[0] == attempt:
            retry_due_at = scheduled[1]
        else:
            retry_due_at = (
                self._retry_due_at(attempt)
                if due_at is None
                else due_at
            )
            if reconciled is not None:
                action.result_data = {
                    **reconciled,
                    'idempotency_key': self._idempotency_key(action.id),
                }
            self._append_audit(action, 'RETRY_SCHEDULED', {
                'attempt': attempt,
                'due_at': retry_due_at,
                'reason': reason,
                'recovered': recovered,
            })
            if not self._persist(persist, rollback):
                return False

        self._discard_scheduled_retry_notices(
            action.id,
            keep_attempt=attempt,
        )
        if not self._schedule_retry_at(
            action.id,
            attempt,
            retry_due_at,
            ignore_processing=True,
        ):
            logger.error(
                'ActionQueueWorker same-attempt retry remains durable without Redis '
                'action_id=%s attempt=%s',
                action.id,
                attempt,
            )
        return True

    def _retry_payload_present(
        self,
        payload: str,
        *,
        include_processing: bool = True,
    ) -> bool:
        if self._redis.zscore(f'{RETRY_KEY_PREFIX}scheduled', payload) is not None:
            return True

        def matches(item: Any) -> bool:
            if isinstance(item, bytes):
                try:
                    item = item.decode('utf-8')
                except UnicodeDecodeError:
                    return False
            return item == payload

        return any(
            matches(item)
            for key in (
                (QUEUE_KEY, PROCESSING_KEY)
                if include_processing
                else (QUEUE_KEY,)
            )
            for item in self._redis.lrange(key, 0, -1)
        )

    def sweep_scheduled_retries(
        self,
        load_retry_actions: Optional[RetryActionLoader],
        *,
        persist: Optional[Persistence] = None,
        rollback: Optional[Persistence] = None,
        reconcile_action: Optional[ActionReconciler] = None,
        allow_implicit_precontact_recovery: bool = False,
    ) -> int:
        """Recover durable retries and bare claims after Redis state loss."""
        if not load_retry_actions:
            return 0
        try:
            actions = load_retry_actions()
        except Exception as exc:
            logger.error(
                'ActionQueueWorker could not sweep durable retries '
                'error_code=ACTION_RETRY_SWEEP_FAILED (error_type=%s)',
                type(exc).__name__,
            )
            return 0

        queued = 0
        for action in actions:
            if getattr(action, 'approval_status', None) != 'EXECUTING':
                continue
            if getattr(action, 'queued_at', None) is None:
                continue
            scheduled = self._latest_retry_schedule(action)
            if scheduled is None:
                if (
                    persist is not None
                    and reconcile_action is not None
                    and self._recover_bare_claim(
                        action,
                        persist,
                        rollback,
                        reconcile_action,
                        allow_implicit_precontact_recovery,
                    )
                ):
                    queued += 1
                continue
            attempt, due_at = scheduled
            payload = json.dumps({'action_id': action.id, 'attempt': attempt})
            try:
                if reconcile_action is not None:
                    if persist is None:
                        logger.error(
                            'ActionQueueWorker cannot reconcile a durable retry '
                            'without persistence action_id=%s',
                            action.id,
                        )
                        continue
                    reconciled = reconcile_action(action)
                    reconciliation = self._apply_reconciled_result(
                        action,
                        attempt,
                        reconciled,
                        recovered=True,
                    )
                    if reconciliation in {'executed', 'failed'}:
                        if self._persist(persist, rollback):
                            self._discard_scheduled_retry_notices(action.id)
                        continue
                    if reconciliation == 'invalid':
                        logger.error(
                            'ActionQueueWorker could not apply retry reconciliation '
                            'action_id=%s attempt=%s',
                            action.id,
                            attempt,
                        )
                        continue
                    if reconciliation == 'pre_contact':
                        same_attempt = self._latest_claim_attempt(action)
                        if same_attempt is None:
                            continue
                        same_payload = json.dumps({
                            'action_id': action.id,
                            'attempt': same_attempt,
                        })
                        already_present = self._retry_payload_present(
                            same_payload,
                            include_processing=False,
                        )
                        corrected = same_attempt != attempt
                        if self._schedule_same_attempt_retry(
                            action,
                            same_attempt,
                            persist=persist,
                            rollback=rollback,
                            reason='Provider contact did not begin',
                            reconciled=reconciled,
                            recovered=True,
                            due_at=time.time(),
                        ) and (corrected or not already_present):
                            queued += 1
                        continue
                if self._retry_payload_present(
                    payload,
                    include_processing=False,
                ):
                    continue
                queued += int(self._schedule_retry_at(
                    action.id,
                    attempt,
                    due_at,
                    ignore_processing=True,
                ))
            except Exception as exc:
                logger.error(
                    'ActionQueueWorker could not reconstruct durable retry '
                    'action_id=%s error_code=QUEUE_REQUEUE_FAILED (error_type=%s)',
                    action.id,
                    type(exc).__name__,
                )
        return queued

    def _recover_bare_claim(
        self,
        action: Any,
        persist: Persistence,
        rollback: Optional[Persistence],
        reconcile_action: ActionReconciler,
        allow_implicit_precontact_recovery: bool,
    ) -> bool:
        """Fence and recover a claim whose Redis notice disappeared."""
        attempt = self._latest_claim_attempt(action)
        if attempt is None:
            return False

        reconciled = reconcile_action(action)
        reconciliation = self._apply_reconciled_result(
            action,
            attempt,
            reconciled,
            recovered=True,
        )
        if reconciliation in {'executed', 'failed'}:
            if not self._persist(persist, rollback):
                return False
            self._discard_scheduled_retry_notices(action.id)
            return False
        if reconciliation == 'invalid':
            return False
        if reconciliation == 'pre_contact':
            return self._schedule_same_attempt_retry(
                action,
                attempt,
                persist=persist,
                rollback=rollback,
                reason='Provider contact did not begin',
                reconciled=reconciled,
                recovered=True,
                due_at=time.time(),
            )
        if not allow_implicit_precontact_recovery:
            if not self._reconcile_final_recovery(
                action,
                attempt,
                lambda _action: None,
            ):
                return False
            if not self._persist(persist, rollback):
                return False
            self._discard_scheduled_retry_notices(action.id)
            return False

        # Every live executor commits its provider intent before network
        # contact. No durable intent therefore proves dispatch never began.
        # Persisting this same-attempt schedule also invalidates the dead
        # worker's claim token before Redis is allowed to make work visible.
        return self._schedule_same_attempt_retry(
            action,
            attempt,
            persist=persist,
            rollback=rollback,
            reason='Worker claim recovered before provider dispatch',
            recovered=True,
            due_at=time.time(),
        )

    @staticmethod
    def _latest_claim_attempt(action: Any) -> Optional[int]:
        """Return the latest valid durable provider-dispatch claim."""
        for entry in reversed(getattr(action, 'audit_trail', None) or []):
            if not isinstance(entry, dict) or entry.get('event') not in {
                'EXECUTING',
                'EXECUTION_CLAIMED',
            }:
                continue
            data = entry.get('data') or {}
            try:
                attempt = int(data.get('attempt'))
            except (TypeError, ValueError):
                return None
            claim_token = data.get('claim_token')
            if (
                not 1 <= attempt <= MAX_RETRIES
                or not isinstance(claim_token, str)
                or not claim_token
            ):
                return None
            return attempt
        return None

    @staticmethod
    def _is_retryable_pre_contact(
        reconciled: Optional[dict[str, Any]],
    ) -> bool:
        return bool(
            reconciled
            and reconciled.get('retryable_pre_contact') is True
            and reconciled.get('provider_contacted') is False
            and reconciled.get('requires_manual_resolution') is not True
        )

    @staticmethod
    def _is_reconciled_delivery(reconciled: dict[str, Any]) -> bool:
        delivery_status = str(reconciled.get('delivery_status') or '').upper()
        return bool(
            reconciled.get('reconciled_delivery') is True
            or reconciled.get('provider_receipt')
            or reconciled.get('external_receipt_id')
            or delivery_status in {
                'DELIVERED',
                'SENT',
                'CONFIRMED_DELIVERED',
                'SUCCEEDED',
            }
        )

    @classmethod
    def _latest_retry_schedule(
        cls,
        action: Any,
    ) -> Optional[tuple[int, float]]:
        trail = list(getattr(action, 'audit_trail', None) or [])
        for index in range(len(trail) - 1, -1, -1):
            entry = trail[index]
            if not isinstance(entry, dict) or entry.get('event') != 'RETRY_SCHEDULED':
                continue
            data = entry.get('data') or {}
            try:
                attempt = int(data['attempt'])
                if not 1 <= attempt <= MAX_RETRIES:
                    return None
            except (KeyError, TypeError, ValueError):
                return None
            for later in trail[index + 1:]:
                if not isinstance(later, dict) or later.get('event') not in {
                    'EXECUTING',
                    'EXECUTION_CLAIMED',
                }:
                    continue
                try:
                    if int((later.get('data') or {}).get('attempt')) == attempt:
                        return None
                except (TypeError, ValueError):
                    return None
            try:
                due_at = float(data['due_at'])
            except (KeyError, TypeError, ValueError):
                try:
                    scheduled_at = datetime.fromisoformat(entry['at'].replace('Z', '+00:00'))
                    if scheduled_at.tzinfo is None:
                        scheduled_at = scheduled_at.replace(tzinfo=timezone.utc)
                    due_at = cls._retry_due_at(attempt, scheduled_at.timestamp())
                except (KeyError, TypeError, ValueError):
                    return None
            return attempt, due_at
        return None

    def flush_due_retries(self) -> int:
        """Move due retry payloads into the main queue."""
        if not self._redis:
            return 0
        now = time.time()
        try:
            due = self._redis.zrangebyscore(
                f'{RETRY_KEY_PREFIX}scheduled', '-inf', now,
            )
            if not due:
                return 0
            pipe = self._redis.pipeline()
            for payload in due:
                pipe.lpush(QUEUE_KEY, payload)
                pipe.zrem(f'{RETRY_KEY_PREFIX}scheduled', payload)
            pipe.execute()
            return len(due)
        except Exception as exc:
            logger.error(
                "ActionQueueWorker flush_due_retries failed "
                "error_code=QUEUE_RETRY_FLUSH_FAILED (error_type=%s)",
                type(exc).__name__,
            )
            return 0

    def queue_size(self) -> int:
        """Current queue depth, or zero when Redis is unavailable."""
        if not self._redis:
            return 0
        try:
            return self._redis.llen(QUEUE_KEY)
        except Exception:
            return 0

    def run_once(
        self,
        *,
        handler: ActionHandler,
        load_action: ActionLoader,
        persist: Persistence,
        rollback: Optional[Persistence] = None,
        claim_action: Optional[ActionClaimer] = None,
        verify_claim: Optional[ActionClaimVerifier] = None,
        reconcile_action: Optional[ActionReconciler] = None,
        timeout: int = 5,
    ) -> str:
        """Process at most one queued item.

        Returns ``idle``, ``paused``, ``invalid``, ``missing``, ``skipped``,
        ``retried``, ``failed``, or ``executed``.  A handler is only called for an
        APPROVED action (or its own retry in EXECUTING state), never for a
        cancelled or already-completed action.
        """
        if is_capability_stopped(EXTERNAL_ACTIONS):
            return 'paused'
        payload = self.dequeue(timeout=timeout)
        if payload is None:
            return 'idle'
        if is_capability_stopped(EXTERNAL_ACTIONS):
            raw = getattr(payload, 'raw', None)
            if raw is None:
                return 'paused'
            if self._move_processing_to_queue(raw, dict(payload)):
                return 'paused'
            return self._finish(payload, 'fenced')
        try:
            action_id = int(payload['action_id'])
            attempt = int(payload['attempt'])
        except (KeyError, TypeError, ValueError):
            logger.warning('ActionQueueWorker: discarded invalid queue payload')
            return self._finish(payload, 'invalid')
        if action_id < 1 or not 1 <= attempt <= MAX_RETRIES:
            logger.warning('ActionQueueWorker: discarded out-of-range queue payload')
            return self._finish(payload, 'invalid')

        action = load_action(action_id)
        if action is None:
            return self._finish(payload, 'missing')

        status = getattr(action, 'approval_status', None)
        if (
            status in {'APPROVED', 'EXECUTING'}
            and getattr(action, 'queued_at', None) is None
        ):
            return self._finish(payload, 'skipped')
        if status == 'APPROVED' and getattr(action, 'is_stale', False):
            return self._finish(payload, 'skipped')
        if status == 'EXECUTING' and reconcile_action is not None:
            try:
                preclaim_reconciled = reconcile_action(action)
            except Exception as exc:
                logger.error(
                    'ActionQueueWorker could not reconcile queued retry '
                    'action_id=%s error_code=ACTION_RECONCILIATION_FAILED '
                    '(error_type=%s)',
                    action_id,
                    type(exc).__name__,
                )
                return self._finish(payload, 'unrecovered')
            if self._is_retryable_pre_contact(preclaim_reconciled):
                same_attempt = self._latest_claim_attempt(action)
                scheduled = self._latest_retry_schedule(action)
                if (
                    same_attempt is None
                    or scheduled is None
                    or scheduled[0] != same_attempt
                    or attempt != same_attempt
                ):
                    if same_attempt is None:
                        return self._finish(payload, 'unrecovered')
                    outcome = (
                        'retried'
                        if self._schedule_same_attempt_retry(
                            action,
                            same_attempt,
                            persist=persist,
                            rollback=rollback,
                            reason='Provider contact did not begin',
                            reconciled=preclaim_reconciled,
                            recovered=True,
                            due_at=time.time(),
                        )
                        else 'unrecovered'
                    )
                    return self._finish(payload, outcome)
        if status in {'APPROVED', 'EXECUTING'} and claim_action is not None:
            try:
                action = claim_action(
                    action_id,
                    attempt,
                    self._idempotency_key(action_id),
                    self._worker_token,
                )
            except Exception as exc:
                logger.error(
                    'ActionQueueWorker could not atomically claim action_id=%s '
                    'error_code=ACTION_CLAIM_FAILED (error_type=%s)',
                    action_id,
                    type(exc).__name__,
                )
                return self._finish(payload, 'unrecovered')
            if action is None:
                return self._finish(payload, 'skipped')
        elif status == 'APPROVED':
            if sqlalchemy_inspect(action, raiseerr=False) is not None:
                logger.error(
                    'ActionQueueWorker requires an atomic claimer for a '
                    'database-backed action action_id=%s '
                    'error_code=ACTION_CLAIMER_REQUIRED',
                    action_id,
                )
                return self._finish(payload, 'unrecovered')
            if not action.transition('EXECUTING', actor='action_queue_worker', data={
                'attempt': attempt,
                'idempotency_key': self._idempotency_key(action_id),
                'claim_token': self._worker_token,
            }):
                return self._finish(payload, 'skipped')
            if not self._persist(persist, rollback):
                return self._finish(payload, 'unrecovered')
        elif status == 'EXECUTING':
            scheduled = self._latest_retry_schedule(action)
            if scheduled is None or scheduled[0] != attempt:
                return self._finish(payload, 'skipped')
            self._append_audit(action, 'EXECUTION_CLAIMED', {
                'attempt': attempt,
                'idempotency_key': self._idempotency_key(action_id),
                'claim_token': self._worker_token,
            })
            if not self._persist(persist, rollback):
                return self._finish(payload, 'unrecovered')
        else:
            return self._finish(payload, 'skipped')

        if verify_claim is not None:
            try:
                action = verify_claim(action_id, attempt, self._worker_token)
            except Exception as exc:
                logger.error(
                    'ActionQueueWorker could not verify durable dispatch claim '
                    'action_id=%s error_code=ACTION_CLAIM_VERIFY_FAILED (error_type=%s)',
                    action_id,
                    type(exc).__name__,
                )
                action = None
        elif not self._claim_matches(action, attempt, self._worker_token):
            action = None
        if action is None:
            logger.warning(
                'ActionQueueWorker fenced stale durable claim before dispatch '
                'action_id=%s attempt=%s',
                action_id,
                attempt,
            )
            return self._finish(payload, 'fenced')
        if reconcile_action is not None:
            try:
                reconciled = reconcile_action(action)
                reconciliation = self._apply_reconciled_result(
                    action,
                    attempt,
                    reconciled,
                    recovered=True,
                )
            except Exception as exc:
                logger.error(
                    'ActionQueueWorker could not reconcile before dispatch '
                    'action_id=%s error_code=ACTION_RECONCILIATION_FAILED '
                    '(error_type=%s)',
                    action_id,
                    type(exc).__name__,
                )
                return self._finish(payload, 'unrecovered')
            if reconciliation in {'executed', 'failed'}:
                if not self._persist(persist, rollback):
                    return self._finish(payload, 'unrecovered')
                self._discard_scheduled_retry_notices(action_id)
                return self._finish(payload, reconciliation)
            if reconciliation == 'invalid':
                return self._finish(payload, 'unrecovered')
        if is_capability_stopped(EXTERNAL_ACTIONS):
            return self._finish(
                payload,
                self._defer_for_operator_stop(
                    action_id,
                    action,
                    attempt,
                    persist,
                    rollback,
                ),
            )
        if not self._owns_worker_lock():
            logger.warning(
                'ActionQueueWorker fenced stale lease before dispatch action_id=%s attempt=%s',
                action_id,
                attempt,
            )
            return self._finish(payload, 'fenced')

        try:
            result = handler(action, idempotency_key=self._idempotency_key(action_id))
            if not isinstance(result, dict):
                raise TypeError('action handler must return a dictionary')
            if getattr(action, 'approval_status', None) != 'EXECUTING':
                raise RuntimeError('action handler changed its lifecycle state')
            if self._is_retryable_pre_contact(result):
                outcome = (
                    'retried'
                    if self._schedule_same_attempt_retry(
                        action,
                        attempt,
                        persist=persist,
                        rollback=rollback,
                        reason='Provider contact did not begin',
                        reconciled=result,
                    )
                    else 'unrecovered'
                )
                return self._finish(payload, outcome)
            if result.get('requires_manual_resolution') is True:
                reconciliation = self._apply_reconciled_result(
                    action,
                    attempt,
                    result,
                    recovered=False,
                )
                if reconciliation != 'failed' or not self._persist(
                    persist,
                    rollback,
                ):
                    return self._finish(payload, 'unrecovered')
                self._discard_scheduled_retry_notices(action_id)
                return self._finish(payload, 'failed')
            action.result_data = result
            action.execution_finished_at = datetime.utcnow()
            if not action.transition('EXECUTED', actor='action_queue_worker', data={
                'attempt': attempt,
                'idempotency_key': self._idempotency_key(action_id),
            }):
                raise RuntimeError('cannot transition queued action to EXECUTED')
            if not self._persist(persist, rollback):
                return self._finish(
                    payload,
                    self._schedule_persistence_recovery(
                        action_id,
                        action,
                        attempt,
                        persist,
                        rollback,
                        reconcile_action,
                    ),
                )
            return self._finish(payload, 'executed')
        except OperatorSafetyStopActive:
            if reconcile_action is not None:
                try:
                    reconciled = reconcile_action(action)
                    reconciliation = self._apply_reconciled_result(
                        action,
                        attempt,
                        reconciled,
                        recovered=True,
                    )
                except Exception as exc:
                    logger.error(
                        'ActionQueueWorker could not reconcile operator-stop deferral '
                        'action_id=%s error_code=ACTION_RECONCILIATION_FAILED '
                        '(error_type=%s)',
                        action_id,
                        type(exc).__name__,
                    )
                    return self._finish(payload, 'unrecovered')
                if reconciliation in {'executed', 'failed'}:
                    if not self._persist(persist, rollback):
                        return self._finish(payload, 'unrecovered')
                    self._discard_scheduled_retry_notices(action_id)
                    return self._finish(payload, reconciliation)
                if reconciliation == 'invalid':
                    return self._finish(payload, 'unrecovered')
            return self._finish(
                payload,
                self._defer_for_operator_stop(
                    action_id,
                    action,
                    attempt,
                    persist,
                    rollback,
                ),
            )
        except NonRetryableActionError as exc:
            safe_error = self._safe_error(exc, exc.error_code)
            logger.warning(
                'ActionQueueWorker handler rejected action_id=%s attempt=%s '
                'error_code=%s (error_type=%s)',
                action_id,
                attempt,
                exc.error_code,
                type(exc).__name__,
            )
            return self._finish(
                payload,
                self._fail(
                    action_id,
                    action,
                    attempt,
                    safe_error,
                    persist,
                    rollback,
                ),
            )
        except Exception as exc:
            logger.error(
                'ActionQueueWorker handler failed action_id=%s attempt=%s '
                'error_code=%s (error_type=%s)',
                action_id,
                attempt,
                ACTION_EXECUTION_FAILED,
                type(exc).__name__,
            )
            reconciled = None
            if reconcile_action is not None:
                try:
                    reconciled = reconcile_action(action)
                    reconciliation = self._apply_reconciled_result(
                        action,
                        attempt,
                        reconciled,
                        recovered=True,
                    )
                except Exception as reconcile_exc:
                    logger.error(
                        'ActionQueueWorker could not reconcile active failure '
                        'action_id=%s error_code=ACTION_RECONCILIATION_FAILED '
                        '(error_type=%s)',
                        action_id,
                        type(reconcile_exc).__name__,
                    )
                    return self._finish(payload, 'unrecovered')
                if reconciliation in {'executed', 'failed'}:
                    if not self._persist(persist, rollback):
                        return self._finish(payload, 'unrecovered')
                    self._discard_scheduled_retry_notices(action_id)
                    return self._finish(payload, reconciliation)
                if reconciliation == 'invalid':
                    return self._finish(payload, 'unrecovered')
                if reconciliation == 'pre_contact':
                    outcome = (
                        'retried'
                        if self._schedule_same_attempt_retry(
                            action,
                            attempt,
                            persist=persist,
                            rollback=rollback,
                            reason='Provider contact did not begin',
                            reconciled=reconciled,
                        )
                        else 'unrecovered'
                    )
                    return self._finish(payload, outcome)
            if attempt >= MAX_RETRIES:
                if reconcile_action is not None:
                    try:
                        reconciled = self._reconcile_final_recovery(
                            action,
                            attempt,
                            lambda _action: None,
                        )
                    except Exception as reconcile_exc:
                        logger.error(
                            'ActionQueueWorker could not reconcile active final failure '
                            'action_id=%s error_code=ACTION_RECONCILIATION_FAILED '
                            '(error_type=%s)',
                            action_id,
                            type(reconcile_exc).__name__,
                        )
                        return self._finish(payload, 'unrecovered')
                    if not reconciled or not self._persist(persist, rollback):
                        return self._finish(payload, 'unrecovered')
                    outcome = (
                        'executed'
                        if getattr(action, 'approval_status', None) == 'EXECUTED'
                        else 'failed'
                    )
                    return self._finish(payload, outcome)
                return self._finish(
                    payload,
                    self._fail(action_id, action, attempt, self._safe_error(exc), persist, rollback),
                )
            next_attempt = attempt + 1
            due_at = self._retry_due_at(next_attempt)
            self._append_audit(action, 'RETRY_SCHEDULED', {
                'attempt': next_attempt,
                'due_at': due_at,
                'reason': self._safe_error(exc),
            })
            if not self._persist(persist, rollback):
                return self._finish(payload, 'unrecovered')
            if self._schedule_retry_at(action_id, next_attempt, due_at):
                return self._finish(payload, 'retried')
            logger.error(
                'ActionQueueWorker retry remains durable without Redis notification '
                'action_id=%s attempt=%s',
                action_id,
                next_attempt,
            )
            return self._finish(payload, 'retried')

    def run_forever(
        self,
        *,
        handler: ActionHandler,
        load_action: ActionLoader,
        persist: Persistence,
        rollback: Optional[Persistence] = None,
        claim_action: Optional[ActionClaimer] = None,
        verify_claim: Optional[ActionClaimVerifier] = None,
        reconcile_action: Optional[ActionReconciler] = None,
        load_recoverable_action_ids: Optional[PendingActionLoader] = None,
        load_retry_actions: Optional[RetryActionLoader] = None,
        max_jobs: Optional[int] = None,
        timeout: int = 5,
    ) -> int:
        """Run until interrupted or ``max_jobs`` queue items have been handled."""
        if max_jobs is not None and max_jobs < 1:
            raise ValueError('max_jobs must be at least 1')
        if not self._acquire_worker_lock():
            logger.info('ActionQueueWorker: another worker owns the queue')
            return 0
        try:
            self._start_heartbeat()
            handled = 0
            while is_capability_stopped(EXTERNAL_ACTIONS):
                if max_jobs is not None:
                    return 0
                if self._lease_lost.is_set() or not self._refresh_worker_lock():
                    return 0
                time.sleep(min(max(timeout, 1), 5))
            self.recover_inflight(
                load_action=load_action,
                persist=persist,
                rollback=rollback,
                reconcile_action=reconcile_action,
                allow_implicit_precontact_recovery=(
                    handler is _live_action_handler
                ),
            )
            self.sweep_approved(load_recoverable_action_ids)
            self.sweep_scheduled_retries(
                load_retry_actions,
                persist=persist,
                rollback=rollback,
                reconcile_action=reconcile_action,
                allow_implicit_precontact_recovery=(
                    handler is _live_action_handler
                ),
            )
            while max_jobs is None or handled < max_jobs:
                if self._lease_lost.is_set() or not self._refresh_worker_lock():
                    logger.error('ActionQueueWorker: worker lock was lost; stopping')
                    break
                self.flush_due_retries()
                outcome = self.run_once(
                    handler=handler,
                    load_action=load_action,
                    persist=persist,
                    rollback=rollback,
                    claim_action=claim_action,
                    verify_claim=verify_claim,
                    reconcile_action=reconcile_action,
                    timeout=timeout,
                )
                if outcome == 'paused':
                    if max_jobs is not None:
                        break
                    time.sleep(min(max(timeout, 1), 5))
                    continue
                if outcome == 'fenced':
                    break
                if outcome == 'idle':
                    approved = self.sweep_approved(load_recoverable_action_ids)
                    retries = self.sweep_scheduled_retries(
                        load_retry_actions,
                        persist=persist,
                        rollback=rollback,
                        reconcile_action=reconcile_action,
                        allow_implicit_precontact_recovery=(
                            handler is _live_action_handler
                        ),
                    )
                    if approved or retries:
                        continue
                    if max_jobs is not None:
                        break
                    continue
                handled += 1
            return handled
        finally:
            self._stop_heartbeat()
            self._release_worker_lock()

    def sweep_approved(
        self,
        load_recoverable_action_ids: Optional[PendingActionLoader],
    ) -> int:
        """Rebuild notices for APPROVED rows with a durable execute request."""
        if not load_recoverable_action_ids:
            return 0
        try:
            action_ids = load_recoverable_action_ids()
        except Exception as exc:
            logger.error(
                'ActionQueueWorker could not sweep approved actions '
                'error_code=ACTION_SWEEP_FAILED (error_type=%s)',
                type(exc).__name__,
            )
            return 0
        queued = 0
        for action_id in action_ids:
            try:
                action_id = int(action_id)
            except (TypeError, ValueError):
                continue
            if action_id > 0:
                queued += int(self.ensure_enqueued(action_id))
        return queued

    @staticmethod
    def _idempotency_key(action_id: int) -> str:
        return f'user-action:{action_id}'

    @staticmethod
    def _safe_error(
        exc: Exception,
        error_code: str = ACTION_EXECUTION_FAILED,
    ) -> str:
        return f'{error_code} ({type(exc).__name__})'

    @staticmethod
    def _set_pre_contact_failure(
        action: Any,
        *,
        blocked_reason: str,
        error_code: str,
    ) -> None:
        action.result_data = {
            'artifact_type': 'ACTION_EXECUTION_FAILED',
            'execution_mode': 'LIVE_EXTERNAL_SEND',
            'delivery_status': 'FAILED_PRE_CONTACT',
            'provider_contacted': False,
            'requires_manual_resolution': False,
            'manual_confirmation_required': False,
            'retryable': False,
            'blocked_reason': blocked_reason,
            'reason': error_code,
        }

    def _finish(self, payload: dict[str, int], outcome: str) -> str:
        """ACK only after the job reached a terminal or separately durable state."""
        if outcome not in {'unrecovered', 'paused_unrecovered', 'fenced'}:
            self.acknowledge(payload)
        if outcome == 'unrecovered':
            return 'failed'
        if outcome == 'paused_unrecovered':
            return 'paused'
        return outcome

    def _defer_for_operator_stop(
        self,
        action_id: int,
        action: Any,
        attempt: int,
        persist: Persistence,
        rollback: Optional[Persistence],
    ) -> str:
        """Keep a post-claim stop resumable without consuming an attempt."""
        due_at = self._retry_due_at(attempt)
        self._append_audit(action, 'RETRY_SCHEDULED', {
            'attempt': attempt,
            'due_at': due_at,
            'reason': POLICY_FAILURE_CODES['operator_safety_stop'],
            'operator_paused': True,
        })
        if not self._persist(persist, rollback):
            return 'paused_unrecovered'
        if self._schedule_retry_at(
            action_id,
            attempt,
            due_at,
            ignore_processing=True,
        ):
            return 'paused'
        return 'paused_unrecovered'

    @staticmethod
    def _append_audit(action: Any, event: str, data: dict[str, Any]) -> None:
        trail = list(getattr(action, 'audit_trail', None) or [])
        trail.append({
            'event': event,
            'at': datetime.utcnow().isoformat(),
            'by': 'action_queue_worker',
            'data': data,
        })
        action.audit_trail = trail

    @staticmethod
    def _claim_matches(action: Any, attempt: int, claim_token: str) -> bool:
        for entry in reversed(getattr(action, 'audit_trail', None) or []):
            if not isinstance(entry, dict):
                continue
            event = entry.get('event')
            if event == 'RETRY_SCHEDULED':
                return False
            if event not in {'EXECUTING', 'EXECUTION_CLAIMED'}:
                continue
            data = entry.get('data') or {}
            try:
                return (
                    int(data.get('attempt')) == attempt
                    and data.get('claim_token') == claim_token
                )
            except (TypeError, ValueError):
                return False
        return False

    @staticmethod
    def _persist(persist: Persistence, rollback: Optional[Persistence]) -> bool:
        try:
            persist()
            return True
        except Exception as exc:
            logger.error(
                'ActionQueueWorker could not persist action state '
                'error_code=ACTION_PERSIST_FAILED (error_type=%s)',
                type(exc).__name__,
            )
            if rollback:
                rollback()
            return False

    def _fail(
        self,
        action_id: int,
        action: Any,
        attempt: int,
        reason: str,
        persist: Persistence,
        rollback: Optional[Persistence],
    ) -> str:
        if getattr(action, 'approval_status', None) == 'EXECUTING':
            action.failure_reason = reason
            action.execution_finished_at = datetime.utcnow()
            if action.transition('FAILED', actor='action_queue_worker', data={
                'attempt': attempt,
                'reason': reason,
            }):
                if not self._persist(persist, rollback):
                    return 'unrecovered'
        return 'failed'

    def _schedule_persistence_recovery(
        self,
        action_id: int,
        action: Any,
        attempt: int,
        persist: Persistence,
        rollback: Optional[Persistence],
        reconcile_action: Optional[ActionReconciler],
    ) -> str:
        """Durably schedule a retry after a provider result could not commit."""
        if getattr(action, 'approval_status', None) != 'EXECUTING':
            return 'unrecovered'
        if reconcile_action is not None:
            try:
                reconciled = reconcile_action(action)
                reconciliation = self._apply_reconciled_result(
                    action,
                    attempt,
                    reconciled,
                    recovered=True,
                )
            except Exception as exc:
                logger.error(
                    'ActionQueueWorker could not reconcile persistence failure '
                    'action_id=%s error_code=ACTION_RECONCILIATION_FAILED '
                    '(error_type=%s)',
                    action_id,
                    type(exc).__name__,
                )
                return 'unrecovered'
            if reconciliation in {'executed', 'failed'}:
                if not self._persist(persist, rollback):
                    return 'unrecovered'
                self._discard_scheduled_retry_notices(action_id)
                return reconciliation
            if reconciliation == 'invalid':
                return 'unrecovered'
            if reconciliation == 'pre_contact':
                return (
                    'retried'
                    if self._schedule_same_attempt_retry(
                        action,
                        attempt,
                        persist=persist,
                        rollback=rollback,
                        reason='Provider contact did not begin',
                        reconciled=reconciled,
                    )
                    else 'unrecovered'
                )
        if attempt >= MAX_RETRIES:
            return 'unrecovered'
        next_attempt = attempt + 1
        due_at = self._retry_due_at(next_attempt)
        self._append_audit(action, 'RETRY_SCHEDULED', {
            'attempt': next_attempt,
            'due_at': due_at,
            'reason': 'ACTION_PERSIST_FAILED',
        })
        if not self._persist(persist, rollback):
            return 'unrecovered'
        if not self._schedule_retry_at(action_id, next_attempt, due_at):
            logger.error(
                'ActionQueueWorker persistence retry remains durable without Redis '
                'action_id=%s attempt=%s',
                action_id,
                next_attempt,
            )
        return 'retried'


def _live_action_handler(action: Any, *, idempotency_key: str) -> dict[str, Any]:
    """Default process adapter; only explicitly live action types may enter it."""
    from src.models.user_action import LIVE_EXECUTABLE_TYPES
    from src.services.user_action_service import UserActionService

    if action.action_type not in LIVE_EXECUTABLE_TYPES:
        raise NonRetryableActionError(ACTION_TYPE_NOT_EXECUTABLE)
    service = UserActionService()
    reconciled = service._reconcile_live_execution(action, action.user_id)
    if reconciled is not None:
        if reconciled.get('requires_manual_resolution'):
            # Preserve the truthful delivery state when the worker converts the
            # action to FAILED; retrying a PENDING SMTP attempt could duplicate
            # an email that the provider already accepted.
            action.result_data = reconciled
            raise NonRetryableActionError(ACTION_DELIVERY_REVIEW_REQUIRED)
        if not ActionQueueWorker._is_retryable_pre_contact(reconciled):
            if ActionQueueWorker._is_reconciled_delivery(reconciled):
                return {**reconciled, 'idempotency_key': idempotency_key}
            action.result_data = {
                **reconciled,
                'delivery_status': 'AMBIGUOUS',
                'requires_manual_resolution': True,
                'manual_confirmation_required': False,
                'reason': (
                    reconciled.get('reason')
                    or 'Delivery reconciliation lacked explicit delivery evidence'
                ),
            }
            raise NonRetryableActionError(ACTION_DELIVERY_REVIEW_REQUIRED)

    from src.services.action_execution_policy import ActionExecutionPolicyService

    policy = ActionExecutionPolicyService().evaluate(action, action.user_id)
    if not policy.get('can_execute_live', False):
        if policy.get('blocked_reason') == 'operator_safety_stop':
            raise OperatorSafetyStopActive(EXTERNAL_ACTIONS)
        blocked_reason = policy.get('blocked_reason')
        error_code = POLICY_FAILURE_CODES.get(
            blocked_reason,
            ACTION_NOT_RETRYABLE,
        )
        if blocked_reason in {
            'missing_account_connection_consent',
            'missing_outreach_consent',
        }:
            ActionQueueWorker._set_pre_contact_failure(
                action,
                blocked_reason=blocked_reason,
                error_code=error_code,
            )
        raise NonRetryableActionError(
            error_code
        )
    try:
        result = service._run_live_executor(action, action.user_id)
    except OperatorSafetyStopActive:
        raise
    except Exception:
        reconciled = service._reconcile_live_execution(action, action.user_id)
        if reconciled is None:
            # SMTP writes PENDING before first provider contact and preserves it
            # as ambiguous after any contacted failure. No reconciled receipt
            # plus a now-revoked consent therefore proves this attempt stopped
            # before contact and must not be retried automatically.
            if action.action_type in {
                'SEND_VALIDATION_OUTREACH',
                'VALIDATION_OUTREACH',
                'SEND_MESSAGE',
                'SEND_OUTREACH',
            }:
                final_policy = ActionExecutionPolicyService().evaluate(
                    action,
                    action.user_id,
                )
                blocked_reason = final_policy.get('blocked_reason')
                if blocked_reason in {
                    'missing_account_connection_consent',
                    'missing_outreach_consent',
                }:
                    error_code = POLICY_FAILURE_CODES[blocked_reason]
                    ActionQueueWorker._set_pre_contact_failure(
                        action,
                        blocked_reason=blocked_reason,
                        error_code=error_code,
                    )
                    raise NonRetryableActionError(error_code)
            raise
        if reconciled.get('requires_manual_resolution'):
            action.result_data = reconciled
            raise NonRetryableActionError(ACTION_DELIVERY_REVIEW_REQUIRED)
        if ActionQueueWorker._is_retryable_pre_contact(reconciled):
            result = reconciled
        elif ActionQueueWorker._is_reconciled_delivery(reconciled):
            result = reconciled
        else:
            action.result_data = {
                **reconciled,
                'delivery_status': 'AMBIGUOUS',
                'requires_manual_resolution': True,
                'manual_confirmation_required': False,
                'reason': (
                    reconciled.get('reason')
                    or 'Delivery reconciliation lacked explicit delivery evidence'
                ),
            }
            raise NonRetryableActionError(ACTION_DELIVERY_REVIEW_REQUIRED)
    return {**result, 'idempotency_key': idempotency_key}


def main(argv: Optional[list[str]] = None) -> int:
    """Executable worker entry point for a separately deployed process."""
    parser = argparse.ArgumentParser(description='Process approved UserAction queue work')
    parser.add_argument('--once', action='store_true', help='Process at most one queue item')
    parser.add_argument('--max-jobs', type=int, help='Stop after this many queue items')
    parser.add_argument('--timeout', type=int, default=5, help='Redis BLPOP timeout in seconds')
    args = parser.parse_args(argv)
    if args.once and args.max_jobs is not None:
        parser.error('--once and --max-jobs cannot be used together')
    if args.timeout < 1:
        parser.error('--timeout must be at least 1')

    from src.main import app
    from src.models.assessment import db
    from src.models.user_action import LIVE_EXECUTABLE_TYPES, UserAction
    from src.services.user_action_service import UserActionService
    from src.utils.redis_client import get_redis_client

    redis_client = get_redis_client()
    if redis_client is None:
        raise SystemExit('Action queue worker requires a reachable Redis client')
    max_jobs = 1 if args.once else args.max_jobs
    with app.app_context():
        service = UserActionService()

        def recoverable_action_ids() -> list[int]:
            return [
                action_id
                for (action_id,) in (
                    db.session.query(UserAction.id)
                    .filter(
                        UserAction.approval_status == 'APPROVED',
                        UserAction.queued_at.is_not(None),
                        UserAction.is_stale.is_(False),
                        UserAction.action_type.in_(LIVE_EXECUTABLE_TYPES),
                    )
                    .order_by(UserAction.approved_at.asc(), UserAction.id.asc())
                    .limit(100)
                    .all()
                )
            ]

        def recoverable_retry_actions() -> list[UserAction]:
            return list(
                UserAction.query
                .filter(
                    UserAction.approval_status == 'EXECUTING',
                    UserAction.queued_at.is_not(None),
                    UserAction.action_type.in_(LIVE_EXECUTABLE_TYPES),
                )
                .order_by(UserAction.execution_started_at.asc(), UserAction.id.asc())
                .yield_per(100)
            )

        return ActionQueueWorker(redis_client).run_forever(
            handler=_live_action_handler,
            load_action=lambda action_id: db.session.get(UserAction, action_id),
            persist=db.session.commit,
            rollback=db.session.rollback,
            claim_action=service.claim_for_worker,
            verify_claim=service.verify_worker_claim,
            reconcile_action=lambda action: service._reconcile_live_execution(
                action,
                action.user_id,
            ),
            load_recoverable_action_ids=recoverable_action_ids,
            load_retry_actions=recoverable_retry_actions,
            max_jobs=max_jobs,
            timeout=args.timeout,
        )


if __name__ == '__main__':
    main()
