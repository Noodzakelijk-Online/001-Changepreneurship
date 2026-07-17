"""
Tests for UserActionService.prepare_execution()'s live-vs-manual decision (Sprint 3).

Regression guard for a real bug fixed in Sprint 3: prepare_execution used to
decide the live-executor path purely by `action_type in LIVE_EXECUTABLE_TYPES`,
ignoring whether THIS user actually has a healthy connection. Once email action
types were added to LIVE_EXECUTABLE_TYPES, every user without an EMAIL
connection would have hit the live-executor code path and crashed instead of
safely falling back to MANUAL_SEND_REQUIRED. The fix requires
ActionExecutionPolicyService.evaluate().can_execute_live in addition to type
membership. These tests exercise prepare_execution() end-to-end (not just the
policy in isolation) to lock that fix in.
"""
from src.models.assessment import db, User
from src.models.external_connection import ExternalConnection, STATUS_ACTIVE, PERM_SEND
from src.services.user_action_service import UserActionService
import src.models.user_action as user_action_module


def _make_user(email="dispatchuser@example.com"):
    user = User(username=email.split("@")[0], email=email, password_hash="hashed")
    db.session.add(user)
    db.session.flush()
    return user


def _with_email_types_live(monkeypatch):
    monkeypatch.setattr(
        user_action_module, "LIVE_EXECUTABLE_TYPES",
        {"SEND_VALIDATION_OUTREACH", "VALIDATION_OUTREACH", "SEND_MESSAGE", "SEND_OUTREACH"},
    )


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
        svc.approve_action(action.id, user.id)

        result = svc.prepare_execution(action_id=action.id, user_id=user.id)

        assert result["action"]["approval_status"] == "MANUAL_SEND_REQUIRED"
        assert result["execution_policy"]["blocked_reason"] == "missing_connection"


def test_user_with_healthy_connection_goes_live_and_executor_is_invoked(app, monkeypatch):
    _with_email_types_live(monkeypatch)

    calls = {}

    def fake_execute(self, action, user_id, venture_id=None, connection_id=None):
        calls["invoked"] = True
        calls["connection_id"] = connection_id
        return {
            "artifact_type": "EMAIL_SMTP_DELIVERY",
            "execution_mode": "LIVE_EXTERNAL_SEND",
            "executor_type": "EMAIL_SMTP",
            "connection_id": connection_id,
            "result_summary": "fake send",
            "manual_confirmation_required": False,
        }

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
        svc.approve_action(action.id, user.id)

        result = svc.prepare_execution(action_id=action.id, user_id=user.id)

        assert calls.get("invoked") is True
        assert calls.get("connection_id") == conn.id
        assert result["action"]["approval_status"] == "EXECUTED"
        assert result["artifact"]["executor_type"] == "EMAIL_SMTP"


def test_sandbox_outreach_still_goes_live_without_any_connection(app, monkeypatch):
    """Confirms the fix didn't regress SANDBOX_OUTREACH's pre-existing no-connection-needed behavior."""
    monkeypatch.setattr(user_action_module, "LIVE_EXECUTABLE_TYPES", {"SANDBOX_OUTREACH"})

    def fake_sandbox_execute(self, action, user_id, venture_id=None, connection_id=None):
        return {
            "artifact_type": "SANDBOX_WEBHOOK_DELIVERY",
            "execution_mode": "LIVE_EXTERNAL_SEND",
            "executor_type": "SANDBOX_WEBHOOK",
            "manual_confirmation_required": False,
        }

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

        assert result["action"]["approval_status"] == "EXECUTED"
