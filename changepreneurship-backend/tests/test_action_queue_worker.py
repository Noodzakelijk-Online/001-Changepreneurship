import pytest

import src.services.action_queue_worker as queue_module
from src.services.action_queue_worker import (
    ActionQueueWorker, MAX_RETRIES, PROCESSING_KEY, QUEUE_KEY, RETRY_KEY_PREFIX,
    WORKER_LOCK_KEY,
    NonRetryableActionError, _live_action_handler,
)


class FakeRedis:
    def __init__(self):
        self.queue = []
        self.processing = []
        self.scheduled = {}
        self.values = {}

    def rpush(self, key, payload):
        if key == QUEUE_KEY:
            self.queue.append(payload)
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
        payload = self.queue.pop(0)
        self.processing.append(payload)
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
        assert key == PROCESSING_KEY
        assert start == 0 and end == -1
        return list(self.processing)

    def set(self, key, value, nx=False, ex=None):
        assert key == WORKER_LOCK_KEY and nx is True and ex
        if key in self.values:
            return False
        self.values[key] = value
        return True

    def eval(self, script, keys, key, token, *args):
        if keys == 2:
            processing_key, target = key, token
            raw, replacement = args
            assert processing_key == PROCESSING_KEY
            if raw not in self.processing:
                return 0
            self.processing.remove(raw)
            self.rpush(target, replacement)
            return 1
        assert keys == 1 and key == WORKER_LOCK_KEY
        if self.values.get(key) != token:
            return 0
        if 'expire' in script:
            return 1
        self.values.pop(key, None)
        return 1

    def zadd(self, key, entries):
        assert key == f'{RETRY_KEY_PREFIX}scheduled'
        self.scheduled.update(entries)

    def zrangebyscore(self, key, minimum, maximum):
        assert key == f'{RETRY_KEY_PREFIX}scheduled'
        return [payload for payload, score in self.scheduled.items() if score <= maximum]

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


def test_run_once_retries_then_finishes_without_repeating_transition_audit(monkeypatch):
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
    assert worker.run_once(**dependencies) == 'retried'
    assert action.approval_status == 'EXECUTING'
    assert [entry['event'] for entry in action.audit_trail] == ['EXECUTING', 'RETRY_SCHEDULED']

    clock['now'] = 1_121
    assert worker.flush_due_retries() == 1
    assert worker.run_once(**dependencies) == 'executed'
    assert action.approval_status == 'EXECUTED'
    assert attempts == ['user-action:7', 'user-action:7']
    assert [entry['event'] for entry in action.audit_trail] == [
        'EXECUTING', 'RETRY_SCHEDULED', 'EXECUTED',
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


def test_run_once_marks_last_attempt_failed_and_skips_terminal_duplicate():
    redis = FakeRedis()
    action = FakeAction()
    worker = ActionQueueWorker(redis)
    redis.rpush(QUEUE_KEY, '{"action_id": 7, "attempt": 3}')
    calls = []

    def handler(_action, *, idempotency_key):
        calls.append(idempotency_key)
        raise RuntimeError('provider unavailable')

    dependencies = {
        'handler': handler,
        'load_action': lambda _action_id: action,
        'persist': lambda: None,
        'timeout': 0,
    }
    assert worker.run_once(**dependencies) == 'failed'
    assert action.approval_status == 'FAILED'
    assert action.failure_reason == 'RuntimeError: provider unavailable'
    assert calls == ['user-action:7']

    redis.rpush(QUEUE_KEY, '{"action_id": 7, "attempt": 3}')
    assert worker.run_once(**dependencies) == 'skipped'
    assert calls == ['user-action:7']


def test_recover_inflight_requeues_claimed_work_with_a_bounded_next_attempt():
    redis = FakeRedis()
    worker = ActionQueueWorker(redis)
    action = FakeAction(status='EXECUTING')

    assert worker.enqueue(7)
    assert worker.dequeue() == {'action_id': 7, 'attempt': 1}
    assert redis.queue == []
    assert redis.processing == ['{"action_id": 7, "attempt": 1}']

    assert worker.recover_inflight(
        load_action=lambda _action_id: action,
        persist=lambda: None,
    ) == 1
    assert redis.processing == []
    assert redis.queue == ['{"action_id": 7, "attempt": 2}']

    redis.processing.append('{"action_id": 7, "attempt": 3}')
    assert worker.recover_inflight(
        load_action=lambda _action_id: action,
        persist=lambda: None,
    ) == 1
    assert redis.processing == []
    assert action.approval_status == 'FAILED'
    assert action.failure_reason == 'Worker stopped before final attempt completed; manual review required'
    assert action.audit_trail[-1]['event'] == 'FAILED'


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

    with pytest.raises(NonRetryableActionError, match='token_expired'):
        _live_action_handler(action, idempotency_key='user-action:7')
    assert calls == []
