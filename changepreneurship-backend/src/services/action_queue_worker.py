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
from datetime import datetime
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)

QUEUE_KEY = 'changepreneurship:action_queue'
PROCESSING_KEY = 'changepreneurship:action_processing'
WORKER_LOCK_KEY = 'changepreneurship:action_worker_lock'
RETRY_KEY_PREFIX = 'changepreneurship:action_retry:'
MAX_RETRIES = 3  # Historical name; this is the maximum total attempts.
BACKOFF_SECONDS = [60, 120, 240]
# ponytail: global worker lock; replace with per-claim leases if parallel throughput matters.
WORKER_LOCK_TTL_SECONDS = 300

ActionHandler = Callable[..., dict[str, Any]]
ActionLoader = Callable[[int], Any]
Persistence = Callable[[], None]


class QueuePayload(dict):
    """Decoded queue payload retaining its exact Redis representation for ACKs."""

    def __init__(self, payload: dict[str, Any], raw: str):
        super().__init__(payload)
        self.raw = raw


class NonRetryableActionError(Exception):
    """Raised by a handler when retrying cannot change the outcome."""


class ActionQueueWorker:
    """Queue mechanics plus one-at-a-time, bounded action execution.

    The worker intentionally receives database and handler dependencies as
    callables.  That keeps the queue logic testable and prevents a queue
    message from selecting an executor or bypassing approval policy.
    """

    def __init__(self, redis_client=None):
        self._redis = redis_client
        self._worker_token = uuid.uuid4().hex
        self._lease_lost = threading.Event()
        self._heartbeat_stop = threading.Event()
        self._heartbeat: Optional[threading.Thread] = None

    def enqueue(self, action_id: int) -> bool:
        """Push an action onto the queue for its first (and only) attempt."""
        if not self._redis:
            logger.warning("ActionQueueWorker: Redis not connected, skipping enqueue")
            return False
        try:
            payload = json.dumps({'action_id': action_id, 'attempt': 1})
            self._redis.rpush(QUEUE_KEY, payload)
            logger.info("ActionQueueWorker: enqueued action_id=%s", action_id)
            return True
        except Exception as exc:
            logger.error("ActionQueueWorker enqueue failed: %s", exc)
            return False

    def dequeue(self, timeout: int = 5) -> Optional[dict[str, int]]:
        """Claim one job into the processing queue, returning its JSON payload."""
        if not self._redis:
            return None
        try:
            data = self._redis.brpoplpush(QUEUE_KEY, PROCESSING_KEY, timeout=timeout)
            if data:
                if isinstance(data, bytes):
                    data = data.decode('utf-8')
                payload = json.loads(data)
                if not isinstance(payload, dict):
                    raise ValueError('queue payload must be an object')
                return QueuePayload(payload, data)
        except Exception as exc:
            logger.error("ActionQueueWorker dequeue failed: %s", exc)
        return None

    def acknowledge(self, payload: dict[str, int]) -> bool:
        """Remove a completed claim only after its durable outcome is recorded."""
        if not self._redis:
            return False
        raw = getattr(payload, 'raw', json.dumps(payload))
        try:
            return bool(self._redis.lrem(PROCESSING_KEY, 1, raw))
        except Exception as exc:
            logger.error('ActionQueueWorker acknowledgement failed: %s', exc)
            return False

    def recover_inflight(
        self,
        *,
        load_action: ActionLoader,
        persist: Persistence,
        rollback: Optional[Persistence] = None,
    ) -> int:
        """Recover claims left by a dead worker without losing final attempts."""
        if not self._redis:
            return 0
        recovered = 0
        try:
            payloads = self._redis.lrange(PROCESSING_KEY, 0, -1)
        except Exception as exc:
            logger.error('ActionQueueWorker could not inspect inflight work: %s', exc)
            return 0

        for raw in payloads:
            if isinstance(raw, bytes):
                raw = raw.decode('utf-8')
            try:
                payload = json.loads(raw)
                action_id = int(payload['action_id'])
                attempt = int(payload['attempt'])
                if action_id < 1 or not 1 <= attempt <= MAX_RETRIES:
                    raise ValueError('out-of-range queue payload')
                if attempt < MAX_RETRIES:
                    moved = self._redis.eval(
                        """
                        if redis.call('lrem', KEYS[1], 1, ARGV[1]) == 1 then
                            redis.call('rpush', KEYS[2], ARGV[2])
                            return 1
                        end
                        return 0
                        """,
                        2,
                        PROCESSING_KEY,
                        QUEUE_KEY,
                        raw,
                        json.dumps({'action_id': action_id, 'attempt': attempt + 1}),
                    )
                    recovered += int(bool(moved))
                    continue

                action = load_action(action_id)
                if action is None:
                    logger.error('ActionQueueWorker cannot fail missing final claim action_id=%s', action_id)
                    continue
                if getattr(action, 'approval_status', None) in {'EXECUTED', 'FAILED', 'CANCELLED'}:
                    recovered += int(self.acknowledge(QueuePayload(payload, raw)))
                    continue
                if getattr(action, 'approval_status', None) == 'APPROVED' and not action.transition(
                    'EXECUTING', actor='action_queue_worker', data={'attempt': attempt, 'recovered': True},
                ):
                    logger.error('ActionQueueWorker cannot claim final recovery action_id=%s', action_id)
                    continue
                if getattr(action, 'approval_status', None) != 'EXECUTING':
                    logger.error('ActionQueueWorker cannot fail final recovery action_id=%s', action_id)
                    continue
                reason = 'Worker stopped before final attempt completed; manual review required'
                action.failure_reason = reason
                action.execution_finished_at = datetime.utcnow()
                if not action.transition('FAILED', actor='action_queue_worker', data={
                    'attempt': attempt,
                    'reason': reason,
                    'recovered': True,
                }):
                    logger.error('ActionQueueWorker cannot mark final recovery action_id=%s failed', action_id)
                    continue
                if not self._persist(persist, rollback):
                    logger.error('ActionQueueWorker preserved final recovery claim action_id=%s', action_id)
                    continue
                recovered += int(self.acknowledge(QueuePayload(payload, raw)))
            except Exception as exc:
                logger.error('ActionQueueWorker could not recover inflight payload: %s', exc)
        return recovered

    def _acquire_worker_lock(self) -> bool:
        try:
            return bool(self._redis.set(
                WORKER_LOCK_KEY,
                self._worker_token,
                nx=True,
                ex=WORKER_LOCK_TTL_SECONDS,
            ))
        except Exception as exc:
            logger.error('ActionQueueWorker could not acquire worker lock: %s', exc)
            return False

    def _refresh_worker_lock(self) -> bool:
        try:
            return bool(self._redis.eval(
                """
                if redis.call('get', KEYS[1]) == ARGV[1] then
                    return redis.call('expire', KEYS[1], ARGV[2])
                end
                return 0
                """,
                1,
                WORKER_LOCK_KEY,
                self._worker_token,
                WORKER_LOCK_TTL_SECONDS,
            ))
        except Exception as exc:
            logger.error('ActionQueueWorker could not refresh worker lock: %s', exc)
            return False

    def _release_worker_lock(self) -> None:
        try:
            self._redis.eval(
                """
                if redis.call('get', KEYS[1]) == ARGV[1] then
                    return redis.call('del', KEYS[1])
                end
                return 0
                """,
                1,
                WORKER_LOCK_KEY,
                self._worker_token,
            )
        except Exception:
            logger.exception('ActionQueueWorker could not release worker lock')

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
        delay = BACKOFF_SECONDS[min(attempt - 1, len(BACKOFF_SECONDS) - 1)]
        try:
            payload = json.dumps({'action_id': action_id, 'attempt': attempt})
            self._redis.zadd(
                f'{RETRY_KEY_PREFIX}scheduled',
                {payload: time.time() + delay},
            )
            logger.info(
                "ActionQueueWorker: action_id=%s requeued for attempt=%s in %ds",
                action_id, attempt, delay,
            )
            return True
        except Exception as exc:
            logger.error("ActionQueueWorker requeue failed: %s", exc)
            return False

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
                pipe.rpush(QUEUE_KEY, payload)
                pipe.zrem(f'{RETRY_KEY_PREFIX}scheduled', payload)
            pipe.execute()
            return len(due)
        except Exception as exc:
            logger.error("ActionQueueWorker flush_due_retries failed: %s", exc)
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
        timeout: int = 5,
    ) -> str:
        """Process at most one queued item.

        Returns ``idle``, ``invalid``, ``missing``, ``skipped``, ``retried``,
        ``failed``, or ``executed``.  A handler is only called for an
        APPROVED action (or its own retry in EXECUTING state), never for a
        cancelled or already-completed action.
        """
        payload = self.dequeue(timeout=timeout)
        if payload is None:
            return 'idle'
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
        if status == 'APPROVED' and getattr(action, 'is_stale', False):
            return self._finish(payload, 'skipped')
        if status == 'APPROVED':
            if not action.transition('EXECUTING', actor='action_queue_worker', data={
                'attempt': attempt,
                'idempotency_key': self._idempotency_key(action_id),
            }):
                return self._finish(payload, 'skipped')
            if not self._persist(persist, rollback):
                return self._finish(payload, self._recover_persistence_failure(action_id, attempt))
        elif status == 'EXECUTING':
            if not self._is_worker_owned(action) or self._has_newer_retry(action, attempt):
                return self._finish(payload, 'skipped')
        else:
            return self._finish(payload, 'skipped')

        try:
            result = handler(action, idempotency_key=self._idempotency_key(action_id))
            if not isinstance(result, dict):
                raise TypeError('action handler must return a dictionary')
            if getattr(action, 'approval_status', None) != 'EXECUTING':
                raise RuntimeError('action handler changed its lifecycle state')
            action.result_data = result
            action.execution_finished_at = datetime.utcnow()
            if not action.transition('EXECUTED', actor='action_queue_worker', data={
                'attempt': attempt,
                'idempotency_key': self._idempotency_key(action_id),
            }):
                raise RuntimeError('cannot transition queued action to EXECUTED')
            if not self._persist(persist, rollback):
                return self._finish(payload, self._recover_persistence_failure(action_id, attempt))
            return self._finish(payload, 'executed')
        except NonRetryableActionError as exc:
            return self._finish(payload, self._fail(action_id, action, attempt, str(exc), persist, rollback))
        except Exception as exc:
            logger.exception('ActionQueueWorker handler failed action_id=%s attempt=%s', action_id, attempt)
            if attempt >= MAX_RETRIES:
                return self._finish(
                    payload,
                    self._fail(action_id, action, attempt, self._safe_error(exc), persist, rollback),
                )
            next_attempt = attempt + 1
            self._append_audit(action, 'RETRY_SCHEDULED', {
                'attempt': next_attempt,
                'reason': self._safe_error(exc),
            })
            if not self._persist(persist, rollback):
                return self._finish(payload, self._recover_persistence_failure(action_id, attempt))
            if self.requeue_with_backoff(action_id, next_attempt):
                return self._finish(payload, 'retried')
            return self._finish(payload, self._fail(
                action_id,
                action,
                next_attempt,
                'Unable to schedule bounded retry',
                persist,
                rollback,
            ))

    def run_forever(
        self,
        *,
        handler: ActionHandler,
        load_action: ActionLoader,
        persist: Persistence,
        rollback: Optional[Persistence] = None,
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
            self.recover_inflight(load_action=load_action, persist=persist, rollback=rollback)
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
                    timeout=timeout,
                )
                if outcome == 'idle':
                    if max_jobs is not None:
                        break
                    continue
                handled += 1
            return handled
        finally:
            self._stop_heartbeat()
            self._release_worker_lock()

    @staticmethod
    def _idempotency_key(action_id: int) -> str:
        return f'user-action:{action_id}'

    @staticmethod
    def _safe_error(exc: Exception) -> str:
        return f'{type(exc).__name__}: {str(exc)[:300]}'

    def _finish(self, payload: dict[str, int], outcome: str) -> str:
        """ACK only after the job reached a terminal or separately durable state."""
        if outcome != 'unrecovered':
            self.acknowledge(payload)
        return 'failed' if outcome == 'unrecovered' else outcome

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
    def _is_worker_owned(action: Any) -> bool:
        return any(
            entry.get('event') == 'EXECUTING'
            and entry.get('by') == 'action_queue_worker'
            for entry in (getattr(action, 'audit_trail', None) or [])
            if isinstance(entry, dict)
        )

    @staticmethod
    def _has_newer_retry(action: Any, attempt: int) -> bool:
        for entry in getattr(action, 'audit_trail', None) or []:
            if not isinstance(entry, dict) or entry.get('event') != 'RETRY_SCHEDULED':
                continue
            try:
                if int((entry.get('data') or {}).get('attempt', 0)) > attempt:
                    return True
            except (TypeError, ValueError):
                continue
        return False

    @staticmethod
    def _persist(persist: Persistence, rollback: Optional[Persistence]) -> bool:
        try:
            persist()
            return True
        except Exception:
            logger.exception('ActionQueueWorker could not persist action state')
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
                    return self._recover_persistence_failure(action_id, attempt)
        return 'failed'

    def _recover_persistence_failure(self, action_id: int, attempt: int) -> str:
        """Keep a processing claim available when its database write fails."""
        if attempt < MAX_RETRIES and self.requeue_with_backoff(action_id, attempt + 1):
            return 'retried'
        logger.error(
            'ActionQueueWorker preserved final claim action_id=%s attempt=%s after persistence failure',
            action_id, attempt,
        )
        return 'unrecovered'


def _live_action_handler(action: Any, *, idempotency_key: str) -> dict[str, Any]:
    """Default process adapter; only explicitly live action types may enter it."""
    from src.models.user_action import LIVE_EXECUTABLE_TYPES
    from src.services.user_action_service import UserActionService

    if action.action_type not in LIVE_EXECUTABLE_TYPES:
        raise NonRetryableActionError(
            f'{action.action_type} is not registered for live queue execution'
        )
    service = UserActionService()
    reconciled = service._reconcile_live_execution(action, action.user_id)
    if reconciled is not None:
        if reconciled.get('requires_manual_resolution'):
            raise NonRetryableActionError(reconciled['reason'])
        return {**reconciled, 'idempotency_key': idempotency_key}

    from src.services.action_execution_policy import ActionExecutionPolicyService

    policy = ActionExecutionPolicyService().evaluate(action, action.user_id)
    if not policy.get('can_execute_live', False):
        raise NonRetryableActionError(
            f'Live execution is no longer permitted: {policy.get("blocked_reason", "policy_denied")}'
        )
    result = service._run_live_executor(action, action.user_id)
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
    from src.models.user_action import UserAction
    from src.utils.redis_client import get_redis_client

    redis_client = get_redis_client()
    if redis_client is None:
        raise SystemExit('Action queue worker requires a reachable Redis client')
    max_jobs = 1 if args.once else args.max_jobs
    with app.app_context():
        return ActionQueueWorker(redis_client).run_forever(
            handler=_live_action_handler,
            load_action=lambda action_id: db.session.get(UserAction, action_id),
            persist=db.session.commit,
            rollback=db.session.rollback,
            max_jobs=max_jobs,
            timeout=args.timeout,
        )


if __name__ == '__main__':
    main()
