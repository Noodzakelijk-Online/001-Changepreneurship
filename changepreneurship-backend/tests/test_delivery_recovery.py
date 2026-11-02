import threading
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import event
from sqlalchemy.orm import Query

from src.models.assessment import User, UserSession, db
from src.models.email_send_log import EmailSendLog
from src.models.external_connection import ExternalConnection, PERM_SEND, STATUS_ACTIVE
from src.models.sandbox_execution_log import SandboxExecutionLog
from src.models.sandbox_receipt import SandboxReceipt
from src.models.user_action import UserAction
from src.models.vos_records import MetricRecord, TaskRecord
from src.services.action_queue_worker import (
    ActionQueueWorker,
    PROCESSING_KEY,
    QUEUE_KEY,
    _live_action_handler,
)
from src.services.email_smtp_executor import EmailSmtpExecutor
from src.services.sandbox_webhook_executor import PRE_CONTACT_RETRYABLE
from src.services.user_action_service import UserActionService
from src.services.vos_record_service import VentureOperatingRecordService
import src.services.user_action_service as user_action_service_module


class RecoveryRedis:
    def __init__(self, payload=None):
        self.queue = []
        self.processing = [] if payload is None else [payload]
        self.scheduled = {}

    def lrange(self, key, start, end):
        assert start == 0 and end == -1
        if key == PROCESSING_KEY:
            return list(self.processing)
        if key == QUEUE_KEY:
            return list(self.queue)
        raise AssertionError(key)

    def lpush(self, key, payload):
        assert key == QUEUE_KEY
        self.queue.insert(0, payload)

    def lrem(self, key, count, payload):
        assert key == PROCESSING_KEY
        assert count == 1
        try:
            self.processing.remove(payload)
        except ValueError:
            return 0
        return 1

    def zscore(self, _key, payload):
        return self.scheduled.get(payload)

    def zadd(self, _key, entries):
        self.scheduled.update(entries)

    def zrangebyscore(self, _key, _minimum, maximum):
        return [
            payload
            for payload, due_at in self.scheduled.items()
            if due_at <= maximum
        ]

    def zrem(self, _key, payload):
        self.scheduled.pop(payload, None)

    def pipeline(self):
        return self

    def execute(self):
        return []

    def brpoplpush(self, source, destination, timeout):
        assert source == QUEUE_KEY
        assert destination == PROCESSING_KEY
        if not self.queue:
            return None
        payload = self.queue.pop()
        self.processing.insert(0, payload)
        return payload


def _user_action(action_type):
    user = User(
        username=f'{action_type.lower()}-recovery',
        email=f'{action_type.lower()}-recovery@example.com',
        password_hash='hashed',
    )
    db.session.add(user)
    db.session.flush()
    action = UserAction(
        user_id=user.id,
        action_type=action_type,
        approval_status='EXECUTING',
        queued_at=datetime.utcnow(),
    )
    db.session.add(action)
    db.session.flush()
    return user, action


def test_final_worker_recovery_promotes_a_durable_sent_receipt(app):
    with app.app_context():
        user, action = _user_action('SEND_OUTREACH')
        db.session.add(EmailSendLog(
            user_id=user.id,
            action_id=action.id,
            recipient_email='recipient@example.com',
            subject='Subject',
            content_hash='x',
            status='SENT',
            sent_at=datetime.utcnow(),
        ))
        db.session.commit()
        redis = RecoveryRedis(
            f'{{"action_id": {action.id}, "attempt": 3}}'
        )
        service = UserActionService()

        recovered = ActionQueueWorker(redis).recover_inflight(
            load_action=lambda action_id: db.session.get(UserAction, action_id),
            persist=db.session.commit,
            rollback=db.session.rollback,
            reconcile_action=lambda current: service._reconcile_live_execution(
                current,
                current.user_id,
            ),
        )

        assert recovered == 1
        assert redis.processing == []
        assert action.approval_status == 'EXECUTED'
        assert action.result_data['reconciled_delivery'] is True
        assert action.result_data['email_log_id']


@pytest.mark.parametrize('receipt_status', ['PENDING', None])
def test_final_worker_recovery_makes_uncertain_delivery_manual_only(
    app,
    receipt_status,
):
    with app.app_context():
        user, action = _user_action('SEND_OUTREACH')
        if receipt_status:
            db.session.add(EmailSendLog(
                user_id=user.id,
                action_id=action.id,
                recipient_email='recipient@example.com',
                subject='Subject',
                content_hash='x',
                status=receipt_status,
            ))
        db.session.commit()
        redis = RecoveryRedis(
            f'{{"action_id": {action.id}, "attempt": 3}}'
        )
        service = UserActionService()

        recovered = ActionQueueWorker(redis).recover_inflight(
            load_action=lambda action_id: db.session.get(UserAction, action_id),
            persist=db.session.commit,
            rollback=db.session.rollback,
            reconcile_action=lambda current: service._reconcile_live_execution(
                current,
                current.user_id,
            ),
        )

        assert recovered == 1
        assert redis.processing == []
        assert action.approval_status == 'FAILED'
        assert action.result_data['delivery_status'] == 'AMBIGUOUS'
        assert action.result_data['requires_manual_resolution'] is True


def test_sandbox_receipt_reconciles_a_crash_after_remote_acceptance(app):
    with app.app_context():
        user, action = _user_action('SANDBOX_OUTREACH')
        request_id = f'action-{action.id}'
        db.session.add(SandboxExecutionLog(
            user_id=user.id, action_id=action.id, executor_type='SANDBOX_WEBHOOK',
            execution_mode='LIVE_EXTERNAL_SEND', content_hash='x', outbound_payload={'request_id': request_id},
            external_request_id=request_id, approval_id=action.id, approval_status='EXECUTING', status='PENDING',
        ))
        db.session.add(SandboxReceipt(
            request_id=request_id, receipt_id='receipt-after-crash', action_id=action.id,
            user_id=user.id, action_type=action.action_type, payload={'request_id': request_id},
        ))
        db.session.commit()

        artifact = UserActionService()._reconcile_live_execution(action, user.id)

        assert artifact['external_receipt_id'] == 'receipt-after-crash'
        assert artifact['reconciled_delivery'] is True
        assert SandboxExecutionLog.query.filter_by(action_id=action.id, status='DELIVERED').count() == 1


def test_pending_sandbox_attempt_requires_manual_resolution_instead_of_redispatch(app):
    with app.app_context():
        user, action = _user_action('SANDBOX_OUTREACH')
        request_id = f'action-{action.id}'
        db.session.add(SandboxExecutionLog(
            user_id=user.id,
            action_id=action.id,
            executor_type='SANDBOX_WEBHOOK',
            execution_mode='LIVE_EXTERNAL_SEND',
            content_hash='x',
            outbound_payload={'request_id': request_id},
            external_request_id=request_id,
            approval_id=action.id,
            approval_status='EXECUTING',
            status='PENDING',
        ))
        db.session.commit()

        result = UserActionService()._reconcile_live_execution(action, user.id)

        assert result['requires_manual_resolution'] is True
        assert result['delivery_status'] == 'AMBIGUOUS'
        assert result['executor_type'] == 'SANDBOX_WEBHOOK'
        assert 'will not be dispatched automatically again' in result['reason']


def test_redis_recovery_discards_bare_approval_without_execute_request(app):
    with app.app_context():
        user = User(
            username='bare-approval-recovery',
            email='bare-approval-recovery@example.com',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        action = UserAction(
            user_id=user.id,
            action_type='SANDBOX_OUTREACH',
            approval_status='APPROVED',
            is_stale=False,
        )
        db.session.add(action)
        db.session.commit()
        redis = RecoveryRedis(
            f'{{"action_id": {action.id}, "attempt": 1}}'
        )

        recovered = ActionQueueWorker(redis).recover_inflight(
            load_action=lambda action_id: db.session.get(
                UserAction,
                action_id,
            ),
            persist=db.session.commit,
            rollback=db.session.rollback,
        )

        assert recovered == 1
        assert redis.processing == []
        assert redis.queue == []
        assert db.session.get(UserAction, action.id).approval_status == (
            'APPROVED'
        )


def test_requested_database_claim_recovers_after_complete_redis_loss_without_duplicate_dispatch(
    app,
):
    with app.app_context():
        user = User(
            username='bare-claim-recovery',
            email='bare-claim-recovery@example.com',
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
        service = UserActionService()
        claimed = service.claim_for_worker(
            action.id,
            1,
            f'user-action:{action.id}',
            'lost-worker-token',
        )
        assert claimed.approval_status == 'EXECUTING'

        # Redis is recreated empty after the durable claim: no queue notice,
        # processing entry, retry schedule, or lease survives.
        redis = RecoveryRedis()
        worker = ActionQueueWorker(redis)
        provider_calls = []

        assert worker.sweep_scheduled_retries(
            lambda: [db.session.get(UserAction, action.id)],
            persist=db.session.commit,
            rollback=db.session.rollback,
            reconcile_action=lambda current: service._reconcile_live_execution(
                current,
                current.user_id,
            ),
            allow_implicit_precontact_recovery=True,
        ) == 1
        assert service.verify_worker_claim(
            action.id,
            1,
            'lost-worker-token',
        ) is None
        assert worker.flush_due_retries() == 1
        assert worker.run_once(
            handler=lambda current, **_kwargs: (
                provider_calls.append(current.id) or {'provider_receipt': 'sent-once'}
            ),
            load_action=lambda action_id: db.session.get(UserAction, action_id),
            claim_action=service.claim_for_worker,
            verify_claim=service.verify_worker_claim,
            reconcile_action=lambda current: service._reconcile_live_execution(
                current,
                current.user_id,
            ),
            persist=db.session.commit,
            rollback=db.session.rollback,
            timeout=0,
        ) == 'executed'

        recovered = db.session.get(UserAction, action.id)
        assert provider_calls == [action.id]
        assert recovered.approval_status == 'EXECUTED'
        assert redis.queue == []
        assert redis.processing == []


def test_final_claim_recovers_definitely_unsent_sandbox_with_same_attempt(
    app,
):
    with app.app_context():
        user = User(
            username='final-pre-contact-recovery',
            email='final-pre-contact-recovery@example.com',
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
        service = UserActionService()
        claimed = service.claim_for_worker(
            action.id,
            3,
            f'user-action:{action.id}',
            'final-pre-contact-token',
        )
        request_id = f'pre-contact-{action.id}'
        db.session.add(SandboxExecutionLog(
            user_id=user.id,
            action_id=action.id,
            executor_type='SANDBOX_WEBHOOK',
            execution_mode='LIVE_EXTERNAL_SEND',
            content_hash='pre-contact',
            outbound_payload={'request_id': request_id},
            external_request_id=request_id,
            execution_started_at=datetime.utcnow(),
            approval_id=action.id,
            approval_status='EXECUTING',
            result_summary=PRE_CONTACT_RETRYABLE,
            status='FAILED',
        ))
        db.session.commit()
        redis = RecoveryRedis(
            f'{{"action_id": {action.id}, "attempt": 3}}'
        )
        worker = ActionQueueWorker(redis)

        assert worker.recover_inflight(
            load_action=lambda action_id: db.session.get(
                UserAction,
                action_id,
            ),
            persist=db.session.commit,
            rollback=db.session.rollback,
            reconcile_action=lambda current: (
                service._reconcile_live_execution(
                    current,
                    current.user_id,
                )
            ),
        ) == 1
        recovered = db.session.get(UserAction, claimed.id)
        assert recovered.approval_status == 'EXECUTING'
        assert recovered.audit_trail[-1]['event'] == 'RETRY_SCHEDULED'
        assert recovered.audit_trail[-1]['data']['attempt'] == 3
        assert redis.processing == []
        assert worker.flush_due_retries() == 1

        keys = []
        assert worker.run_once(
            handler=lambda _current, *, idempotency_key: (
                keys.append(idempotency_key)
                or {'provider_receipt': 'sent-after-resume'}
            ),
            load_action=lambda action_id: db.session.get(
                UserAction,
                action_id,
            ),
            claim_action=service.claim_for_worker,
            verify_claim=service.verify_worker_claim,
            reconcile_action=lambda _current: None,
            persist=db.session.commit,
            rollback=db.session.rollback,
            timeout=0,
        ) == 'executed'
        assert keys == [f'user-action:{action.id}']
        assert SandboxExecutionLog.query.one().external_request_id == (
            request_id
        )


def test_pending_smtp_attempt_requires_manual_resolution_instead_of_resend(app):
    with app.app_context():
        user, action = _user_action('SEND_OUTREACH')
        db.session.add(EmailSendLog(
            user_id=user.id, action_id=action.id, recipient_email='recipient@example.com',
            subject='Subject', content_hash='x', status='PENDING',
        ))
        db.session.commit()

        result = UserActionService()._reconcile_live_execution(action, user.id)

        assert result['requires_manual_resolution'] is True
        assert result['delivery_status'] == 'AMBIGUOUS'
        assert result['executor_type'] == 'EMAIL_SMTP'
        assert 'will not be sent automatically again' in result['reason']


def test_proposal_retry_does_not_create_second_open_action_after_approval(app):
    with app.app_context():
        user, seed_action = _user_action('SEND_OUTREACH')
        db.session.delete(seed_action)
        db.session.commit()
        service = UserActionService()
        data = {'recipient_email': 'recipient@example.com', 'subject': 'Subject', 'message_body': 'Body'}
        action = service.propose_action(user.id, 'SEND_OUTREACH', data)
        service.approve_action(
            action.id,
            user.id,
            acknowledged_content_hash=action.to_dict()['content_hash'],
        )

        try:
            service.propose_action(user.id, 'SEND_OUTREACH', data)
        except ValueError:
            pass
        else:
            raise AssertionError('A retry must reuse the already-open action')

        assert UserAction.query.filter_by(user_id=user.id, content_hash=action.content_hash).count() == 1


def test_proposal_requests_the_owner_row_lock_before_staging_the_action(
    app,
    monkeypatch,
):
    with app.app_context():
        user, seed_action = _user_action('SEND_OUTREACH')
        db.session.delete(seed_action)
        db.session.commit()
        events = []
        query_class = type(User.query)
        original_with_for_update = query_class.with_for_update

        def track_row_lock(query, *args, **kwargs):
            events.append('owner_row_lock')
            return original_with_for_update(query, *args, **kwargs)

        def track_action_flush(session, _flush_context, _instances):
            if any(isinstance(instance, UserAction) for instance in session.new):
                events.append('action_flush')

        monkeypatch.setattr(query_class, 'with_for_update', track_row_lock)
        session = db.session()
        event.listen(session, 'before_flush', track_action_flush)
        try:
            UserActionService().propose_action(
                user.id,
                'SEND_OUTREACH',
                {
                    'recipient_email': 'recipient@example.com',
                    'subject': 'Subject',
                    'message_body': 'Body',
                },
            )
        finally:
            event.remove(session, 'before_flush', track_action_flush)

        assert events[:2] == ['owner_row_lock', 'action_flush']


def test_concurrent_duplicate_proposals_serialize_on_the_owner_row_lock(
    monkeypatch,
):
    owner_lock = threading.Lock()
    start = threading.Barrier(2)
    thread_state = threading.local()
    stored_actions = []
    results = []
    row_lock_requests = []

    class LockedOwnerQuery:
        def filter_by(self, **_filters):
            return self

        def with_for_update(self):
            row_lock_requests.append('requested')
            return self

        def first(self):
            owner_lock.acquire()
            thread_state.holds_owner_lock = True
            return SimpleNamespace(id=42)

    class LockedUser:
        query = LockedOwnerQuery()

    class SerializedSession:
        @staticmethod
        def _release_owner_lock():
            if getattr(thread_state, 'holds_owner_lock', False):
                thread_state.holds_owner_lock = False
                owner_lock.release()

        def add(self, action):
            assert thread_state.holds_owner_lock is True
            stored_actions.append(action)

        def flush(self):
            stored_actions[-1].id = len(stored_actions)

        def commit(self):
            self._release_owner_lock()

        def rollback(self):
            self._release_owner_lock()

    def find_stored_retry(_user_id, action_type, action_data):
        content_hash = UserAction.compute_content_hash(action_type, action_data)
        return next(
            (
                action
                for action in stored_actions
                if action.action_type == action_type
                and action.content_hash == content_hash
            ),
            None,
        )

    fake_db = SimpleNamespace(session=SerializedSession())
    monkeypatch.setattr(user_action_service_module, 'User', LockedUser)
    monkeypatch.setattr(user_action_service_module, 'db', fake_db)
    monkeypatch.setattr(
        UserActionService,
        'find_retry_action',
        staticmethod(find_stored_retry),
    )
    monkeypatch.setattr(
        UserActionService,
        '_require_user_fit_allows',
        staticmethod(lambda *_args, **_kwargs: None),
    )
    monkeypatch.setattr(
        UserActionService,
        '_emit_lifecycle_notification',
        staticmethod(lambda *_args, **_kwargs: None),
    )
    monkeypatch.setattr(
        user_action_service_module._audit,
        'log_action_state_change',
        lambda *_args, **_kwargs: None,
    )
    service = UserActionService()
    action_data = {
        'recipient_email': 'recipient@example.com',
        'subject': 'Subject',
        'message_body': 'Body',
    }

    def propose():
        start.wait()
        try:
            action = service.propose_action(42, 'SEND_OUTREACH', action_data)
            results.append(('created', action.id))
        except ValueError as exc:
            results.append(('duplicate', str(exc)))

    threads = [threading.Thread(target=propose, daemon=True) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=2)

    assert not any(thread.is_alive() for thread in threads)
    assert len(row_lock_requests) == 2
    assert len(stored_actions) == 1
    assert [result[0] for result in results].count('created') == 1
    assert [result[0] for result in results].count('duplicate') == 1
    assert 'already exists (id=1)' in next(
        result[1] for result in results if result[0] == 'duplicate'
    )


def test_retry_reuses_success_and_blocks_unresolved_ambiguous_failure(app):
    with app.app_context():
        user, seed_action = _user_action('SEND_OUTREACH')
        db.session.delete(seed_action)
        db.session.commit()
        service = UserActionService()
        data = {
            'recipient_email': 'recipient@example.com',
            'subject': 'Subject',
            'message_body': 'Body',
        }
        action = service.propose_action(user.id, 'SEND_OUTREACH', data)
        action.approval_status = 'EXECUTED'
        action.executed_at = datetime.utcnow()
        db.session.commit()

        with pytest.raises(ValueError, match='already exists'):
            service.propose_action(user.id, 'SEND_OUTREACH', data)

        action.approval_status = 'FAILED'
        action.result_data = {
            'executor_type': 'EMAIL_SMTP',
            'execution_mode': 'LIVE_EXTERNAL_SEND',
            'delivery_status': 'AMBIGUOUS',
            'requires_manual_resolution': True,
        }
        db.session.commit()
        with pytest.raises(ValueError, match='already exists'):
            service.propose_action(user.id, 'SEND_OUTREACH', data)

        service.resolve_ambiguous_delivery(
            action.id,
            user.id,
            'NOT_DELIVERED',
        )
        retry = service.propose_action(user.id, 'SEND_OUTREACH', data)
        assert retry.id != action.id


def test_completed_action_outside_the_idempotency_window_can_be_repeated(app):
    with app.app_context():
        user, seed_action = _user_action('SEND_OUTREACH')
        db.session.delete(seed_action)
        db.session.commit()
        service = UserActionService()
        data = {
            'recipient_email': 'recipient@example.com',
            'subject': 'Subject',
            'message_body': 'Body',
        }
        action = service.propose_action(user.id, 'SEND_OUTREACH', data)
        completed_at = datetime.utcnow() - timedelta(hours=25)
        action.approval_status = 'EXECUTED'
        action.proposed_at = completed_at
        action.executed_at = completed_at
        action.execution_finished_at = completed_at
        db.session.commit()

        assert service.find_retry_action(
            user.id,
            'SEND_OUTREACH',
            data,
        ) is None
        retry = service.propose_action(user.id, 'SEND_OUTREACH', data)

        assert retry.id != action.id
        assert UserAction.query.filter_by(
            user_id=user.id,
            content_hash=action.content_hash,
        ).count() == 2


def test_pending_smtp_execution_becomes_a_truthful_failed_action(app, monkeypatch):
    class QueueRedis:
        def __init__(self):
            self.queue = []
            self.processing = []

        def lpush(self, key, payload):
            assert key == QUEUE_KEY
            self.queue.insert(0, payload)

        def lrange(self, key, start, end):
            assert start == 0 and end == -1
            return list(self.queue if key == QUEUE_KEY else self.processing)

        def zscore(self, _key, _payload):
            return None

        def eval(self, _script, keys, *args):
            assert keys == 3
            queue_key, _processing_key, _scheduled_key, payload = args
            if payload in self.queue or payload in self.processing:
                return 1
            self.lpush(queue_key, payload)
            return 2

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

    with app.app_context():
        user, seed_action = _user_action('SEND_OUTREACH')
        db.session.delete(seed_action)
        db.session.commit()
        service = UserActionService()
        redis = QueueRedis()
        worker = ActionQueueWorker(redis)
        action = service.propose_action(user.id, 'SEND_OUTREACH', {
            'recipient_email': 'recipient@example.com', 'subject': 'Subject', 'message_body': 'Body',
        })
        digest = action.to_dict()['content_hash']
        service.approve_action(
            action.id,
            user.id,
            acknowledged_content_hash=digest,
        )
        db.session.add(EmailSendLog(
            user_id=user.id, action_id=action.id, recipient_email='recipient@example.com',
            subject='Subject', content_hash='x', status='PENDING',
        ))
        db.session.commit()

        import src.models.user_action as action_model
        from src.services.action_execution_policy import ActionExecutionPolicyService

        monkeypatch.setattr(action_model, 'LIVE_EXECUTABLE_TYPES', {'SEND_OUTREACH'})
        monkeypatch.setattr(
            ActionExecutionPolicyService,
            'evaluate',
            lambda *_args, **_kwargs: {'can_execute_live': True, 'connection_id': 1},
        )
        monkeypatch.setattr(
            UserActionService,
            '_enqueue_live_action',
            staticmethod(lambda action_id: worker.ensure_enqueued(action_id)),
        )

        queued = service.prepare_execution(
            action.id,
            user.id,
            acknowledged_content_hash=digest,
        )

        assert queued['action']['approval_status'] == 'APPROVED'
        assert queued['artifact']['provider_contacted'] is False
        assert worker.run_once(
            handler=_live_action_handler,
            load_action=lambda action_id: db.session.get(UserAction, action_id),
            claim_action=service.claim_for_worker,
            verify_claim=service.verify_worker_claim,
            reconcile_action=lambda current: service._reconcile_live_execution(
                current,
                current.user_id,
            ),
            persist=db.session.commit,
            rollback=db.session.rollback,
            timeout=0,
        ) == 'failed'
        persisted = db.session.get(UserAction, action.id)
        assert persisted.approval_status == 'FAILED'
        assert persisted.result_data['delivery_status'] == 'AMBIGUOUS'


def test_worker_claim_and_cancellation_are_mutually_exclusive(app):
    with app.app_context():
        user, action = _user_action('SEND_OUTREACH')
        action.approval_status = 'APPROVED'
        action.queued_at = datetime.utcnow()
        action.is_stale = False
        db.session.commit()
        service = UserActionService()

        cancelled = service.cancel_action(action.id, user.id, 'Changed my mind')
        assert cancelled.approval_status == 'CANCELLED'
        assert service.claim_for_worker(
            action.id,
            1,
            f'user-action:{action.id}',
            'cancelled-worker-token',
        ) is None

        claimed_action = UserAction(
            user_id=user.id,
            action_type='SEND_MESSAGE',
            approval_status='APPROVED',
            queued_at=datetime.utcnow(),
            is_stale=False,
            audit_trail=[],
        )
        db.session.add(claimed_action)
        db.session.commit()
        claimed = service.claim_for_worker(
            claimed_action.id,
            1,
            f'user-action:{claimed_action.id}',
            'worker-claim-token',
        )

        assert claimed.approval_status == 'EXECUTING'
        assert claimed.audit_trail[-1]['by'] == 'action_queue_worker'
        assert service.verify_worker_claim(
            claimed.id,
            1,
            'worker-claim-token',
        ).id == claimed.id
        assert 'claim_token' not in claimed.to_dict()['audit_trail'][-1]['data']
        with pytest.raises(ValueError, match='Cannot cancel action in state EXECUTING'):
            service.cancel_action(claimed.id, user.id)


def test_retried_worker_claim_locks_owner_before_action(
    app,
    monkeypatch,
):
    with app.app_context():
        user = User(
            username='retry-lock-order',
            email='retry-lock-order@example.com',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        action = UserAction(
            user_id=user.id,
            action_type='SEND_MESSAGE',
            approval_status='EXECUTING',
            queued_at=datetime.utcnow(),
            execution_started_at=datetime.utcnow(),
            is_stale=False,
            audit_trail=[{
                'event': 'RETRY_SCHEDULED',
                'at': datetime.utcnow().isoformat(),
                'by': 'action_queue_worker',
                'data': {'attempt': 2, 'due_at': 0},
            }],
        )
        db.session.add(action)
        db.session.commit()
        events = []
        original_with_for_update = Query.with_for_update

        def track_owner_lock(user_ids):
            assert list(user_ids) == [user.id]
            events.append('user')
            return [(user.id, 'hashed')]

        def track_dependent_lock(query, *args, **kwargs):
            events.append('action')
            return original_with_for_update(query, *args, **kwargs)

        monkeypatch.setattr(
            user_action_service_module,
            'lock_user_rows_for_update',
            track_owner_lock,
        )
        monkeypatch.setattr(Query, 'with_for_update', track_dependent_lock)

        claimed = UserActionService().claim_for_worker(
            action.id,
            2,
            f'user-action:{action.id}',
            'retry-lock-order-token',
        )

        assert claimed.id == action.id
        assert events == ['user', 'action']


def test_smtp_executor_refuses_a_second_send_after_a_durable_pending_attempt(
    app,
    monkeypatch,
):
    with app.app_context():
        user, action = _user_action('SEND_OUTREACH')
        action.action_data = {
            'recipient_email': 'recipient@example.com',
            'subject': 'Subject',
            'message_body': 'Body',
        }
        connection = ExternalConnection(
            user_id=user.id,
            platform='EMAIL',
            connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND,
            smtp_host='smtp.example.com',
            smtp_username='sender@example.com',
            _encrypted_access_token='test-only',
        )
        db.session.add(connection)
        db.session.flush()
        content_hash = EmailSendLog.payload_hash(
            'recipient@example.com',
            'Subject',
            'Body',
        )
        db.session.add(EmailSendLog(
            user_id=user.id,
            action_id=action.id,
            connection_id=connection.id,
            recipient_email='recipient@example.com',
            subject='Subject',
            content_hash=content_hash,
            status='PENDING',
        ))
        db.session.commit()
        monkeypatch.setattr(
            ExternalConnection,
            'access_token',
            property(lambda _connection: 'test-password'),
        )

        with pytest.raises(RuntimeError, match='ambiguous after an interrupted attempt'):
            EmailSmtpExecutor().execute(
                action,
                user.id,
                connection_id=connection.id,
            )

        assert EmailSendLog.query.filter_by(action_id=action.id).count() == 1


def test_owner_can_resolve_ambiguous_delivery_without_rewriting_provider_log(app):
    with app.app_context():
        user, action = _user_action('SEND_OUTREACH')
        action.approval_status = 'FAILED'
        action.failure_reason = 'Delivery outcome is unknown'
        action.result_data = {
            'executor_type': 'EMAIL_SMTP',
            'execution_mode': 'LIVE_EXTERNAL_SEND',
            'delivery_status': 'AMBIGUOUS',
            'requires_manual_resolution': True,
        }
        db.session.add(EmailSendLog(
            user_id=user.id,
            action_id=action.id,
            recipient_email='recipient@example.com',
            subject='Subject',
            content_hash='x',
            status='PENDING',
        ))
        db.session.commit()

        resolved, created = UserActionService().resolve_ambiguous_delivery(
            action.id,
            user.id,
            'DELIVERED',
            'Recipient confirmed receipt.',
        )

        assert created is True
        assert resolved.approval_status == 'EXECUTED'
        assert resolved.failure_reason is None
        assert resolved.result_data['delivery_status'] == 'CONFIRMED_DELIVERED'
        assert resolved.result_data['manual_resolution']['note'] == 'Recipient confirmed receipt.'
        assert resolved.to_dict()['execution_mode'] == 'LIVE_EXTERNAL_SEND'
        assert EmailSendLog.query.filter_by(action_id=action.id, status='PENDING').count() == 1


@pytest.mark.parametrize('include_resolution_flag', [True, False])
def test_generic_manual_confirmation_cannot_bypass_ambiguous_delivery_verification(
    app,
    include_resolution_flag,
):
    with app.app_context():
        user, action = _user_action('SEND_OUTREACH')
        action.approval_status = 'MANUAL_SEND_REQUIRED'
        action.result_data = {
            'executor_type': 'EMAIL_SMTP',
            'execution_mode': 'LIVE_EXTERNAL_SEND',
            'delivery_status': 'AMBIGUOUS',
        }
        if include_resolution_flag:
            action.result_data = {
                **action.result_data,
                'requires_manual_resolution': True,
            }
        db.session.commit()

        with pytest.raises(
            ValueError,
            match='verified delivery resolution flow',
        ):
            UserActionService().confirm_manual_execution(
                action.id,
                user.id,
                True,
                'Confirmed from Action Center.',
            )

        db.session.rollback()
        persisted = db.session.get(UserAction, action.id)
        assert persisted.approval_status == 'MANUAL_SEND_REQUIRED'
        assert persisted.result_data['delivery_status'] == 'AMBIGUOUS'
        assert (
            persisted.result_data.get('requires_manual_resolution') is True
        ) == include_resolution_flag


@pytest.mark.parametrize(
    ('resolution', 'expected_status', 'expected_delivery_status'),
    [
        ('DELIVERED', 'EXECUTED', 'CONFIRMED_DELIVERED'),
        ('NOT_DELIVERED', 'FAILED', 'CONFIRMED_NOT_DELIVERED'),
    ],
)
def test_legacy_ambiguous_manual_action_has_owner_resolution_path(
    app,
    client,
    resolution,
    expected_status,
    expected_delivery_status,
):
    with app.app_context():
        user, action = _user_action('SEND_OUTREACH')
        action.approval_status = 'MANUAL_SEND_REQUIRED'
        action.result_data = {
            'execution_mode': 'LIVE_EXTERNAL_SEND',
            'executor_type': 'EMAIL_SMTP',
            'delivery_status': 'AMBIGUOUS',
            'reason': 'Legacy interrupted SMTP attempt.',
        }
        db.session.add(UserSession(
            user_id=user.id,
            session_token='legacy-ambiguous-resolution-token',
            expires_at=datetime.utcnow() + timedelta(hours=1),
        ))
        db.session.commit()
        action_id = action.id

    response = client.post(
        f'/api/v1/actions/{action_id}/resolve-ambiguous-delivery',
        headers={'Authorization': 'Bearer legacy-ambiguous-resolution-token'},
        json={
            'resolution': resolution,
            'note': 'Owner checked the recipient.',
        },
    )

    assert response.status_code == 200
    with app.app_context():
        persisted = db.session.get(UserAction, action_id)
        assert persisted.approval_status == expected_status
        assert persisted.result_data['delivery_status'] == expected_delivery_status
        assert persisted.result_data['requires_manual_resolution'] is False
        assert persisted.result_data['manual_resolution']['resolution'] == resolution


@pytest.mark.parametrize('confirmation', [False, None, 1, 'false'])
def test_manual_confirmation_service_requires_literal_true(confirmation):
    with pytest.raises(ValueError, match='confirmation must be true'):
        UserActionService().confirm_manual_execution(
            action_id=1,
            user_id=1,
            confirmation=confirmation,
            result_summary='Not executed.',
        )


@pytest.mark.parametrize(
    'payload',
    [
        ['not-an-object'],
        {'confirmation': 'true'},
        {'confirmation': 1},
        {'confirmation': True, 'result_summary': ['not-a-string']},
        {'confirmation': True, 'result_summary': {'text': 'not-a-string'}},
        {'confirmation': True, 'result_summary': None},
        {'confirmation': True, 'sent_at': ['not-a-string']},
        {'confirmation': True, 'sent_at': {'at': 'not-a-string'}},
        {'confirmation': True, 'sent_at': 123},
        {'confirmation': True, 'sent_at': None},
        {'confirmation': True, 'notes': ['not-a-string']},
        {'confirmation': True, 'notes': {'text': 'not-a-string'}},
        {'confirmation': True, 'notes': 123},
        {'confirmation': True, 'notes': None},
        {'confirmation': True, 'result_summary': 'x' * 2_001},
        {'confirmation': True, 'sent_at': 'x' * 65},
        {'confirmation': True, 'notes': 'x' * 5_001},
    ],
)
def test_manual_confirmation_endpoint_rejects_malformed_payloads_without_mutation(
    app,
    client,
    payload,
):
    with app.app_context():
        user, action = _user_action('SEND_MESSAGE')
        action.approval_status = 'MANUAL_SEND_REQUIRED'
        db.session.add(UserSession(
            user_id=user.id,
            session_token='manual-confirmation-validation-token',
            expires_at=datetime.utcnow() + timedelta(hours=1),
        ))
        db.session.commit()
        action_id = action.id

    response = client.post(
        f'/api/v1/actions/{action_id}/confirm-manual-execution',
        headers={'Authorization': 'Bearer manual-confirmation-validation-token'},
        json=payload,
    )

    assert response.status_code == 400
    with app.app_context():
        assert db.session.get(UserAction, action_id).approval_status == 'MANUAL_SEND_REQUIRED'


def test_manual_confirmation_rejects_oversized_body_without_mutation(app, client):
    with app.app_context():
        user, action = _user_action('SEND_MESSAGE')
        action.approval_status = 'MANUAL_SEND_REQUIRED'
        db.session.add(UserSession(
            user_id=user.id,
            session_token='manual-confirmation-size-token',
            expires_at=datetime.utcnow() + timedelta(hours=1),
        ))
        db.session.commit()
        action_id = action.id

    response = client.post(
        f'/api/v1/actions/{action_id}/confirm-manual-execution',
        headers={'Authorization': 'Bearer manual-confirmation-size-token'},
        data=(
            '{"confirmation":true,"notes":"'
            + ('x' * 16_384)
            + '"}'
        ),
        content_type='application/json',
    )

    assert response.status_code == 413
    assert response.json['error_code'] == 'MANUAL_CONFIRMATION_REQUEST_TOO_LARGE'
    with app.app_context():
        assert db.session.get(UserAction, action_id).approval_status == 'MANUAL_SEND_REQUIRED'


def test_manual_confirmation_projection_failure_is_retryable(app, client, monkeypatch):
    with app.app_context():
        user, action = _user_action('SEND_MESSAGE')
        action.approval_status = 'MANUAL_SEND_REQUIRED'
        db.session.add_all([
            TaskRecord(
                user_id=user.id,
                task_type='MANUAL_EXECUTION',
                title='Send the message',
                status='IN_PROGRESS',
                source_action_id=action.id,
            ),
            UserSession(
                user_id=user.id,
                session_token='manual-confirmation-retry-token',
                expires_at=datetime.utcnow() + timedelta(hours=1),
            ),
        ])
        db.session.commit()
        action_id = action.id

    original_projection = (
        VentureOperatingRecordService.record_manual_execution_confirmed
    )
    attempts = 0

    def fail_once(service, *args, **kwargs):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise RuntimeError('injected projection failure')
        return original_projection(service, *args, **kwargs)

    monkeypatch.setattr(
        VentureOperatingRecordService,
        'record_manual_execution_confirmed',
        fail_once,
    )
    url = f'/api/v1/actions/{action_id}/confirm-manual-execution'
    headers = {'Authorization': 'Bearer manual-confirmation-retry-token'}
    payload = {
        'confirmation': True,
        'result_summary': 'Message sent by the founder.',
    }

    failed = client.post(url, headers=headers, json=payload)

    assert failed.status_code == 500
    with app.app_context():
        action = db.session.get(UserAction, action_id)
        task = TaskRecord.query.filter_by(source_action_id=action_id).one()
        assert action.approval_status == 'MANUAL_SEND_REQUIRED'
        assert task.status == 'IN_PROGRESS'
        assert MetricRecord.query.filter_by(source_action_id=action_id).count() == 0

    retried = client.post(url, headers=headers, json=payload)

    assert retried.status_code == 200
    with app.app_context():
        action = db.session.get(UserAction, action_id)
        task = TaskRecord.query.filter_by(source_action_id=action_id).one()
        assert action.approval_status == 'EXECUTED'
        assert task.status == 'COMPLETED'
        assert MetricRecord.query.filter_by(
            source_action_id=action_id,
            metric_type='MANUAL_EXECUTION_COMPLETED',
        ).count() == 1


def test_manual_confirmation_duplicate_retry_does_not_duplicate_projection(app, client):
    with app.app_context():
        user, action = _user_action('SEND_MESSAGE')
        action.approval_status = 'MANUAL_SEND_REQUIRED'
        db.session.add_all([
            TaskRecord(
                user_id=user.id,
                task_type='MANUAL_EXECUTION',
                title='Send the message',
                status='IN_PROGRESS',
                source_action_id=action.id,
            ),
            UserSession(
                user_id=user.id,
                session_token='manual-confirmation-idempotency-token',
                expires_at=datetime.utcnow() + timedelta(hours=1),
            ),
        ])
        db.session.commit()
        action_id = action.id

    url = f'/api/v1/actions/{action_id}/confirm-manual-execution'
    headers = {'Authorization': 'Bearer manual-confirmation-idempotency-token'}
    first = client.post(
        url,
        headers=headers,
        json={
            'confirmation': True,
            'result_summary': 'Original confirmation.',
            'notes': 'Original notes.',
        },
    )
    with app.app_context():
        completed_at = TaskRecord.query.filter_by(
            source_action_id=action_id,
        ).one().completed_at
        assert completed_at is not None
        assert TaskRecord.query.filter_by(source_action_id=action_id).one().status == 'COMPLETED'
    duplicate = client.post(
        url,
        headers=headers,
        json={
            'confirmation': True,
            'result_summary': 'Duplicate retry.',
            'notes': 'Must not overwrite the original.',
        },
    )

    assert first.status_code == 200
    assert duplicate.status_code == 200
    assert duplicate.json['artifact'] == first.json['artifact']
    with app.app_context():
        action = db.session.get(UserAction, action_id)
        assert action.approval_status == 'EXECUTED'
        assert action.result_data['message'] == 'Original confirmation.'
        assert action.result_data['notes'] == 'Original notes.'
        assert TaskRecord.query.filter_by(
            source_action_id=action_id,
        ).one().completed_at == completed_at
        assert sum(
            entry.get('event') == 'EXECUTED'
            for entry in action.audit_trail
        ) == 1
        assert MetricRecord.query.filter_by(
            source_action_id=action_id,
            metric_type='MANUAL_EXECUTION_COMPLETED',
        ).count() == 1


def test_ambiguous_delivery_resolution_endpoint_is_owner_scoped_and_idempotent(
    app,
    client,
):
    with app.app_context():
        owner, action = _user_action('SEND_MESSAGE')
        other = User(
            username='delivery-resolution-other',
            email='delivery-resolution-other@example.com',
            password_hash='hashed',
        )
        db.session.add(other)
        db.session.flush()
        db.session.add_all([
            UserSession(
                user_id=owner.id,
                session_token='delivery-resolution-owner-token',
                expires_at=datetime.utcnow() + timedelta(hours=1),
            ),
            UserSession(
                user_id=other.id,
                session_token='delivery-resolution-other-token',
                expires_at=datetime.utcnow() + timedelta(hours=1),
            ),
        ])
        action.approval_status = 'FAILED'
        action.failure_reason = 'Delivery outcome is unknown'
        action.result_data = {
            'executor_type': 'EMAIL_SMTP',
            'delivery_status': 'AMBIGUOUS',
            'requires_manual_resolution': True,
        }
        db.session.commit()
        action_id = action.id

    url = f'/api/v1/actions/{action_id}/resolve-ambiguous-delivery'
    other_response = client.post(
        url,
        headers={'Authorization': 'Bearer delivery-resolution-other-token'},
        json={'resolution': 'NOT_DELIVERED'},
    )
    non_object_response = client.post(
        url,
        headers={'Authorization': 'Bearer delivery-resolution-owner-token'},
        json=['NOT_DELIVERED'],
    )
    with app.app_context():
        unresolved = db.session.get(UserAction, action_id)
        assert unresolved.result_data['requires_manual_resolution'] is True
    invalid_response = client.post(
        url,
        headers={'Authorization': 'Bearer delivery-resolution-owner-token'},
        json={'resolution': 'UNKNOWN'},
    )
    invalid_note_response = client.post(
        url,
        headers={'Authorization': 'Bearer delivery-resolution-owner-token'},
        json={'resolution': 'NOT_DELIVERED', 'note': {'unexpected': 'object'}},
    )
    first_response = client.post(
        url,
        headers={'Authorization': 'Bearer delivery-resolution-owner-token'},
        json={'resolution': 'NOT_DELIVERED', 'note': 'Recipient did not receive it.'},
    )
    retry_response = client.post(
        url,
        headers={'Authorization': 'Bearer delivery-resolution-owner-token'},
        json={'resolution': 'NOT_DELIVERED'},
    )
    conflicting_response = client.post(
        url,
        headers={'Authorization': 'Bearer delivery-resolution-owner-token'},
        json={'resolution': 'DELIVERED'},
    )

    assert other_response.status_code == 404
    assert non_object_response.status_code == 400
    assert non_object_response.json['error_code'] == 'INVALID_DELIVERY_RESOLUTION'
    assert invalid_response.status_code == 400
    assert invalid_note_response.status_code == 400
    assert first_response.status_code == 200
    assert first_response.json['action']['approval_status'] == 'FAILED'
    assert first_response.json['action']['failure_reason'] == 'Delivery outcome is unknown'
    assert first_response.json['manual_resolution']['resolution'] == 'NOT_DELIVERED'
    assert retry_response.status_code == 200
    assert retry_response.json['duplicate'] is True
    assert conflicting_response.status_code == 409
