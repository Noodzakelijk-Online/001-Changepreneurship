import hashlib
from datetime import datetime

import pytest
from cryptography.fernet import Fernet

from src.models.assessment import User, db
from src.models.data_consent_log import (
    CATEGORY_ACCOUNT_CONN,
    CATEGORY_OUTREACH,
    record_consent,
)
from src.models.email_send_log import EmailSendLog
from src.models.external_connection import (
    PERM_SEND,
    STATUS_ACTIVE,
    ExternalConnection,
)
from src.models.user_action import UserAction
from src.services.email_smtp_executor import (
    SMTP_CONNECTION_DAILY_LIMIT_ENV,
    SMTP_RECIPIENT_DAILY_LIMIT_ENV,
    SMTP_SUPPRESSION_LIST_ENV,
    _require_daily_send_capacity,
    _require_recipient_not_suppressed,
    EmailSmtpExecutor,
)
import src.services.email_smtp_executor as smtp_executor_module


def _delivery_rows():
    user = User(
        username="email-safety-owner",
        email="email-safety-owner@example.com",
        password_hash="hashed",
    )
    db.session.add(user)
    db.session.flush()
    connection = ExternalConnection(user_id=user.id, platform="EMAIL")
    action = UserAction(
        user_id=user.id,
        action_type="SEND_OUTREACH",
        action_data={
            "recipient_email": "recipient@example.com",
            "subject": "Subject",
            "message_body": "Message",
        },
        approval_status="EXECUTING",
        audit_trail=[],
    )
    db.session.add_all((connection, action))
    db.session.flush()
    db.session.add(EmailSendLog(
        user_id=user.id,
        action_id=action.id,
        connection_id=connection.id,
        recipient_email="recipient@example.com",
        subject="Subject",
        content_hash="a" * 64,
        status="FAILED",
    ))
    db.session.commit()
    return user.id, connection.id


def _executable_delivery(*, prior_attempt=False):
    user = User(
        username="smtp-executor-safety-owner",
        email="smtp-executor-safety-owner@example.com",
        password_hash="hashed",
    )
    db.session.add(user)
    db.session.flush()
    record_consent(user.id, CATEGORY_ACCOUNT_CONN, True)
    record_consent(user.id, CATEGORY_OUTREACH, True)
    connection = ExternalConnection(
        user_id=user.id,
        platform="EMAIL",
        connection_status=STATUS_ACTIVE,
        permission_level=PERM_SEND,
        external_account_email="sender@example.com",
        smtp_host="smtp.example.com",
        smtp_port=587,
        smtp_username="sender@example.com",
    )
    connection.access_token = "test-app-password"
    action_data = {
        "recipient_email": "recipient@example.com",
        "subject": "Reviewed subject",
        "message_body": "Reviewed message",
    }
    action = UserAction(
        user_id=user.id,
        action_type="SEND_OUTREACH",
        action_data=action_data,
        content_hash=UserAction.compute_content_hash("SEND_OUTREACH", action_data),
        approval_status="EXECUTING",
        audit_trail=[],
    )
    db.session.add_all((connection, action))
    db.session.flush()
    if prior_attempt:
        prior_action = UserAction(
            user_id=user.id,
            action_type="SEND_OUTREACH",
            approval_status="FAILED",
            audit_trail=[],
        )
        db.session.add(prior_action)
        db.session.flush()
        db.session.add(EmailSendLog(
            user_id=user.id,
            action_id=prior_action.id,
            connection_id=connection.id,
            recipient_email="recipient@example.com",
            subject="Earlier subject",
            content_hash="b" * 64,
            status="FAILED",
            created_at=datetime.utcnow(),
        ))
    db.session.commit()
    return action, user.id, connection.id


def test_suppression_list_blocks_case_variants_before_smtp_contact(monkeypatch):
    digest = hashlib.sha256(b"recipient@example.com").hexdigest()
    monkeypatch.setenv(SMTP_SUPPRESSION_LIST_ENV, digest)

    with pytest.raises(RuntimeError, match="recipient is suppressed"):
        _require_recipient_not_suppressed("Recipient@Example.com")


def test_daily_recipient_and_connection_attempt_caps_are_fail_closed(
    app,
    monkeypatch,
):
    with app.app_context():
        user_id, connection_id = _delivery_rows()
        monkeypatch.setenv(SMTP_RECIPIENT_DAILY_LIMIT_ENV, "1")
        monkeypatch.setenv(SMTP_CONNECTION_DAILY_LIMIT_ENV, "100")
        with pytest.raises(RuntimeError, match="recipient daily send limit"):
            _require_daily_send_capacity(
                EmailSendLog,
                user_id=user_id,
                connection_id=connection_id,
                recipient_email="RECIPIENT@example.com",
            )

        monkeypatch.setenv(SMTP_RECIPIENT_DAILY_LIMIT_ENV, "10")
        monkeypatch.setenv(SMTP_CONNECTION_DAILY_LIMIT_ENV, "1")
        with pytest.raises(RuntimeError, match="connection daily send limit"):
            _require_daily_send_capacity(
                EmailSendLog,
                user_id=user_id,
                connection_id=connection_id,
                recipient_email="different@example.com",
            )


def test_suppression_blocks_executor_before_attempt_or_provider_contact(
    app,
    monkeypatch,
):
    digest = hashlib.sha256(b"recipient@example.com").hexdigest()
    monkeypatch.setenv("ENCRYPTION_KEY", Fernet.generate_key().decode("ascii"))
    monkeypatch.setenv(SMTP_SUPPRESSION_LIST_ENV, digest)
    monkeypatch.setattr(
        smtp_executor_module,
        "_run_smtp_delivery_with_deadline",
        lambda *_args, **_kwargs: pytest.fail("suppressed recipient reached SMTP"),
    )
    with app.app_context():
        action, user_id, connection_id = _executable_delivery()
        with pytest.raises(RuntimeError, match="recipient is suppressed"):
            EmailSmtpExecutor().execute(
                action,
                user_id,
                connection_id=connection_id,
            )
        assert EmailSendLog.query.filter_by(action_id=action.id).count() == 0


def test_recipient_cap_blocks_executor_before_new_attempt_or_provider_contact(
    app,
    monkeypatch,
):
    monkeypatch.setenv("ENCRYPTION_KEY", Fernet.generate_key().decode("ascii"))
    monkeypatch.setenv(SMTP_SUPPRESSION_LIST_ENV, "none")
    monkeypatch.setenv(SMTP_RECIPIENT_DAILY_LIMIT_ENV, "1")
    monkeypatch.setenv(SMTP_CONNECTION_DAILY_LIMIT_ENV, "100")
    monkeypatch.setattr(
        smtp_executor_module,
        "_run_smtp_delivery_with_deadline",
        lambda *_args, **_kwargs: pytest.fail("capped recipient reached SMTP"),
    )
    with app.app_context():
        action, user_id, connection_id = _executable_delivery(prior_attempt=True)
        with pytest.raises(RuntimeError, match="recipient daily send limit"):
            EmailSmtpExecutor().execute(
                action,
                user_id,
                connection_id=connection_id,
            )
        assert EmailSendLog.query.filter_by(action_id=action.id).count() == 0
