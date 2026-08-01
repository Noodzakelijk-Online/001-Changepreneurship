import logging
import threading
from datetime import datetime

import pytest

import src.services.action_queue_worker as queue_module
from src.services.action_queue_worker import (
    ACTION_EXECUTION_FAILED, ACTION_NOT_RETRYABLE,
    ActionQueueWorker, MAX_RETRIES, PROCESSING_KEY, QUEUE_KEY, RETRY_KEY_PREFIX,
    WORKER_HEARTBEAT_KEY, WORKER_LOCK_KEY,
    NonRetryableActionError, _live_action_handler,
)


class FakeRedis:
    def __init__(self):
        self.queue = []
        self.processing = []
        self.scheduled = {}
        self.values = {}
        self.eval_lock = threading.Lock()

    def rpush(self, key, payload):
        if key == QUEUE_KEY:
            self.queue.append(payload)
        else:
            raise AssertionError(key)

    def lpush(self, key, payload):
        if key == QUEUE_KEY:
            self.queue.insert(0, payload)
        else:
            raise AssertionError(key)

    def blpop(self, key, timeout):
        assert key == QUEUE_KEY
        return (key, self.queue.pop(0)) if self.queue else None

    def brpoplpush(self, source, destination, timeout):
        assert source == QUEUE_KEY
        assert destination == PROCESSING_KEY
        if not self.queue:
            return None
        payload = self.queue.pop()
        self.processing.insert(0, payload)
        return payload

    def lrem(self, key, count, payload):
        assert key == PROCESSING_KEY
        assert count == 1
        try:
            self.processing.remove(payload)
        except ValueError:
            return 0
        return 1

    def lrange(self, key, start, end):
        assert start == 0 and end == -1
        if key == PROCESSING_KEY:
            return list(self.processing)
        if key == QUEUE_KEY:
            return list(self.queue)
        raise AssertionError(key)

    def set(self, key, value, nx=False, ex=None):
        assert key in {WORKER_LOCK_KEY, WORKER_HEARTBEAT_KEY} and ex
        if key == WORKER_HEARTBEAT_KEY:
            assert nx is False
            self.values[key] = value
            return True
        assert nx is True
        if key in self.values:
            return False
        self.values[key] = value
        return True

    def get(self, key):
        return self.values.get(key)

    def eval(self, script, keys, *args):
        if keys == 3:
            queue_key, processing_key, scheduled_key, payload = args
            assert queue_key == QUEUE_KEY
            assert processing_key == PROCESSING_KEY
            assert scheduled_key == f'{RETRY_KEY_PREFIX}scheduled'
            with self.eval_lock:
                if (
                    payload in self.queue
                    or payload in self.processing
                    or payload in self.scheduled
                ):
                    return 1
                self.queue.insert(0, payload)
                return 2
        if keys == 2 and args[0] == PROCESSING_KEY:
            processing_key, target, raw, replacement = args
            assert processing_key == PROCESSING_KEY
            if raw not in self.processing:
                return 0
            self.processing.remove(raw)
            self.lpush(target, replacement)
            return 1
        assert keys == 2
        key, heartbeat_key, token, *_ttl = args
        assert key == WORKER_LOCK_KEY and heartbeat_key == WORKER_HEARTBEAT_KEY
        if self.values.get(key) != token:
            return 0
        if 'expire' in script:
            self.values[heartbeat_key] = token
            return 1
        self.values.pop(key, None)
        self.values.pop(heartbeat_key, None)
        return 1

    def zadd(self, key, entries):
        assert key == f'{RETRY_KEY_PREFIX}scheduled'
        self.scheduled.update(entries)

    def zrangebyscore(self, key, minimum, maximum):
        assert key == f'{RETRY_KEY_PREFIX}scheduled'
        return [payload for payload, score in self.scheduled.items() if score <= maximum]

    def zscore(self, key, payload):
        assert key == f'{RETRY_KEY_PREFIX}scheduled'
        return self.scheduled.get(payload)

    def zrem(self, key, payload):
        assert key == f'{RETRY_KEY_PREFIX}scheduled'
        self.scheduled.pop(payload, None)

    def llen(self, key):
        assert key == QUEUE_KEY
        return len(self.queue)

    def pipeline(self):
        return self

    def execute(self):
        return []


class FakeAction:
    _transitions = {
        'APPROVED': {'EXECUTING'},
        'EXECUTING': {'EXECUTED', 'FAILED'},
        'EXECUTED': set(),
        'FAILED': set(),
        'CANCELLED': set(),
    }

    def __init__(self, action_id=7, status='APPROVED'):
        self.id = action_id
        self.user_id = 11
        self.action_type = 'SANDBOX_OUTREACH'
        self.approval_status = status
        self.audit_trail = []
        self.result_data = None
        self.failure_reason = None
        self.execution_finished_at = None
        self.is_stale = False
        self.queued_at = object()

    def transition(self, status, actor='system', data=None):
        if status not in self._transitions.get(self.approval_status, set()):
            return False
        self.approval_status = status
        self.audit_trail.append({'event': status, 'by': actor, 'data': data or {}})
        return True


def test_queue_worker_retries_due_actions_once_with_backoff(monkeypatch):
    redis = FakeRedis()
    worker = ActionQueueWorker(redis)
    clock = {'now': 1_000}
    monkeypatch.setattr(queue_module.time, 'time', lambda: clock['now'])

    assert worker.enqueue(7) is True
    assert worker.queue_size() == 1
    assert worker.dequeue() == {'action_id': 7, 'attempt': 1}

    assert worker.requeue_with_backoff(7, attempt=2) is True
    assert worker.flush_due_retries() == 0

    clock['now'] = 1_121
    assert worker.flush_due_retries() == 1
    assert worker.dequeue() == {'action_id': 7, 'attempt': 2}
    assert worker.requeue_with_backoff(7, attempt=MAX_RETRIES + 1) is False


def test_queue_uses_real_redis_fifo_semantics():
    redis = FakeRedis()
    worker = ActionQueueWorker(redis)

    assert worker.enqueue(7)
    assert worker.enqueue(8)
    assert worker.dequeue(timeout=0) == {'action_id': 7, 'attempt': 1}
    assert worker.dequeue(timeout=0) == {'action_id': 8, 'attempt': 1}


def test_ensure_enqueued_deduplicates_queue_and_processing_notices():
    redis = FakeRedis()
    worker = ActionQueueWorker(redis)
    payload = '{"action_id": 7, "attempt": 1}'

    assert worker.ensure_enqueued(7)
    assert worker.ensure_enqueued(7)
    assert redis.queue == [payload]

    redis.processing.append(redis.queue.pop())
    assert worker.ensure_enqueued(7)
    assert redis.queue == []
    assert redis.processing == [payload]


def test_ensure_enqueued_is_atomic_under_concurrent_notifiers():
    class RacingRedis(FakeRedis):
        def __init__(self):
            super().__init__()
            self.inspection_barrier = threading.Barrier(2)

        def lrange(self, key, start, end):
            result = super().lrange(key, start, end)
            if key == QUEUE_KEY and not result:
                self.inspection_barrier.wait(timeout=1)
            return result

    redis = RacingRedis()
    worker = ActionQueueWorker(redis)
    results = []
    threads = [
        threading.Thread(
            target=lambda: results.append(worker.ensure_enqueued(7)),
            daemon=True,
        )
        for _ in range(2)
    ]

    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=2)

    assert not any(thread.is_alive() for thread in threads)
    assert results == [True, True]
    assert redis.queue == ['{"action_id": 7, "attempt": 1}']


def test_malformed_claims_are_removed_from_processing():
    redis = FakeRedis()
    worker = ActionQueueWorker(redis)
    redis.rpush(QUEUE_KEY, 'not-json')

    assert worker.run_once(
        handler=lambda *_args, **_kwargs: pytest.fail('handler must not run'),
        load_action=lambda _action_id: pytest.fail('loader must not run'),
        persist=lambda: None,
        timeout=0,
    ) == 'invalid'
    assert redis.processing == []

    redis.processing.append('still-not-json')
    assert worker.recover_inflight(
        load_action=lambda _action_id: pytest.fail('loader must not run'),
        persist=lambda: None,
    ) == 1
    assert redis.processing == []

    redis.processing.append('{"action_id": 999, "attempt": 3}')
    assert worker.recover_inflight(
        load_action=lambda _action_id: None,
        persist=lambda: None,
    ) == 1
    assert redis.processing == []


def test_recover_inflight_preserves_a_valid_claim_when_action_loading_fails():
    redis = FakeRedis()
    worker = ActionQueueWorker(redis)
    raw = '{"action_id": 7, "attempt": 3}'
    redis.processing.append(raw)
    rollbacks = []

    def unavailable_loader(_action_id):
        raise RuntimeError('database unavailable')

    assert worker.recover_inflight(
        load_action=unavailable_loader,
        persist=lambda: None,
        rollback=lambda: rollbacks.append('rolled back'),
    ) == 0
    assert redis.processing == [raw]
    assert redis.queue == []
    assert rollbacks == ['rolled back']


def test_recover_inflight_preserves_a_valid_claim_when_atomic_requeue_fails(
    monkeypatch,
):
    redis = FakeRedis()
    worker = ActionQueueWorker(redis)
    raw = '{"action_id": 7, "attempt": 1}'
    redis.processing.append(raw)

    action = FakeAction(status='EXECUTING')

    def unavailable_redis(*_args, **_kwargs):
        raise RuntimeError('redis unavailable')

    monkeypatch.setattr(redis, 'zadd', unavailable_redis)

    assert worker.recover_inflight(
        load_action=lambda _action_id: action,
        persist=lambda: None,
    ) == 0
    assert redis.processing == [raw]
    assert redis.queue == []


def test_queue_worker_fails_closed_without_redis():
    worker = ActionQueueWorker()

    assert worker.enqueue(7) is False
    assert worker.dequeue() is None
    assert worker.requeue_with_backoff(7, attempt=1) is False
    assert worker.flush_due_retries() == 0
    assert worker.queue_size() == 0


def test_run_once_executes_approved_action_once_with_stable_idempotency_key():
    redis = FakeRedis()
    action = FakeAction()
    worker = ActionQueueWorker(redis)
    persisted = []
    calls = []

    assert worker.enqueue(action.id)

    def handler(received, *, idempotency_key):
        calls.append((received, idempotency_key))
        return {'provider_receipt': 'ok'}

    assert worker.run_once(
        handler=handler,
        load_action=lambda action_id: action if action_id == action.id else None,
        persist=lambda: persisted.append(action.approval_status),
        timeout=0,
    ) == 'executed'
    assert action.approval_status == 'EXECUTED'
    assert action.result_data == {'provider_receipt': 'ok'}
    assert calls == [(action, 'user-action:7')]
    assert persisted == ['EXECUTING', 'EXECUTED']
    assert [entry['event'] for entry in action.audit_trail] == ['EXECUTING', 'EXECUTED']


def test_atomic_claim_loss_skips_cancelled_action_before_handler():
    redis = FakeRedis()
    action = FakeAction()
    worker = ActionQueueWorker(redis)
    calls = []
    assert worker.enqueue(action.id)

    def lose_claim(_action_id, _attempt, _idempotency_key, _claim_token):
        action.approval_status = 'CANCELLED'
        return None

    assert worker.run_once(
        handler=lambda *_args, **_kwargs: calls.append('sent'),
        load_action=lambda _action_id: action,
        claim_action=lose_claim,
        persist=lambda: None,
        timeout=0,
    ) == 'skipped'
    assert calls == []
    assert action.approval_status == 'CANCELLED'


def test_mapped_approved_action_requires_atomic_claimer(app):
    from src.models.assessment import User, db
    from src.models.user_action import UserAction

    with app.app_context():
        user = User(
            username='mapped-action-claimer-required',
            email='mapped-action-claimer-required@example.com',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        action = UserAction(
            user_id=user.id,
            action_type='SANDBOX_OUTREACH',
            approval_status='APPROVED',
            queued_at=datetime.utcnow(),
            is_stale=False,
        )
        db.session.add(action)
        db.session.commit()

        redis = FakeRedis()
        worker = ActionQueueWorker(redis)
        calls = []
        assert worker.enqueue(action.id)

        assert worker.run_once(
            handler=lambda *_args, **_kwargs: calls.append('sent'),
            load_action=lambda action_id: db.session.get(UserAction, action_id),
            persist=lambda: pytest.fail(
                'mapped action must not use the non-atomic persistence fallback'
            ),
            rollback=db.session.rollback,
            timeout=0,
        ) == 'failed'

        db.session.expire_all()
        persisted = db.session.get(UserAction, action.id)
        assert persisted.approval_status == 'APPROVED'
        assert calls == []
        assert redis.processing == [
            f'{{"action_id": {action.id}, "attempt": 1}}',
        ]


def test_database_sweep_recovers_a_lost_enqueue():
    class OnceFailingRedis(FakeRedis):
        def __init__(self):
            super().__init__()
            self.fail_next_push = True

        def lpush(self, key, payload):
            if self.fail_next_push:
                self.fail_next_push = False
                raise RuntimeError('temporary Redis failure')
            return super().lpush(key, payload)

    redis = OnceFailingRedis()
    worker = ActionQueueWorker(redis)
    action = FakeAction()
    calls = []

    assert worker.enqueue(action.id) is False
    assert worker.run_forever(
        handler=lambda *_args, **_kwargs: calls.append(action.id) or {'provider_receipt': 'ok'},
        load_action=lambda _action_id: action,
        load_recoverable_action_ids=lambda: [action.id],
        persist=lambda: None,
        max_jobs=1,
        timeout=0,
    ) == 1
    assert calls == [action.id]
    assert action.approval_status == 'EXECUTED'


def test_database_sweep_reconstructs_exact_retry_after_redis_loss(monkeypatch):
    redis = FakeRedis()
    worker = ActionQueueWorker(redis)
    action = FakeAction(status='EXECUTING')
    action.audit_trail = [
        {
            'event': 'EXECUTING',
            'by': 'action_queue_worker',
            'data': {'attempt': 1, 'claim_token': 'lost-worker'},
        },
        {
            'event': 'RETRY_SCHEDULED',
            'at': '1970-01-01T00:16:40',
            'by': 'action_queue_worker',
            'data': {'attempt': 2, 'due_at': 1_120.0},
        },
    ]
    clock = {'now': 1_000}
    monkeypatch.setattr(queue_module.time, 'time', lambda: clock['now'])

    assert worker.sweep_scheduled_retries(lambda: [action]) == 1
    assert redis.scheduled == {'{"action_id": 7, "attempt": 2}': 1_120.0}
    assert worker.sweep_scheduled_retries(lambda: [action]) == 0

    clock['now'] = 1_121
    assert worker.flush_due_retries() == 1
    assert worker.sweep_scheduled_retries(lambda: [action]) == 0
    assert redis.queue == ['{"action_id": 7, "attempt": 2}']


def test_database_sweep_ignores_stale_processing_retry_notice():
    redis = FakeRedis()
    worker = ActionQueueWorker(redis)
    action = FakeAction(status='EXECUTING')
    payload = '{"action_id": 7, "attempt": 2}'
    redis.processing.append(payload)
    action.audit_trail = [
        {
            'event': 'EXECUTING',
            'by': 'action_queue_worker',
            'data': {'attempt': 1, 'claim_token': 'lost-worker'},
        },
        {
            'event': 'RETRY_SCHEDULED',
            'by': 'action_queue_worker',
            'data': {'attempt': 2, 'due_at': 1_120.0},
        },
    ]

    assert worker.sweep_scheduled_retries(lambda: [action]) == 1
    assert redis.scheduled == {payload: 1_120.0}
    assert redis.processing == [payload]


def test_database_sweep_recovers_bare_claim_at_the_same_attempt():
    redis = FakeRedis()
    worker = ActionQueueWorker(redis)
    action = FakeAction(status='EXECUTING')
    action.audit_trail = [
        {
            'event': 'EXECUTING',
            'by': 'action_queue_worker',
            'data': {'attempt': 1, 'claim_token': 'lost-worker'},
        },
    ]
    persisted = []

    assert worker.sweep_scheduled_retries(
        lambda: [action],
        persist=lambda: persisted.append(action.audit_trail[-1]['event']),
        reconcile_action=lambda _action: None,
        allow_implicit_precontact_recovery=True,
    ) == 1

    payload = '{"action_id": 7, "attempt": 1}'
    assert persisted == ['RETRY_SCHEDULED']
    assert action.audit_trail[-1]['data']['attempt'] == 1
    assert action.audit_trail[-1]['data']['recovered'] is True
    assert redis.scheduled == {
        payload: action.audit_trail[-1]['data']['due_at'],
    }


def test_database_sweep_does_not_assume_custom_handler_stopped_precontact():
    redis = FakeRedis()
    worker = ActionQueueWorker(redis)
    action = FakeAction(status='EXECUTING')
    action.audit_trail = [
        {
            'event': 'EXECUTION_CLAIMED',
            'data': {'attempt': 1, 'claim_token': 'lost-custom-worker'},
        },
    ]

    assert worker.sweep_scheduled_retries(
        lambda: [action],
        persist=lambda: None,
        reconcile_action=lambda _action: None,
    ) == 0

    assert action.approval_status == 'FAILED'
    assert action.result_data['requires_manual_resolution'] is True
    assert redis.scheduled == {}


def test_unknown_custom_reconciliation_is_not_treated_as_delivered():
    redis = FakeRedis()
    worker = ActionQueueWorker(redis)
    action = FakeAction(status='EXECUTING')
    action.audit_trail = [
        {
            'event': 'EXECUTION_CLAIMED',
            'data': {'attempt': 1, 'claim_token': 'prior-worker'},
        },
        {
            'event': 'RETRY_SCHEDULED',
            'data': {'attempt': 1, 'due_at': 1_000.0},
        },
    ]
    calls = []
    redis.rpush(QUEUE_KEY, '{"action_id": 7, "attempt": 1}')

    assert worker.run_once(
        handler=lambda *_args, **_kwargs: calls.append('sent'),
        load_action=lambda _action_id: action,
        persist=lambda: None,
        reconcile_action=lambda _action: {
            'delivery_status': 'FAILED',
            'provider_contacted': False,
        },
        timeout=0,
    ) == 'failed'

    assert action.approval_status == 'EXECUTING'
    assert calls == []
    assert redis.processing == ['{"action_id": 7, "attempt": 1}']


@pytest.mark.parametrize(('reconciled_kind', 'expected_status'), [
    ('delivered', 'EXECUTED'),
    ('ambiguous', 'FAILED'),
])
def test_database_sweep_honors_reconciliation_before_existing_retry(
    reconciled_kind,
    expected_status,
):
    redis = FakeRedis()
    worker = ActionQueueWorker(redis)
    action = FakeAction(status='EXECUTING')
    action.audit_trail = [
        {
            'event': 'EXECUTION_CLAIMED',
            'data': {'attempt': 1, 'claim_token': 'lost-worker'},
        },
        {
            'event': 'RETRY_SCHEDULED',
            'data': {'attempt': 2, 'due_at': 1_120.0},
        },
    ]
    retry_payload = '{"action_id": 7, "attempt": 2}'
    redis.scheduled[retry_payload] = 1_120.0
    reconciled = (
        {'reconciled_delivery': True, 'provider_receipt': 'sent-once'}
        if reconciled_kind == 'delivered'
        else {
            'delivery_status': 'AMBIGUOUS',
            'requires_manual_resolution': True,
            'reason': 'provider outcome unknown',
        }
    )

    assert worker.sweep_scheduled_retries(
        lambda: [action],
        persist=lambda: None,
        reconcile_action=lambda _action: reconciled,
    ) == 0

    assert action.approval_status == expected_status
    assert redis.scheduled == {}


def test_database_sweep_replaces_consumed_attempt_with_precontact_same_attempt():
    redis = FakeRedis()
    worker = ActionQueueWorker(redis)
    action = FakeAction(status='EXECUTING')
    action.audit_trail = [
        {
            'event': 'EXECUTION_CLAIMED',
            'data': {'attempt': 1, 'claim_token': 'lost-worker'},
        },
        {
            'event': 'RETRY_SCHEDULED',
            'data': {'attempt': 2, 'due_at': 1_120.0},
        },
    ]
    redis.scheduled['{"action_id": 7, "attempt": 2}'] = 1_120.0
    precontact = {
        'delivery_status': 'FAILED_PRE_CONTACT',
        'provider_contacted': False,
        'requires_manual_resolution': False,
        'retryable_pre_contact': True,
    }

    assert worker.sweep_scheduled_retries(
        lambda: [action],
        persist=lambda: None,
        reconcile_action=lambda _action: precontact,
    ) == 1

    assert action.approval_status == 'EXECUTING'
    assert action.audit_trail[-1]['event'] == 'RETRY_SCHEDULED'
    assert action.audit_trail[-1]['data']['attempt'] == 1
    assert list(redis.scheduled) == ['{"action_id": 7, "attempt": 1}']


@pytest.mark.parametrize('takeover', ['redis_lease', 'durable_claim'])
def test_stale_worker_is_fenced_before_external_dispatch(takeover):
    redis = FakeRedis()
    predecessor = ActionQueueWorker(redis)
    successor = ActionQueueWorker(redis)
    action = FakeAction()
    calls = []

    assert predecessor._acquire_worker_lock()
    assert predecessor.enqueue(action.id)

    def claim(_action_id, attempt, idempotency_key, claim_token):
        assert claim_token == predecessor._worker_token
        assert action.transition('EXECUTING', actor='action_queue_worker', data={
            'attempt': attempt,
            'idempotency_key': idempotency_key,
            'claim_token': claim_token,
        })
        if takeover == 'redis_lease':
            redis.values[WORKER_LOCK_KEY] = successor._worker_token
        else:
            action.audit_trail.append({
                'event': 'EXECUTION_CLAIMED',
                'by': 'action_queue_worker',
                'data': {
                    'attempt': attempt,
                    'claim_token': successor._worker_token,
                },
            })
        return action

    outcome = predecessor.run_once(
        handler=lambda *_args, **_kwargs: calls.append('sent'),
        load_action=lambda _action_id: action,
        claim_action=claim,
        verify_claim=lambda _action_id, attempt, token: (
            action
            if predecessor._claim_matches(action, attempt, token)
            else None
        ),
        persist=lambda: None,
        timeout=0,
    )

    assert outcome == 'fenced'
    assert calls == []
    assert redis.processing == ['{"action_id": 7, "attempt": 1}']
    predecessor._release_worker_lock()


def test_run_once_retries_then_finishes_without_repeating_transition_audit(
    monkeypatch,
    caplog,
):
    redis = FakeRedis()
    action = FakeAction()
    worker = ActionQueueWorker(redis)
    clock = {'now': 1_000}
    monkeypatch.setattr(queue_module.time, 'time', lambda: clock['now'])
    attempts = []

    assert worker.enqueue(action.id)

    def handler(_action, *, idempotency_key):
        attempts.append(idempotency_key)
        if len(attempts) == 1:
            raise RuntimeError('temporary provider error')
        return {'provider_receipt': 'ok'}

    dependencies = {
        'handler': handler,
        'load_action': lambda _action_id: action,
        'persist': lambda: None,
        'timeout': 0,
    }
    with caplog.at_level(
        logging.ERROR,
        logger='src.services.action_queue_worker',
    ):
        assert worker.run_once(**dependencies) == 'retried'
    assert action.approval_status == 'EXECUTING'
    assert [entry['event'] for entry in action.audit_trail] == ['EXECUTING', 'RETRY_SCHEDULED']
    assert action.audit_trail[-1]['data']['reason'] == (
        f'{ACTION_EXECUTION_FAILED} (RuntimeError)'
    )
    assert 'temporary provider error' not in repr(action.audit_trail)
    assert 'temporary provider error' not in caplog.text
    assert 'RuntimeError' in caplog.text

    clock['now'] = 1_121
    assert worker.flush_due_retries() == 1
    assert worker.run_once(**dependencies) == 'executed'
    assert action.approval_status == 'EXECUTED'
    assert attempts == ['user-action:7', 'user-action:7']
    assert [entry['event'] for entry in action.audit_trail] == [
        'EXECUTING', 'RETRY_SCHEDULED', 'EXECUTION_CLAIMED', 'EXECUTED',
    ]


def test_run_once_skips_stale_approved_action_before_handler():
    redis = FakeRedis()
    action = FakeAction()
    action.is_stale = True
    worker = ActionQueueWorker(redis)
    calls = []

    assert worker.enqueue(action.id)
    assert worker.run_once(
        handler=lambda *_args, **_kwargs: calls.append('handler'),
        load_action=lambda _action_id: action,
        persist=lambda: None,
        timeout=0,
    ) == 'skipped'
    assert calls == []
    assert action.approval_status == 'APPROVED'


def test_run_once_recovers_post_handler_persistence_failure_with_same_idempotency_key(monkeypatch):
    redis = FakeRedis()
    action = FakeAction()
    worker = ActionQueueWorker(redis)
    clock = {'now': 1_000}
    monkeypatch.setattr(queue_module.time, 'time', lambda: clock['now'])
    calls = []
    commits = {'count': 0}

    assert worker.enqueue(action.id)

    def handler(_action, *, idempotency_key):
        calls.append(idempotency_key)
        return {'provider_receipt': 'ok'}

    def persist():
        commits['count'] += 1
        if commits['count'] == 2:
            raise RuntimeError('database temporarily unavailable')

    def rollback():
        action.approval_status = 'EXECUTING'

    dependencies = {
        'handler': handler,
        'load_action': lambda _action_id: action,
        'persist': persist,
        'rollback': rollback,
        'timeout': 0,
    }
    assert worker.run_once(**dependencies) == 'retried'
    assert list(redis.scheduled) == ['{"action_id": 7, "attempt": 2}']
    assert calls == ['user-action:7']

    clock['now'] = 1_121
    assert worker.flush_due_retries() == 1
    assert worker.run_once(**dependencies) == 'executed'
    assert calls == ['user-action:7', 'user-action:7']


def test_persistence_failure_reconciles_delivery_before_scheduling_retry():
    redis = FakeRedis()
    action = FakeAction()
    worker = ActionQueueWorker(redis)
    calls = {'handler': 0, 'persist': 0}
    receipt = {'reconciled_delivery': True, 'provider_receipt': 'sent-once'}

    def handler(_action, *, idempotency_key):
        calls['handler'] += 1
        return receipt

    def reconcile(_action):
        return receipt if calls['handler'] else None

    def persist():
        calls['persist'] += 1
        if calls['persist'] == 2:
            raise RuntimeError('final action commit unavailable')

    def rollback():
        action.approval_status = 'EXECUTING'
        action.result_data = None

    assert worker.enqueue(action.id)
    assert worker.run_once(
        handler=handler,
        load_action=lambda _action_id: action,
        reconcile_action=reconcile,
        persist=persist,
        rollback=rollback,
        timeout=0,
    ) == 'executed'

    assert calls['handler'] == 1
    assert action.approval_status == 'EXECUTED'
    assert action.result_data['provider_receipt'] == 'sent-once'
    assert redis.scheduled == {}


def test_live_handler_reconciles_provider_receipt_after_final_action_commit_fails(monkeypatch):
    """A sent delivery must become EXECUTED, not be sent again after a DB retry."""
    from src.services.action_execution_policy import ActionExecutionPolicyService
    from src.services.user_action_service import UserActionService
    import src.models.user_action as user_action_module

    redis = FakeRedis()
    action = FakeAction()
    worker = ActionQueueWorker(redis)
    clock = {'now': 1_000}
    receipt = {'provider_receipt': 'sent-once'}
    calls = {'reconcile': 0, 'execute': 0, 'persist': 0}

    monkeypatch.setattr(user_action_module, 'LIVE_EXECUTABLE_TYPES', {'SANDBOX_OUTREACH'})
    monkeypatch.setattr(
        ActionExecutionPolicyService,
        'evaluate',
        lambda *_args: {'can_execute_live': True},
    )

    def reconcile(*_args):
        calls['reconcile'] += 1
        return receipt if calls['execute'] else None

    def execute(*_args):
        calls['execute'] += 1
        return receipt

    monkeypatch.setattr(UserActionService, '_reconcile_live_execution', staticmethod(reconcile))
    monkeypatch.setattr(UserActionService, '_run_live_executor', execute)
    monkeypatch.setattr(queue_module.time, 'time', lambda: clock['now'])

    def persist():
        calls['persist'] += 1
        if calls['persist'] == 2:
            raise RuntimeError('final action commit unavailable')

    def rollback():
        action.approval_status = 'EXECUTING'
        action.result_data = None

    assert worker.enqueue(action.id)
    dependencies = {
        'handler': _live_action_handler,
        'load_action': lambda _action_id: action,
        'persist': persist,
        'rollback': rollback,
        'timeout': 0,
    }
    assert worker.run_once(**dependencies) == 'retried'
    assert calls['execute'] == 1

    clock['now'] = 1_121
    assert worker.flush_due_retries() == 1
    assert worker.run_once(**dependencies) == 'executed'
    assert calls['execute'] == 1
    assert action.approval_status == 'EXECUTED'
    assert action.result_data['provider_receipt'] == 'sent-once'


@pytest.mark.parametrize('attempt', [1, MAX_RETRIES])
def test_live_handler_precontact_result_retries_same_attempt(
    monkeypatch,
    attempt,
):
    from src.services.action_execution_policy import ActionExecutionPolicyService
    from src.services.user_action_service import UserActionService
    import src.models.user_action as user_action_module

    redis = FakeRedis()
    action = FakeAction()
    worker = ActionQueueWorker(redis)
    precontact = {
        'delivery_status': 'FAILED_PRE_CONTACT',
        'provider_contacted': False,
        'requires_manual_resolution': False,
        'retryable_pre_contact': True,
        'reason': 'provider contact did not begin',
    }
    reconciliations = iter([None, precontact])

    monkeypatch.setattr(
        user_action_module,
        'LIVE_EXECUTABLE_TYPES',
        {'SANDBOX_OUTREACH'},
    )
    monkeypatch.setattr(
        ActionExecutionPolicyService,
        'evaluate',
        lambda *_args: {'can_execute_live': True},
    )
    monkeypatch.setattr(
        UserActionService,
        '_reconcile_live_execution',
        staticmethod(lambda *_args: next(reconciliations)),
    )
    monkeypatch.setattr(
        UserActionService,
        '_run_live_executor',
        lambda *_args: (_ for _ in ()).throw(
            RuntimeError('stopped before provider contact')
        ),
    )
    redis.rpush(
        QUEUE_KEY,
        f'{{"action_id": 7, "attempt": {attempt}}}',
    )

    assert worker.run_once(
        handler=_live_action_handler,
        load_action=lambda _action_id: action,
        persist=lambda: None,
        timeout=0,
    ) == 'retried'

    assert action.approval_status == 'EXECUTING'
    assert action.audit_trail[-1]['event'] == 'RETRY_SCHEDULED'
    assert action.audit_trail[-1]['data']['attempt'] == attempt
    assert list(redis.scheduled) == [
        f'{{"action_id": 7, "attempt": {attempt}}}',
    ]


@pytest.mark.parametrize('attempt', [1, 2])
@pytest.mark.parametrize(('reconciled_kind', 'expected_status'), [
    ('delivered', 'EXECUTED'),
    ('ambiguous', 'FAILED'),
])
def test_run_once_honors_early_retry_reconciliation_before_custom_handler(
    attempt,
    reconciled_kind,
    expected_status,
):
    redis = FakeRedis()
    worker = ActionQueueWorker(redis)
    action = FakeAction(status='EXECUTING')
    action.audit_trail = [
        {
            'event': 'EXECUTION_CLAIMED',
            'data': {'attempt': attempt, 'claim_token': 'prior-worker'},
        },
        {
            'event': 'RETRY_SCHEDULED',
            'data': {'attempt': attempt, 'due_at': 1_000.0},
        },
    ]
    reconciled = (
        {'reconciled_delivery': True, 'provider_receipt': 'sent-once'}
        if reconciled_kind == 'delivered'
        else {
            'delivery_status': 'AMBIGUOUS',
            'requires_manual_resolution': True,
            'reason': 'provider outcome unknown',
        }
    )
    calls = []
    redis.rpush(
        QUEUE_KEY,
        f'{{"action_id": 7, "attempt": {attempt}}}',
    )

    assert worker.run_once(
        handler=lambda *_args, **_kwargs: calls.append('sent'),
        load_action=lambda _action_id: action,
        reconcile_action=lambda _action: reconciled,
        persist=lambda: None,
        timeout=0,
    ) == expected_status.lower()

    assert action.approval_status == expected_status
    assert calls == []
    assert redis.processing == []


def test_run_once_marks_last_attempt_failed_and_skips_terminal_duplicate(caplog):
    redis = FakeRedis()
    action = FakeAction()
    worker = ActionQueueWorker(redis)
    redis.rpush(QUEUE_KEY, '{"action_id": 7, "attempt": 3}')
    calls = []

    private_detail = 'provider-token=private-value'

    def handler(_action, *, idempotency_key):
        calls.append(idempotency_key)
        raise RuntimeError(private_detail)

    dependencies = {
        'handler': handler,
        'load_action': lambda _action_id: action,
        'persist': lambda: None,
        'timeout': 0,
    }
    with caplog.at_level(
        logging.ERROR,
        logger='src.services.action_queue_worker',
    ):
        assert worker.run_once(**dependencies) == 'failed'
    assert action.approval_status == 'FAILED'
    assert action.failure_reason == f'{ACTION_EXECUTION_FAILED} (RuntimeError)'
    assert private_detail not in repr(action.audit_trail)
    assert private_detail not in caplog.text
    assert 'RuntimeError' in caplog.text
    assert calls == ['user-action:7']

    redis.rpush(QUEUE_KEY, '{"action_id": 7, "attempt": 3}')
    assert worker.run_once(**dependencies) == 'skipped'
    assert calls == ['user-action:7']


@pytest.mark.parametrize(
    ('receipt', 'expected_status'),
    [
        (None, 'FAILED'),
        ({'provider_receipt': 'delivered-on-final-attempt'}, 'EXECUTED'),
    ],
)
def test_run_forever_reconciles_active_final_failure_before_ack(
    receipt,
    expected_status,
):
    redis = FakeRedis()
    action = FakeAction()
    worker = ActionQueueWorker(redis)
    redis.rpush(QUEUE_KEY, '{"action_id": 7, "attempt": 3}')

    def handler(_action, *, idempotency_key):
        raise TimeoutError('sandbox response was lost')

    handled = worker.run_forever(
        handler=handler,
        load_action=lambda _action_id: action,
        persist=lambda: None,
        reconcile_action=lambda _action: receipt,
        max_jobs=1,
        timeout=0,
    )

    assert handled == 1
    assert action.approval_status == expected_status
    assert redis.processing == []
    if receipt is None:
        assert action.result_data['delivery_status'] == 'AMBIGUOUS'
        assert action.result_data['requires_manual_resolution'] is True
    else:
        assert action.result_data['provider_receipt'] == 'delivered-on-final-attempt'


def test_non_retryable_handler_detail_is_not_persisted_or_logged(caplog):
    redis = FakeRedis()
    action = FakeAction()
    worker = ActionQueueWorker(redis)
    private_detail = 'recipient@example.test credential=private-value'
    assert worker.enqueue(action.id)

    def handler(_action, *, idempotency_key):
        raise NonRetryableActionError(private_detail)

    with caplog.at_level(
        logging.WARNING,
        logger='src.services.action_queue_worker',
    ):
        assert worker.run_once(
            handler=handler,
            load_action=lambda _action_id: action,
            persist=lambda: None,
            timeout=0,
        ) == 'failed'

    assert action.failure_reason == (
        f'{ACTION_NOT_RETRYABLE} (NonRetryableActionError)'
    )
    assert private_detail not in repr(action.audit_trail)
    assert private_detail not in caplog.text
    assert 'NonRetryableActionError' in caplog.text


def test_recover_inflight_requeues_claimed_work_with_a_bounded_next_attempt(
    monkeypatch,
):
    redis = FakeRedis()
    worker = ActionQueueWorker(redis)
    action = FakeAction(status='EXECUTING')
    clock = {'now': 1_000}
    monkeypatch.setattr(queue_module.time, 'time', lambda: clock['now'])

    assert worker.enqueue(7)
    assert worker.dequeue() == {'action_id': 7, 'attempt': 1}
    assert redis.queue == []
    assert redis.processing == ['{"action_id": 7, "attempt": 1}']

    assert worker.recover_inflight(
        load_action=lambda _action_id: action,
        persist=lambda: None,
    ) == 1
    assert redis.processing == []
    assert redis.queue == []
    assert redis.scheduled == {'{"action_id": 7, "attempt": 2}': 1_120}

    clock['now'] = 1_121
    assert worker.flush_due_retries() == 1
    assert redis.queue == ['{"action_id": 7, "attempt": 2}']

    action.audit_trail.extend([
        {
            'event': 'EXECUTION_CLAIMED',
            'by': 'action_queue_worker',
            'data': {'attempt': 2, 'claim_token': 'worker-two'},
        },
        {
            'event': 'RETRY_SCHEDULED',
            'by': 'action_queue_worker',
            'data': {'attempt': 3, 'due_at': 1_121},
        },
        {
            'event': 'EXECUTION_CLAIMED',
            'by': 'action_queue_worker',
            'data': {'attempt': 3, 'claim_token': 'worker-three'},
        },
    ])
    redis.processing.append('{"action_id": 7, "attempt": 3}')
    assert worker.recover_inflight(
        load_action=lambda _action_id: action,
        persist=lambda: None,
    ) == 1
    assert redis.processing == []
    assert action.approval_status == 'FAILED'
    assert action.failure_reason == (
        'Delivery outcome is unknown after an interrupted final attempt; '
        'manual review required'
    )
    assert action.result_data['delivery_status'] == 'AMBIGUOUS'
    assert action.result_data['requires_manual_resolution'] is True
    assert action.audit_trail[-1]['event'] == 'FAILED'


@pytest.mark.parametrize('attempt', [1, 2])
@pytest.mark.parametrize(('reconciled_kind', 'expected_status'), [
    ('delivered', 'EXECUTED'),
    ('ambiguous', 'FAILED'),
])
def test_recover_inflight_honors_early_reconciliation_before_existing_schedule(
    attempt,
    reconciled_kind,
    expected_status,
):
    redis = FakeRedis()
    worker = ActionQueueWorker(redis)
    action = FakeAction(status='EXECUTING')
    next_attempt = attempt + 1
    raw = f'{{"action_id": 7, "attempt": {attempt}}}'
    retry_payload = f'{{"action_id": 7, "attempt": {next_attempt}}}'
    action.audit_trail = [
        {
            'event': 'EXECUTION_CLAIMED',
            'data': {'attempt': attempt, 'claim_token': 'lost-worker'},
        },
        {
            'event': 'RETRY_SCHEDULED',
            'data': {'attempt': next_attempt, 'due_at': 1_120.0},
        },
    ]
    redis.processing.append(raw)
    redis.scheduled[retry_payload] = 1_120.0
    reconciled = (
        {'reconciled_delivery': True, 'provider_receipt': 'sent-once'}
        if reconciled_kind == 'delivered'
        else {
            'delivery_status': 'AMBIGUOUS',
            'requires_manual_resolution': True,
            'reason': 'provider outcome unknown',
        }
    )

    assert worker.recover_inflight(
        load_action=lambda _action_id: action,
        persist=lambda: None,
        reconcile_action=lambda _action: reconciled,
    ) == 1

    assert action.approval_status == expected_status
    assert redis.processing == []
    assert redis.scheduled == {}


def test_final_unclaimed_recovery_returns_to_the_atomic_claim_path():
    redis = FakeRedis()
    worker = ActionQueueWorker(redis)
    action = FakeAction(status='APPROVED')
    raw = '{"action_id": 7, "attempt": 3}'
    redis.processing.append(raw)

    assert worker.recover_inflight(
        load_action=lambda _action_id: action,
        persist=lambda: pytest.fail('unclaimed action must not be persisted'),
    ) == 1

    assert redis.processing == []
    assert redis.queue == ['{"action_id": 7, "attempt": 1}']
    assert action.approval_status == 'APPROVED'
    assert action.audit_trail == []


def test_final_persistence_failure_preserves_claim_until_recovery_can_fail_it():
    redis = FakeRedis()
    action = FakeAction()
    worker = ActionQueueWorker(redis)
    redis.rpush(QUEUE_KEY, '{"action_id": 7, "attempt": 3}')
    commits = {'count': 0}

    def persist():
        commits['count'] += 1
        if commits['count'] == 2:
            raise RuntimeError('database unavailable')

    def rollback():
        action.approval_status = 'EXECUTING'
        action.result_data = None

    assert worker.run_once(
        handler=lambda *_args, **_kwargs: {'provider_receipt': 'ok'},
        load_action=lambda _action_id: action,
        persist=persist,
        rollback=rollback,
        timeout=0,
    ) == 'failed'
    assert redis.processing == ['{"action_id": 7, "attempt": 3}']

    assert worker.recover_inflight(
        load_action=lambda _action_id: action,
        persist=lambda: None,
    ) == 1
    assert redis.processing == []
    assert action.approval_status == 'FAILED'


def test_second_worker_does_not_recover_a_live_workers_claim():
    redis = FakeRedis()
    active_worker = ActionQueueWorker(redis)
    waiting_worker = ActionQueueWorker(redis)
    redis.processing.append('{"action_id": 7, "attempt": 1}')

    assert active_worker._acquire_worker_lock()
    assert waiting_worker.run_forever(
        handler=lambda *_args, **_kwargs: {'provider_receipt': 'ok'},
        load_action=lambda _action_id: FakeAction(),
        persist=lambda: None,
        max_jobs=1,
        timeout=0,
    ) == 0
    assert redis.processing == ['{"action_id": 7, "attempt": 1}']
    active_worker._release_worker_lock()


def test_worker_heartbeat_tracks_the_lock_owner():
    redis = FakeRedis()
    worker = ActionQueueWorker(redis)

    assert worker._acquire_worker_lock()
    assert redis.values[WORKER_HEARTBEAT_KEY] == worker._worker_token
    assert worker._refresh_worker_lock()
    worker._release_worker_lock()
    assert WORKER_HEARTBEAT_KEY not in redis.values


def test_worker_releases_its_lock_if_it_cannot_publish_a_heartbeat(monkeypatch):
    redis = FakeRedis()
    worker = ActionQueueWorker(redis)
    original_set = redis.set

    def fail_heartbeat(key, *args, **kwargs):
        if key == WORKER_HEARTBEAT_KEY:
            return False
        return original_set(key, *args, **kwargs)

    monkeypatch.setattr(redis, 'set', fail_heartbeat)

    assert worker._acquire_worker_lock() is False
    assert WORKER_LOCK_KEY not in redis.values


def test_live_handler_refuses_connection_that_is_no_longer_permitted(monkeypatch):
    action = FakeAction()
    action.action_type = 'SEND_VALIDATION_OUTREACH'
    calls = []

    from src.services.action_execution_policy import ActionExecutionPolicyService
    from src.services.user_action_service import UserActionService
    import src.models.user_action as user_action_module

    monkeypatch.setattr(user_action_module, 'LIVE_EXECUTABLE_TYPES', {'SEND_VALIDATION_OUTREACH'})
    monkeypatch.setattr(UserActionService, '_reconcile_live_execution', staticmethod(lambda *_args: None))
    monkeypatch.setattr(
        ActionExecutionPolicyService,
        'evaluate',
        lambda *_args: {'can_execute_live': False, 'blocked_reason': 'token_expired'},
    )
    monkeypatch.setattr(
        UserActionService,
        '_run_live_executor',
        lambda *_args: calls.append('send'),
    )

    with pytest.raises(
        NonRetryableActionError,
        match='ACTION_CONNECTION_REAUTHENTICATION_REQUIRED',
    ):
        _live_action_handler(action, idempotency_key='user-action:7')
    assert calls == []


def test_live_handler_records_revoked_consent_as_pre_contact_failure(
    monkeypatch,
):
    action = FakeAction()
    action.action_type = 'SEND_VALIDATION_OUTREACH'
    calls = []

    from src.services.action_execution_policy import ActionExecutionPolicyService
    from src.services.user_action_service import UserActionService
    import src.models.user_action as user_action_module

    monkeypatch.setattr(
        user_action_module,
        'LIVE_EXECUTABLE_TYPES',
        {'SEND_VALIDATION_OUTREACH'},
    )
    monkeypatch.setattr(
        UserActionService,
        '_reconcile_live_execution',
        staticmethod(lambda *_args: None),
    )
    monkeypatch.setattr(
        ActionExecutionPolicyService,
        'evaluate',
        lambda *_args: {
            'can_execute_live': False,
            'blocked_reason': 'missing_outreach_consent',
            'retryable': False,
        },
    )
    monkeypatch.setattr(
        UserActionService,
        '_run_live_executor',
        lambda *_args: calls.append('send'),
    )

    with pytest.raises(
        NonRetryableActionError,
        match='ACTION_OUTREACH_CONSENT_REQUIRED',
    ):
        _live_action_handler(action, idempotency_key='user-action:7')

    assert calls == []
    assert action.result_data == {
        'artifact_type': 'ACTION_EXECUTION_FAILED',
        'execution_mode': 'LIVE_EXTERNAL_SEND',
        'delivery_status': 'FAILED_PRE_CONTACT',
        'provider_contacted': False,
        'requires_manual_resolution': False,
        'manual_confirmation_required': False,
        'retryable': False,
        'blocked_reason': 'missing_outreach_consent',
        'reason': 'ACTION_OUTREACH_CONSENT_REQUIRED',
    }


def test_worker_does_not_retry_revoked_consent_before_dispatch(monkeypatch):
    redis = FakeRedis()
    action = FakeAction()
    action.action_type = 'SEND_VALIDATION_OUTREACH'
    worker = ActionQueueWorker(redis)
    calls = []

    from src.services.action_execution_policy import ActionExecutionPolicyService
    from src.services.user_action_service import UserActionService
    import src.models.user_action as user_action_module

    monkeypatch.setattr(
        user_action_module,
        'LIVE_EXECUTABLE_TYPES',
        {'SEND_VALIDATION_OUTREACH'},
    )
    monkeypatch.setattr(
        UserActionService,
        '_reconcile_live_execution',
        staticmethod(lambda *_args: None),
    )
    monkeypatch.setattr(
        ActionExecutionPolicyService,
        'evaluate',
        lambda *_args: {
            'can_execute_live': False,
            'blocked_reason': 'missing_outreach_consent',
            'retryable': False,
        },
    )
    monkeypatch.setattr(
        UserActionService,
        '_run_live_executor',
        lambda *_args: calls.append('send'),
    )
    assert worker.enqueue(action.id)

    outcome = worker.run_once(
        handler=_live_action_handler,
        load_action=lambda _action_id: action,
        persist=lambda: None,
        timeout=0,
    )

    assert outcome == 'failed'
    assert action.approval_status == 'FAILED'
    assert action.result_data['delivery_status'] == 'FAILED_PRE_CONTACT'
    assert action.result_data['requires_manual_resolution'] is False
    assert calls == []
    assert redis.scheduled == {}


def test_consent_revoked_during_pre_contact_executor_reconciles_non_retryable(
    monkeypatch,
):
    action = FakeAction()
    action.action_type = 'SEND_VALIDATION_OUTREACH'
    policies = iter([
        {'can_execute_live': True, 'blocked_reason': None},
        {
            'can_execute_live': False,
            'blocked_reason': 'missing_outreach_consent',
            'retryable': False,
        },
    ])

    from src.services.action_execution_policy import ActionExecutionPolicyService
    from src.services.user_action_service import UserActionService
    import src.models.user_action as user_action_module

    monkeypatch.setattr(
        user_action_module,
        'LIVE_EXECUTABLE_TYPES',
        {'SEND_VALIDATION_OUTREACH'},
    )
    monkeypatch.setattr(
        ActionExecutionPolicyService,
        'evaluate',
        lambda *_args: next(policies),
    )
    monkeypatch.setattr(
        UserActionService,
        '_reconcile_live_execution',
        staticmethod(lambda *_args: None),
    )
    monkeypatch.setattr(
        UserActionService,
        '_run_live_executor',
        lambda *_args: (_ for _ in ()).throw(
            RuntimeError('blocked before provider contact')
        ),
    )

    with pytest.raises(
        NonRetryableActionError,
        match='ACTION_OUTREACH_CONSENT_REQUIRED',
    ):
        _live_action_handler(action, idempotency_key='user-action:7')

    assert action.result_data['delivery_status'] == 'FAILED_PRE_CONTACT'
    assert action.result_data['provider_contacted'] is False
    assert action.result_data['requires_manual_resolution'] is False
