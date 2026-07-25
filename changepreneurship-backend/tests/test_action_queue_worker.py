import src.services.action_queue_worker as queue_module
from src.services.action_queue_worker import ActionQueueWorker, MAX_RETRIES, QUEUE_KEY, RETRY_KEY_PREFIX


class FakeRedis:
    def __init__(self):
        self.queue = []
        self.scheduled = {}

    def rpush(self, key, payload):
        assert key == QUEUE_KEY
        self.queue.append(payload)

    def blpop(self, key, timeout):
        assert key == QUEUE_KEY
        return (key, self.queue.pop(0)) if self.queue else None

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
