import logging
import smtplib
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.models.assessment import User, db
from src.models.data_consent_log import (
    CATEGORY_ACCOUNT_CONN,
    CATEGORY_OUTREACH,
    record_consent,
)
from src.models.email_send_log import EmailSendLog
from src.models.external_connection import PERM_SEND, STATUS_ACTIVE, ExternalConnection
from src.models.user_action import UserAction
from src.routes import ai_routes
from src.services import email_smtp_executor as smtp_executor_module
from src.services.email_smtp_executor import EmailSmtpExecutor

BACKEND_ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "relative_path",
    (
        "src/routes/ai_routes.py",
        "src/services/action_queue_worker.py",
        "src/services/email_smtp_executor.py",
    ),
)
def test_external_failure_paths_do_not_emit_raw_exception_details(relative_path):
    source = (BACKEND_ROOT / relative_path).read_text(encoding="utf-8")

    assert "logger.exception" not in source
    assert "exc_info=True" not in source
    assert "str(e)" not in source
    assert "str(exc)" not in source
    assert "{e}" not in source
    assert "{exc}" not in source


@pytest.mark.parametrize(
    "path",
    (
        "/api/ai/consensus",
        "/api/ai/executive-summary",
        "/api/ai/dashboard/executive-summary",
    ),
)
def test_consensus_routes_return_and_log_only_stable_failure_data(
    client,
    monkeypatch,
    caplog,
    path,
):
    private_detail = "founder-plan=private provider-token=private"

    monkeypatch.setattr(
        ai_routes,
        "verify_session_token",
        lambda: (SimpleNamespace(id=42), object(), None, 200),
    )
    monkeypatch.setattr(ai_routes, "has_consent", lambda *_args: True)

    def fail_collection(_user_id):
        raise RuntimeError(private_detail)

    monkeypatch.setattr(ai_routes, "collect_assessment_data", fail_collection)

    with caplog.at_level(logging.ERROR, logger="src.routes.ai_routes"):
        response = client.get(path)

    assert response.status_code == 500
    assert response.get_json()["error"] == "Unable to generate AI consensus"
    assert response.get_json()["error_code"] == "AI_CONSENSUS_FAILED"
    assert private_detail not in response.get_data(as_text=True)
    assert private_detail not in caplog.text
    assert "user_id=42" in caplog.text
    assert "RuntimeError" in caplog.text


def test_smtp_failure_record_log_and_exception_hide_provider_detail(
    app,
    monkeypatch,
    caplog,
):
    private_detail = b"535 auth rejected provider-token=private"
    provider_error = smtplib.SMTPAuthenticationError(535, private_detail)

    def fail_delivery(_delivery, _timeout):
        raise smtp_executor_module._SmtpDeliveryFailure(
            smtp_executor_module._smtp_failure_code(provider_error),
            type(provider_error).__name__,
            smtp_executor_module._smtp_failure_proves_not_accepted(
                provider_error,
            ),
            False,
        )

    with app.app_context():
        user = User(
            username="smtp-error-privacy",
            email="smtp-error-privacy@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        record_consent(user.id, CATEGORY_ACCOUNT_CONN, True)
        record_consent(user.id, CATEGORY_OUTREACH, True)
        action = UserAction(
            user_id=user.id,
            action_type="SEND_OUTREACH",
            approval_status="EXECUTING",
            action_data={
                "recipient_email": "recipient-private@example.test",
                "subject": "Private subject",
                "message_body": "Private founder message",
            },
            audit_trail=[],
        )
        connection = ExternalConnection(
            user_id=user.id,
            platform="EMAIL",
            connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND,
            smtp_host="smtp.private-provider.test",
            smtp_username="sender@example.test",
            _encrypted_access_token="test-only",
        )
        db.session.add_all((action, connection))
        db.session.commit()

        monkeypatch.setattr(
            ExternalConnection,
            "access_token",
            property(lambda _connection: "test-password"),
        )
        monkeypatch.setattr(
            smtp_executor_module,
            "_run_smtp_delivery_with_deadline",
            fail_delivery,
        )
        monkeypatch.setattr(
            smtp_executor_module.socket,
            "getaddrinfo",
            lambda _host, port, **_kwargs: [
                (
                    smtp_executor_module.socket.AF_INET,
                    smtp_executor_module.socket.SOCK_STREAM,
                    smtp_executor_module.socket.IPPROTO_TCP,
                    "",
                    ("8.8.8.8", port),
                )
            ],
        )
        monkeypatch.setattr(
            smtp_executor_module,
            "require_capability_enabled",
            lambda *_args: None,
        )

        with caplog.at_level(
            logging.ERROR,
            logger="src.services.email_smtp_executor",
        ), pytest.raises(RuntimeError) as raised:
            EmailSmtpExecutor().execute(
                action,
                user.id,
                connection_id=connection.id,
            )

        db.session.expire_all()
        persisted = EmailSendLog.query.filter_by(action_id=action.id).one()

        assert str(raised.value) == (
            "Email delivery failed "
            "[SMTP_AUTHENTICATION_FAILED (SMTPAuthenticationError)]"
        )
        assert raised.value.__cause__ is None
        assert persisted.smtp_response == (
            "SMTP_AUTHENTICATION_FAILED (SMTPAuthenticationError)"
        )
        assert persisted.status == "FAILED"

    private_text = private_detail.decode()
    assert private_text not in caplog.text
    assert private_text not in str(raised.value)
    assert "recipient-private@example.test" not in caplog.text
    assert "smtp.private-provider.test" not in caplog.text
    assert "action_id=" in caplog.text
    assert "SMTPAuthenticationError" in caplog.text


@pytest.mark.parametrize(
    ("exception", "expected_code"),
    (
        (
            smtplib.SMTPAuthenticationError(535, b"private"),
            "SMTP_AUTHENTICATION_FAILED",
        ),
        (
            smtplib.SMTPRecipientsRefused(
                {"private@example.test": (550, b"private")}
            ),
            "SMTP_RECIPIENT_REJECTED",
        ),
        (
            smtplib.SMTPSenderRefused(550, b"private", "private@example.test"),
            "SMTP_SENDER_REJECTED",
        ),
        (
            smtplib.SMTPConnectError(421, b"private"),
            "SMTP_CONNECTION_FAILED",
        ),
        (smtplib.SMTPServerDisconnected("private"), "SMTP_CONNECTION_FAILED"),
        (OSError("private"), "SMTP_CONNECTION_FAILED"),
        (RuntimeError("private"), "SMTP_SECURITY_REQUIREMENT_FAILED"),
        (smtplib.SMTPException("private"), "SMTP_DELIVERY_FAILED"),
    ),
)
def test_smtp_failure_classification_uses_only_stable_codes(
    exception,
    expected_code,
):
    assert smtp_executor_module._smtp_failure_code(exception) == expected_code


@pytest.mark.parametrize("error_class", ("RuntimeError", "ProviderUnavailable"))
def test_user_action_serialization_redacts_legacy_worker_exception_details(
    error_class,
):
    private_detail = "provider-token=private founder-plan=private"
    action = UserAction(
        user_id=1,
        action_type="SEND_OUTREACH",
        approval_status="FAILED",
        failure_reason=f"{error_class}: {private_detail}",
        audit_trail=[
            {
                "event": "FAILED",
                "data": {"reason": f"{error_class}: {private_detail}"},
            },
        ],
    )

    serialized = action.to_dict()

    assert serialized["failure_reason"] == (
        f"ACTION_EXECUTION_FAILED ({error_class})"
    )
    assert serialized["audit_trail"][0]["data"]["reason"] == (
        f"ACTION_EXECUTION_FAILED ({error_class})"
    )
    assert private_detail not in repr(serialized)
    assert action.failure_reason == f"{error_class}: {private_detail}"
