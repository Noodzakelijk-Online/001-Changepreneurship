import base64
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic, sleep
from uuid import uuid4

import pytest
from flask import Flask
from sqlalchemy import delete, text

from src.models.assessment import User, db
from src.models.data_consent_log import (
    CATEGORY_ACCOUNT_CONN,
    CATEGORY_OUTREACH,
    has_consent,
    lock_user_consent_state,
    record_consent,
)
from src.models.email_send_log import EmailSendLog
from src.models.external_connection import (
    PERM_SEND,
    STATUS_ACTIVE,
    STATUS_REVOKED,
    ExternalConnection,
)
from src.models.user_action import UserAction
from src.services import email_smtp_executor as smtp_executor_module
from src.services.email_smtp_executor import EmailSmtpExecutor
from tests.postgres_runtime import require_disposable_postgres_runtime_url

TEST_FERNET_KEY = base64.urlsafe_b64encode(bytes(range(32))).decode("ascii")


@pytest.fixture
def postgres_smtp_app():
    database_url = require_disposable_postgres_runtime_url()

    app = Flask(f"postgres-smtp-boundary-{uuid4().hex}")
    app.config.update(
        SQLALCHEMY_DATABASE_URI=database_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        TESTING=True,
    )
    db.init_app(app)
    tracked_user_ids = []
    with app.app_context():
        assert db.engine.dialect.name == "postgresql"

    yield app, tracked_user_ids

    with app.app_context():
        db.session.remove()
        for user_id in tracked_user_ids:
            with db.engine.begin() as connection:
                connection.execute(
                    text(
                        "SELECT set_config("
                        "'app.automation_job_erasure_user_id', :user_id, true)"
                    ),
                    {"user_id": str(user_id)},
                )
                connection.execute(
                    text(
                        "SELECT set_config("
                        "'app.data_consent_erasure_user_id', :user_id, true)"
                    ),
                    {"user_id": str(user_id)},
                )
                connection.execute(
                    delete(User.__table__).where(User.id == user_id)
                )
        db.engine.dispose()


def _seed_smtp_action(
    app,
    tracked_user_ids,
    *,
    granted_categories=(CATEGORY_ACCOUNT_CONN, CATEGORY_OUTREACH),
    foreign_connection=False,
):
    suffix = uuid4().hex
    with app.app_context():
        user = User(
            username=f"smtp-pg-{suffix}",
            email=f"smtp-pg-{suffix}@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        tracked_user_ids.append(user.id)
        for category in granted_categories:
            record_consent(user.id, category, True)

        connection_owner = user
        if foreign_connection:
            connection_owner = User(
                username=f"smtp-pg-foreign-{suffix}",
                email=f"smtp-pg-foreign-{suffix}@example.test",
                password_hash="hashed",
            )
            db.session.add(connection_owner)
            db.session.flush()
            tracked_user_ids.append(connection_owner.id)

        connection = ExternalConnection(
            user_id=connection_owner.id,
            platform="EMAIL",
            connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND,
            smtp_host="smtp.example.test",
            smtp_port=465,
            smtp_username="provider-login-123",
            external_account_email="sender@example.test",
        )
        connection.access_token = "test-password"
        action = UserAction(
            user_id=user.id,
            action_type="SEND_OUTREACH",
            approval_status="EXECUTING",
            action_data={
                "recipient_email": "recipient@example.test",
                "subject": "Subject",
                "message_body": "Body",
            },
            audit_trail=[],
        )
        db.session.add_all((connection, action))
        db.session.commit()
        return user.id, connection.id, action.id


def _execute(
    app,
    user_id,
    connection_id,
    action_id,
    *,
    application_name=None,
):
    with app.app_context():
        try:
            if application_name is not None:
                db.session.execute(
                    text(
                        "SELECT set_config("
                        "'application_name', :application_name, true)"
                    ),
                    {"application_name": application_name},
                )
            action = db.session.get(UserAction, action_id)
            return EmailSmtpExecutor().execute(
                action,
                user_id,
                connection_id=connection_id,
            )
        finally:
            db.session.remove()


def _revoke_connection(
    app,
    user_id,
    connection_id,
    *,
    started=None,
    finished=None,
    application_name=None,
    user_locked=None,
    continue_after_user_lock=None,
):
    with app.app_context():
        try:
            if application_name is not None:
                db.session.execute(
                    text(
                        "SELECT set_config("
                        "'application_name', :application_name, true)"
                    ),
                    {"application_name": application_name},
                )
            if started is not None:
                started.set()
            lock_user_consent_state(user_id)
            if user_locked is not None:
                user_locked.set()
            if continue_after_user_lock is not None:
                assert continue_after_user_lock.wait(timeout=10)
            connection = (
                ExternalConnection.query
                .filter_by(id=connection_id, user_id=user_id)
                .with_for_update()
                .one()
            )
            connection.revoke()
            db.session.commit()
            if finished is not None:
                finished.set()
        finally:
            db.session.remove()


def _assert_database_lock_wait(app, application_name):
    deadline = monotonic() + 5
    with app.app_context():
        try:
            while monotonic() < deadline:
                waiting = db.session.execute(
                    text(
                        """
                        SELECT EXISTS (
                            SELECT 1
                            FROM pg_catalog.pg_locks AS lock
                            JOIN pg_catalog.pg_stat_activity AS activity
                              ON activity.pid = lock.pid
                            WHERE activity.datname = current_database()
                              AND activity.application_name = :application_name
                              AND lock.granted = false
                              AND activity.wait_event_type = 'Lock'
                        )
                        """
                    ),
                    {"application_name": application_name},
                ).scalar_one()
                db.session.rollback()
                if waiting:
                    return
                sleep(0.02)
        finally:
            db.session.remove()
    pytest.fail(
        f"PostgreSQL did not expose a lock waiter for {application_name}"
    )


def _allow_test_smtp_destination(monkeypatch):
    monkeypatch.setattr(
        smtp_executor_module,
        "validate_smtp_destination",
        lambda *_args, **_kwargs: (
            "smtp.example.test",
            465,
            ("8.8.8.8",),
        ),
    )


def _forbid_smtp_delivery(monkeypatch):
    monkeypatch.setattr(
        smtp_executor_module,
        "_run_smtp_delivery_with_deadline",
        lambda *_args, **_kwargs: pytest.fail("SMTP must not be contacted"),
    )


@pytest.mark.parametrize(
    ("granted_categories", "foreign_connection", "expected_error"),
    (
        ((CATEGORY_OUTREACH,), False, CATEGORY_ACCOUNT_CONN),
        ((CATEGORY_ACCOUNT_CONN,), False, CATEGORY_OUTREACH),
        (
            (CATEGORY_ACCOUNT_CONN, CATEGORY_OUTREACH),
            True,
            "No active EMAIL connection",
        ),
    ),
)
def test_postgres_smtp_requires_consent_and_owner_bound_connection(
    postgres_smtp_app,
    monkeypatch,
    granted_categories,
    foreign_connection,
    expected_error,
):
    app, tracked_user_ids = postgres_smtp_app
    monkeypatch.setenv("ENCRYPTION_KEY", TEST_FERNET_KEY)
    _forbid_smtp_delivery(monkeypatch)
    _allow_test_smtp_destination(monkeypatch)
    user_id, connection_id, action_id = _seed_smtp_action(
        app,
        tracked_user_ids,
        granted_categories=granted_categories,
        foreign_connection=foreign_connection,
    )

    with pytest.raises(RuntimeError, match=expected_error):
        _execute(app, user_id, connection_id, action_id)

    with app.app_context():
        assert EmailSendLog.query.filter_by(action_id=action_id).count() == 0


def test_postgres_smtp_initial_user_then_action_order_avoids_erasure_deadlock(
    postgres_smtp_app,
    monkeypatch,
):
    app, tracked_user_ids = postgres_smtp_app
    monkeypatch.setenv("ENCRYPTION_KEY", TEST_FERNET_KEY)
    _forbid_smtp_delivery(monkeypatch)
    _allow_test_smtp_destination(monkeypatch)
    user_id, connection_id, action_id = _seed_smtp_action(
        app,
        tracked_user_ids,
    )

    owner_locked = Event()
    allow_action_lock = Event()
    sender_application_name = f"p116-user-action-sender-{uuid4().hex}"

    def lock_like_account_erasure():
        with app.app_context():
            try:
                lock_user_consent_state(user_id)
                owner_locked.set()
                assert allow_action_lock.wait(timeout=10)
                action = (
                    UserAction.query
                    .filter_by(id=action_id, user_id=user_id)
                    .with_for_update()
                    .one()
                )
                action.approval_status = "FAILED"
                db.session.commit()
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=2) as executor:
        erasing = executor.submit(lock_like_account_erasure)
        assert owner_locked.wait(timeout=10)
        sending = executor.submit(
            _execute,
            app,
            user_id,
            connection_id,
            action_id,
            application_name=sender_application_name,
        )

        # The sender must wait for User. If it locked UserAction first, allowing
        # the erasure-shaped transaction to continue would create a deadlock.
        _assert_database_lock_wait(app, sender_application_name)
        allow_action_lock.set()
        erasing.result(timeout=20)
        with pytest.raises(RuntimeError, match="requires.*EXECUTING"):
            sending.result(timeout=20)

    with app.app_context():
        assert EmailSendLog.query.filter_by(action_id=action_id).count() == 0
        assert db.session.get(UserAction, action_id).approval_status == "FAILED"


@pytest.mark.parametrize(
    "revoked_category",
    (CATEGORY_ACCOUNT_CONN, CATEGORY_OUTREACH),
)
def test_postgres_smtp_revocation_before_final_boundary_blocks_send(
    postgres_smtp_app,
    monkeypatch,
    revoked_category,
):
    app, tracked_user_ids = postgres_smtp_app
    monkeypatch.setenv("ENCRYPTION_KEY", TEST_FERNET_KEY)
    monkeypatch.setattr(
        smtp_executor_module,
        "require_capability_enabled",
        lambda *_args: None,
    )
    _forbid_smtp_delivery(monkeypatch)
    _allow_test_smtp_destination(monkeypatch)
    user_id, connection_id, action_id = _seed_smtp_action(
        app,
        tracked_user_ids,
    )

    final_boundary_waiting = Event()
    release_final_boundary = Event()
    original_require_consents = smtp_executor_module._require_smtp_consents

    def pause_final_boundary(boundary_user_id, *, for_update=False):
        if for_update:
            final_boundary_waiting.set()
            assert release_final_boundary.wait(timeout=10)
        return original_require_consents(
            boundary_user_id,
            for_update=for_update,
        )

    monkeypatch.setattr(
        smtp_executor_module,
        "_require_smtp_consents",
        pause_final_boundary,
    )

    with ThreadPoolExecutor(max_workers=1) as executor:
        sending = executor.submit(
            _execute,
            app,
            user_id,
            connection_id,
            action_id,
        )
        assert final_boundary_waiting.wait(timeout=10)
        with app.app_context():
            record_consent(user_id, revoked_category, False)
            db.session.commit()
        release_final_boundary.set()
        with pytest.raises(RuntimeError, match="SMTP_SECURITY_REQUIREMENT_FAILED"):
            sending.result(timeout=20)

    with app.app_context():
        attempt = EmailSendLog.query.filter_by(action_id=action_id).one()
        assert attempt.status == "FAILED"
        assert not has_consent(user_id, revoked_category)


def test_postgres_smtp_connection_revoked_before_final_boundary_blocks_send(
    postgres_smtp_app,
    monkeypatch,
):
    app, tracked_user_ids = postgres_smtp_app
    monkeypatch.setenv("ENCRYPTION_KEY", TEST_FERNET_KEY)
    monkeypatch.setattr(
        smtp_executor_module,
        "require_capability_enabled",
        lambda *_args: None,
    )
    _forbid_smtp_delivery(monkeypatch)
    _allow_test_smtp_destination(monkeypatch)
    user_id, connection_id, action_id = _seed_smtp_action(
        app,
        tracked_user_ids,
    )

    connection_boundary_waiting = Event()
    release_connection_boundary = Event()
    original_require_consents = smtp_executor_module._require_smtp_consents

    def pause_before_final_connection_check(
        boundary_user_id,
        *,
        for_update=False,
    ):
        if for_update:
            connection_boundary_waiting.set()
            assert release_connection_boundary.wait(timeout=10)
        original_require_consents(
            boundary_user_id,
            for_update=for_update,
        )

    monkeypatch.setattr(
        smtp_executor_module,
        "_require_smtp_consents",
        pause_before_final_connection_check,
    )

    with ThreadPoolExecutor(max_workers=1) as executor:
        sending = executor.submit(
            _execute,
            app,
            user_id,
            connection_id,
            action_id,
        )
        assert connection_boundary_waiting.wait(timeout=10)
        _revoke_connection(app, user_id, connection_id)
        release_connection_boundary.set()
        with pytest.raises(RuntimeError, match="SMTP_SECURITY_REQUIREMENT_FAILED"):
            sending.result(timeout=20)

    with app.app_context():
        attempt = EmailSendLog.query.filter_by(action_id=action_id).one()
        connection = db.session.get(ExternalConnection, connection_id)
        assert attempt.status == "FAILED"
        assert connection.connection_status == STATUS_REVOKED


def test_postgres_user_then_connection_reverse_interleaving_revocation_wins(
    postgres_smtp_app,
    monkeypatch,
):
    app, tracked_user_ids = postgres_smtp_app
    monkeypatch.setenv("ENCRYPTION_KEY", TEST_FERNET_KEY)
    monkeypatch.setattr(
        smtp_executor_module,
        "require_capability_enabled",
        lambda *_args: None,
    )
    _forbid_smtp_delivery(monkeypatch)
    _allow_test_smtp_destination(monkeypatch)
    user_id, connection_id, action_id = _seed_smtp_action(
        app,
        tracked_user_ids,
    )

    final_boundary_waiting = Event()
    release_final_boundary = Event()
    original_require_consents = smtp_executor_module._require_smtp_consents

    def pause_final_boundary(boundary_user_id, *, for_update=False):
        if for_update:
            final_boundary_waiting.set()
            assert release_final_boundary.wait(timeout=10)
            db.session.execute(
                text(
                    "SELECT set_config("
                    "'application_name', :application_name, true)"
                ),
                {"application_name": sender_application_name},
            )
        return original_require_consents(
            boundary_user_id,
            for_update=for_update,
        )

    monkeypatch.setattr(
        smtp_executor_module,
        "_require_smtp_consents",
        pause_final_boundary,
    )

    revocation_started = Event()
    revoker_has_user_lock = Event()
    allow_revoker_connection_lock = Event()
    sender_application_name = f"p116-reverse-sender-{uuid4().hex}"

    with ThreadPoolExecutor(max_workers=2) as executor:
        sending = executor.submit(
            _execute,
            app,
            user_id,
            connection_id,
            action_id,
        )
        assert final_boundary_waiting.wait(timeout=10)

        revoking = executor.submit(
            _revoke_connection,
            app,
            user_id,
            connection_id,
            started=revocation_started,
            user_locked=revoker_has_user_lock,
            continue_after_user_lock=allow_revoker_connection_lock,
        )
        assert revocation_started.wait(timeout=10)
        assert revoker_has_user_lock.wait(timeout=10)

        # The sender now arrives after revocation owns User but before it locks
        # ExternalConnection. Canonical User -> Connection ordering means the
        # sender waits on User rather than forming a lock cycle.
        release_final_boundary.set()
        _assert_database_lock_wait(app, sender_application_name)
        allow_revoker_connection_lock.set()

        revoking.result(timeout=20)
        with pytest.raises(
            RuntimeError,
            match="SMTP_SECURITY_REQUIREMENT_FAILED",
        ):
            sending.result(timeout=20)

    with app.app_context():
        attempt = EmailSendLog.query.filter_by(action_id=action_id).one()
        connection = db.session.get(ExternalConnection, connection_id)
        assert attempt.status == "FAILED"
        assert connection.connection_status == STATUS_REVOKED
        assert connection._encrypted_access_token is None


@pytest.mark.parametrize(
    "revoked_category",
    (CATEGORY_ACCOUNT_CONN, CATEGORY_OUTREACH),
)
def test_postgres_smtp_revocation_after_final_boundary_waits_for_send(
    postgres_smtp_app,
    monkeypatch,
    revoked_category,
):
    app, tracked_user_ids = postgres_smtp_app
    monkeypatch.setenv("ENCRYPTION_KEY", TEST_FERNET_KEY)
    monkeypatch.setattr(
        smtp_executor_module,
        "require_capability_enabled",
        lambda *_args: None,
    )
    monkeypatch.setattr(
        smtp_executor_module,
        "validate_smtp_destination",
        lambda *_args, **_kwargs: (
            "smtp.example.test",
            465,
            ("8.8.8.8",),
        ),
    )
    provider_boundary = Event()
    release_send = Event()

    def blocking_delivery(_delivery, _timeout):
        provider_boundary.set()
        assert release_send.wait(timeout=10)

    monkeypatch.setattr(
        smtp_executor_module,
        "_run_smtp_delivery_with_deadline",
        blocking_delivery,
    )
    user_id, connection_id, action_id = _seed_smtp_action(
        app,
        tracked_user_ids,
    )
    revocation_started = Event()
    revocation_finished = Event()
    revoker_application_name = f"p116-consent-revoker-{uuid4().hex}"

    def revoke_consent():
        with app.app_context():
            try:
                db.session.execute(
                    text(
                        "SELECT set_config("
                        "'application_name', :application_name, true)"
                    ),
                    {"application_name": revoker_application_name},
                )
                revocation_started.set()
                record_consent(user_id, revoked_category, False)
                db.session.commit()
                revocation_finished.set()
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=2) as executor:
        sending = executor.submit(
            _execute,
            app,
            user_id,
            connection_id,
            action_id,
        )
        assert provider_boundary.wait(timeout=10)
        revoking = executor.submit(revoke_consent)
        assert revocation_started.wait(timeout=10)
        _assert_database_lock_wait(app, revoker_application_name)
        assert not revocation_finished.is_set()
        release_send.set()
        result = sending.result(timeout=20)
        revoking.result(timeout=20)

    assert result["artifact_type"] == "EMAIL_SMTP_DELIVERY"
    assert revocation_finished.is_set()
    with app.app_context():
        attempt = EmailSendLog.query.filter_by(action_id=action_id).one()
        assert attempt.status == "SENT"
        assert not has_consent(user_id, revoked_category)


def test_postgres_smtp_connection_revocation_after_boundary_waits_for_send(
    postgres_smtp_app,
    monkeypatch,
):
    app, tracked_user_ids = postgres_smtp_app
    monkeypatch.setenv("ENCRYPTION_KEY", TEST_FERNET_KEY)
    monkeypatch.setattr(
        smtp_executor_module,
        "require_capability_enabled",
        lambda *_args: None,
    )
    monkeypatch.setattr(
        smtp_executor_module,
        "validate_smtp_destination",
        lambda *_args, **_kwargs: (
            "smtp.example.test",
            465,
            ("8.8.8.8",),
        ),
    )
    provider_boundary = Event()
    release_send = Event()

    def blocking_delivery(_delivery, _timeout):
        provider_boundary.set()
        assert release_send.wait(timeout=10)

    monkeypatch.setattr(
        smtp_executor_module,
        "_run_smtp_delivery_with_deadline",
        blocking_delivery,
    )
    user_id, connection_id, action_id = _seed_smtp_action(
        app,
        tracked_user_ids,
    )
    revocation_started = Event()
    revocation_finished = Event()
    revoker_application_name = f"p116-connection-revoker-{uuid4().hex}"

    with ThreadPoolExecutor(max_workers=2) as executor:
        sending = executor.submit(
            _execute,
            app,
            user_id,
            connection_id,
            action_id,
        )
        assert provider_boundary.wait(timeout=10)
        revoking = executor.submit(
            _revoke_connection,
            app,
            user_id,
            connection_id,
            started=revocation_started,
            finished=revocation_finished,
            application_name=revoker_application_name,
        )
        assert revocation_started.wait(timeout=10)
        _assert_database_lock_wait(app, revoker_application_name)
        assert not revocation_finished.is_set()
        release_send.set()
        result = sending.result(timeout=20)
        revoking.result(timeout=20)

    assert result["artifact_type"] == "EMAIL_SMTP_DELIVERY"
    assert revocation_finished.is_set()
    with app.app_context():
        attempt = EmailSendLog.query.filter_by(action_id=action_id).one()
        connection = db.session.get(ExternalConnection, connection_id)
        assert attempt.status == "SENT"
        assert connection.connection_status == STATUS_REVOKED
        assert connection._encrypted_access_token is None
