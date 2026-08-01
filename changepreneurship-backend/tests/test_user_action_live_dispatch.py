"""
Tests for UserActionService.prepare_execution()'s queue-vs-manual decision.

Regression guard for a real bug fixed in Sprint 3: prepare_execution used to
decide the live-executor path purely by `action_type in LIVE_EXECUTABLE_TYPES`,
ignoring whether THIS user actually has a healthy connection. Once email action
types were added to LIVE_EXECUTABLE_TYPES, every user without an EMAIL
connection would have hit the live-executor code path and crashed instead of
safely falling back to MANUAL_SEND_REQUIRED. The fix requires
ActionExecutionPolicyService.evaluate().can_execute_live in addition to type
membership. Live-capable requests must now remain durable and queue-only; the
HTTP process must never contact the provider directly.
"""
import json
from datetime import datetime, timedelta

import pytest

from src.models.assessment import db, User, UserSession
from src.models.data_consent_log import (
    CATEGORY_ACCOUNT_CONN,
    CATEGORY_OUTREACH,
    record_consent,
)
from src.models.external_connection import ExternalConnection, STATUS_ACTIVE, PERM_SEND
from src.models.user_action import UserAction
from src.services.action_queue_worker import ActionQueueWorker, QUEUE_KEY
from src.services.user_action_service import UserActionService
import src.models.user_action as user_action_module


class RecordingRedis:
    def __init__(self):
        self.queue = []
        self.processing = []
        self.scheduled = {}

    def lpush(self, key, payload):
        assert key == QUEUE_KEY
        self.queue.insert(0, payload)

    def lrange(self, key, start, end):
        assert start == 0 and end == -1
        if key == QUEUE_KEY:
            return list(self.queue)
        return list(self.processing)

    def zscore(self, _key, payload):
        return self.scheduled.get(payload)

    def eval(self, _script, keys, *args):
        assert keys == 3
        queue_key, _processing_key, _scheduled_key, payload = args
        if (
            payload in self.queue
            or payload in self.processing
            or payload in self.scheduled
        ):
            return 1
        self.lpush(queue_key, payload)
        return 2


def _use_recording_queue(monkeypatch, redis):
    monkeypatch.setattr(
        UserActionService,
        "_enqueue_live_action",
        staticmethod(
            lambda action_id: ActionQueueWorker(redis).ensure_enqueued(action_id)
        ),
    )


def _make_user(email="dispatchuser@example.com", *, outreach_consent=True):
    user = User(username=email.split("@")[0], email=email, password_hash="hashed")
    db.session.add(user)
    db.session.flush()
    record_consent(user.id, CATEGORY_ACCOUNT_CONN, True)
    if outreach_consent:
        record_consent(user.id, CATEGORY_OUTREACH, True)
    return user


def _with_email_types_live(monkeypatch):
    monkeypatch.setattr(
        user_action_module, "LIVE_EXECUTABLE_TYPES",
        {"SEND_VALIDATION_OUTREACH", "VALIDATION_OUTREACH", "SEND_MESSAGE", "SEND_OUTREACH"},
    )


def _approve_email_action(service, action, user_id):
    digest = action.to_dict()["content_hash"]
    service.approve_action(
        action.id,
        user_id,
        acknowledged_content_hash=digest,
    )
    return digest


def test_user_without_connection_falls_back_to_manual_even_though_type_is_live_executable(app, monkeypatch):
    _with_email_types_live(monkeypatch)
    svc = UserActionService()

    with app.app_context():
        user = _make_user()
        db.session.commit()
        action = svc.propose_action(
            user_id=user.id,
            action_type="SEND_VALIDATION_OUTREACH",
            action_data={"recipient_email": "x@example.com", "subject": "hi", "message_body": "hi"},
        )
        digest = _approve_email_action(svc, action, user.id)

        result = svc.prepare_execution(
            action_id=action.id,
            user_id=user.id,
            acknowledged_content_hash=digest,
        )

        assert result["action"]["approval_status"] == "MANUAL_SEND_REQUIRED"
        assert result["execution_policy"]["blocked_reason"] == "missing_connection"


def test_user_with_healthy_connection_is_queued_without_provider_dispatch(app, monkeypatch):
    _with_email_types_live(monkeypatch)
    redis = RecordingRedis()
    _use_recording_queue(monkeypatch, redis)

    def fake_execute(self, action, user_id, venture_id=None, connection_id=None):
        pytest.fail("HTTP/service execution must not contact the email provider")

    from src.services.email_smtp_executor import EmailSmtpExecutor
    monkeypatch.setattr(EmailSmtpExecutor, "execute", fake_execute)

    svc = UserActionService()

    with app.app_context():
        user = _make_user()
        db.session.commit()
        conn = ExternalConnection(
            user_id=user.id, platform="EMAIL", connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND,
        )
        db.session.add(conn)
        db.session.flush()

        action = svc.propose_action(
            user_id=user.id,
            action_type="SEND_VALIDATION_OUTREACH",
            action_data={"recipient_email": "x@example.com", "subject": "hi", "message_body": "hi"},
        )
        digest = _approve_email_action(svc, action, user.id)

        result = svc.prepare_execution(
            action_id=action.id,
            user_id=user.id,
            acknowledged_content_hash=digest,
        )
        duplicate = svc.prepare_execution(
            action_id=action.id,
            user_id=user.id,
            acknowledged_content_hash=digest,
        )

        assert result["action"]["approval_status"] == "APPROVED"
        assert result["artifact"]["artifact_type"] == "ACTION_EXECUTION_QUEUED"
        assert result["artifact"]["execution_pending"] is True
        assert result["artifact"]["provider_contacted"] is False
        assert result["artifact"]["queue_notification_accepted"] is True
        assert result["execution_policy"]["connection_id"] == conn.id
        assert duplicate["action"]["approval_status"] == "APPROVED"
        assert len(redis.queue) == 1
        assert json.loads(redis.queue[0]) == {"action_id": action.id, "attempt": 1}
        persisted = db.session.get(UserAction, action.id)
        assert persisted.queued_at is not None
        assert sum(
            entry.get("event") == "EXECUTION_REQUESTED"
            for entry in persisted.audit_trail
        ) == 1


def test_user_without_outreach_consent_is_not_queued(
    app,
    monkeypatch,
):
    _with_email_types_live(monkeypatch)
    redis = RecordingRedis()
    _use_recording_queue(monkeypatch, redis)
    svc = UserActionService()

    with app.app_context():
        user = _make_user(
            "missing-outreach-consent@example.com",
            outreach_consent=False,
        )
        db.session.add(ExternalConnection(
            user_id=user.id,
            platform="EMAIL",
            connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND,
        ))
        action = svc.propose_action(
            user_id=user.id,
            action_type="SEND_VALIDATION_OUTREACH",
            action_data={
                "recipient_email": "x@example.com",
                "subject": "hi",
                "message_body": "hi",
            },
        )
        digest = _approve_email_action(svc, action, user.id)

        result = svc.prepare_execution(
            action.id,
            user.id,
            acknowledged_content_hash=digest,
        )

        assert result["action"]["approval_status"] == "MANUAL_SEND_REQUIRED"
        assert result["execution_policy"]["blocked_reason"] == (
            "missing_outreach_consent"
        )
        assert redis.queue == []


def test_sandbox_outreach_is_queued_without_any_connection(app, monkeypatch):
    """Sandbox remains live-capable, but only the leased worker may dispatch it."""
    monkeypatch.setattr(user_action_module, "LIVE_EXECUTABLE_TYPES", {"SANDBOX_OUTREACH"})
    redis = RecordingRedis()
    _use_recording_queue(monkeypatch, redis)

    def fake_sandbox_execute(self, action, user_id, venture_id=None, connection_id=None):
        pytest.fail("HTTP/service execution must not contact the sandbox provider")

    from src.services.sandbox_webhook_executor import SandboxWebhookExecutor
    monkeypatch.setattr(SandboxWebhookExecutor, "execute", fake_sandbox_execute)

    svc = UserActionService()

    with app.app_context():
        user = _make_user()
        db.session.commit()
        action = svc.propose_action(
            user_id=user.id, action_type="SANDBOX_OUTREACH", action_data={},
        )
        svc.approve_action(action.id, user.id)

        result = svc.prepare_execution(action_id=action.id, user_id=user.id)

        assert result["action"]["approval_status"] == "APPROVED"
        assert result["artifact"]["execution_pending"] is True
        assert result["artifact"]["provider_contacted"] is False
        assert len(redis.queue) == 1


def test_live_execute_reports_durable_recovery_when_redis_is_unavailable(
    app,
    monkeypatch,
):
    monkeypatch.setattr(user_action_module, "LIVE_EXECUTABLE_TYPES", {"SANDBOX_OUTREACH"})
    monkeypatch.setattr(
        UserActionService,
        "_enqueue_live_action",
        staticmethod(lambda _action_id: False),
    )

    with app.app_context():
        user = _make_user("queue-recovery@example.com")
        db.session.commit()
        action = UserAction(
            user_id=user.id,
            action_type="SANDBOX_OUTREACH",
            approval_status="APPROVED",
            audit_trail=[],
        )
        db.session.add(action)
        db.session.commit()

        result = UserActionService().prepare_execution(action.id, user.id)

        assert result["action"]["approval_status"] == "APPROVED"
        assert result["artifact"]["queue_notification_accepted"] is False
        assert result["artifact"]["recovery_pending"] is True
        assert result["artifact"]["provider_contacted"] is False


def test_worker_cannot_claim_live_approval_before_explicit_execute(app):
    with app.app_context():
        user = _make_user("approval-is-not-dispatch@example.com")
        action = UserAction(
            user_id=user.id,
            action_type="SANDBOX_OUTREACH",
            approval_status="APPROVED",
            audit_trail=[],
        )
        db.session.add(action)
        db.session.commit()

        claimed = UserActionService().claim_for_worker(
            action.id,
            1,
            f"user-action:{action.id}",
            "worker-before-execute",
        )

        assert claimed is None
        persisted = db.session.get(UserAction, action.id)
        assert persisted.approval_status == "APPROVED"
        assert persisted.queued_at is None


def test_live_execute_reuses_existing_worker_or_terminal_state(app, monkeypatch):
    monkeypatch.setattr(user_action_module, "LIVE_EXECUTABLE_TYPES", {"SANDBOX_OUTREACH"})
    monkeypatch.setattr(
        UserActionService,
        "_enqueue_live_action",
        staticmethod(
            lambda _action_id: pytest.fail(
                "an executing or terminal action must not be requeued"
            )
        ),
    )

    with app.app_context():
        user = _make_user("existing-worker-state@example.com")
        action = UserAction(
            user_id=user.id,
            action_type="SANDBOX_OUTREACH",
            approval_status="EXECUTING",
            audit_trail=[],
        )
        db.session.add(action)
        db.session.commit()
        service = UserActionService()

        executing = service.prepare_execution(action.id, user.id)
        assert executing["artifact"]["artifact_type"] == "ACTION_EXECUTION_IN_PROGRESS"
        assert executing["artifact"]["execution_pending"] is True

        action.approval_status = "EXECUTED"
        action.result_data = {"provider_receipt": "receipt-1"}
        db.session.commit()

        completed = service.prepare_execution(action.id, user.id)
        assert completed["artifact"]["provider_receipt"] == "receipt-1"
        assert completed["artifact"]["execution_pending"] is False


def test_execute_endpoint_is_idempotent_and_returns_accepted_without_dispatch(
    app,
    client,
    monkeypatch,
):
    monkeypatch.setattr(user_action_module, "LIVE_EXECUTABLE_TYPES", {"SANDBOX_OUTREACH"})
    redis = RecordingRedis()
    _use_recording_queue(monkeypatch, redis)

    from src.services.sandbox_webhook_executor import SandboxWebhookExecutor

    monkeypatch.setattr(
        SandboxWebhookExecutor,
        "execute",
        lambda *_args, **_kwargs: pytest.fail(
            "POST execute must not contact the sandbox provider"
        ),
    )

    with app.app_context():
        user = _make_user("queued-endpoint@example.com")
        db.session.add(UserSession(
            user_id=user.id,
            session_token="queued-endpoint-token",
            expires_at=datetime.utcnow() + timedelta(hours=1),
        ))
        action = UserAction(
            user_id=user.id,
            action_type="SANDBOX_OUTREACH",
            approval_status="APPROVED",
            audit_trail=[],
        )
        db.session.add(action)
        db.session.commit()
        action_id = action.id

    headers = {"Authorization": "Bearer queued-endpoint-token"}
    first = client.post(f"/api/v1/actions/{action_id}/execute", headers=headers)
    second = client.post(f"/api/v1/actions/{action_id}/execute", headers=headers)

    assert first.status_code == 202
    assert second.status_code == 202
    assert first.json["action"]["approval_status"] == "APPROVED"
    assert first.json["artifact"]["execution_pending"] is True
    assert first.json["artifact"]["provider_contacted"] is False
    assert len(redis.queue) == 1
    with app.app_context():
        action = db.session.get(UserAction, action_id)
        assert action.approval_status == "APPROVED"
        assert action.queued_at is not None
        assert sum(
            entry.get("event") == "EXECUTION_REQUESTED"
            for entry in action.audit_trail
        ) == 1
