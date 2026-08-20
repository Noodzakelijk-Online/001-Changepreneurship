import os
import subprocess
import sys
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from flask import Flask
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Query

from src.models.assessment import User, db
from src.models.notification import Notification, NotificationReminder
from src.models.workspace import Workspace, WorkspaceInvitation
from src.services.data_retention_service import (
    DataRetentionService,
    RetentionApplyError,
)


BACKEND_ROOT = Path(__file__).resolve().parents[1]
RETENTION_DATABASE_CONFIRMATION = "CREATE-AND-DROP-ISOLATED-RETENTION-DATABASE"


def _user() -> User:
    user = User(
        username="retention-user",
        email="retention@example.com",
        password_hash="hashed",
    )
    db.session.add(user)
    db.session.flush()
    return user


@contextmanager
def _isolated_retention_database():
    raw_admin_url = os.environ.get("POSTGRES_RETENTION_TEST_ADMIN_URL")
    if not raw_admin_url:
        pytest.skip("POSTGRES_RETENTION_TEST_ADMIN_URL is required")
    if (
        os.environ.get("POSTGRES_RETENTION_TEST_CONFIRM")
        != RETENTION_DATABASE_CONFIRMATION
    ):
        pytest.fail("isolated retention database confirmation is required")

    admin_url = make_url(raw_admin_url)
    if (
        admin_url.get_backend_name() != "postgresql"
        or admin_url.database != "postgres"
    ):
        pytest.fail(
            "retention integration requires an explicit PostgreSQL "
            "maintenance database"
        )

    database_name = f"cp_retention_test_{uuid4().hex}"
    target_url = admin_url.set(database=database_name)
    admin_engine = create_engine(
        admin_url,
        isolation_level="AUTOCOMMIT",
        pool_pre_ping=True,
    )
    quoted_database = admin_engine.dialect.identifier_preparer.quote(
        database_name
    )
    created_oid = None
    try:
        with admin_engine.connect() as connection:
            assert connection.execute(
                text("SELECT current_database()")
            ).scalar_one() == "postgres"
            assert connection.execute(
                text(
                    "SELECT count(*) FROM pg_catalog.pg_database "
                    "WHERE datname = :database_name"
                ),
                {"database_name": database_name},
            ).scalar_one() == 0
            connection.exec_driver_sql(
                f"CREATE DATABASE {quoted_database} TEMPLATE template0"
            )
            created_oid = connection.execute(
                text(
                    "SELECT oid::text FROM pg_catalog.pg_database "
                    "WHERE datname = :database_name"
                ),
                {"database_name": database_name},
            ).scalar_one()

        environment = os.environ.copy()
        for name in list(environment):
            if name.upper().startswith("PG"):
                environment.pop(name)
        environment.update(
            {
                "AUTO_CREATE_SQLITE_SCHEMA": "false",
                "DATABASE_URL": target_url.render_as_string(
                    hide_password=False
                ),
                "ENABLE_TEST_HELPERS": "false",
                "FLASK_ENV": "development",
                "FLASK_SKIP_DOTENV": "1",
                "RATELIMIT_ENABLED": "false",
                "SECRET_KEY": "isolated-retention-test-secret",
            }
        )
        migration = subprocess.run(
            [sys.executable, "migrate_upgrade.py"],
            cwd=BACKEND_ROOT,
            env=environment,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        if migration.returncode:
            pytest.fail("isolated retention database migration failed")

        yield target_url.render_as_string(hide_password=False)
    finally:
        try:
            if created_oid is not None:
                with admin_engine.connect() as connection:
                    current_oid = connection.execute(
                        text(
                            "SELECT oid::text FROM pg_catalog.pg_database "
                            "WHERE datname = :database_name"
                        ),
                        {"database_name": database_name},
                    ).scalar_one_or_none()
                    if current_oid != created_oid:
                        raise AssertionError(
                            "isolated retention database identity changed; "
                            "refusing cleanup"
                        )
                    connection.exec_driver_sql(
                        f"DROP DATABASE {quoted_database} WITH (FORCE)"
                    )
        finally:
            admin_engine.dispose()


def test_retention_preview_and_apply_keep_current_unread_and_held_records(app):
    now = datetime(2026, 7, 28, 12, 0, 0)
    with app.app_context():
        user = _user()
        old = now - timedelta(days=400)
        recent = now - timedelta(days=10)
        records = [
            Notification(
                user_id=user.id,
                kind="read-old",
                title="Old read",
                dedupe_key="retention-read-old",
                created_at=old,
                read_at=old,
            ),
            Notification(
                user_id=user.id,
                kind="unread-old",
                title="Old unread",
                dedupe_key="retention-unread-old",
                created_at=old,
            ),
            Notification(
                user_id=user.id,
                kind="held-old",
                title="Held",
                dedupe_key="retention-held-old",
                data={"legal_hold": True},
                created_at=old,
                read_at=old,
            ),
            Notification(
                user_id=user.id,
                kind="recent",
                title="Recent",
                dedupe_key="retention-recent",
                created_at=recent,
                read_at=recent,
            ),
        ]
        reminder_old = NotificationReminder(
            user_id=user.id,
            title="Old reminder",
            due_at=old,
            status="DELIVERED",
            delivered_at=old,
            created_at=old,
            updated_at=old,
        )
        reminder_held = NotificationReminder(
            user_id=user.id,
            title="Held reminder",
            due_at=old,
            data={"retention_hold_until": "2027-01-01T00:00:00Z"},
            status="FAILED",
            created_at=old,
            updated_at=old,
        )
        db.session.add_all([*records, reminder_old, reminder_held])
        db.session.commit()

        service = DataRetentionService()
        preview = service.preview(now=now)
        assert preview["classes"]["notification"] == {
            "eligible": 1,
            "held": 1,
            "retention_days": 365,
            "deleted": 0,
        }
        assert preview["classes"]["notification_reminder"] == {
            "eligible": 1,
            "held": 1,
            "retention_days": 90,
            "deleted": 0,
        }
        assert Notification.query.count() == 4
        assert NotificationReminder.query.count() == 2

        applied = service.apply(now=now)
        assert applied["deleted_total"] == 2
        assert {row.kind for row in Notification.query.all()} == {
            "unread-old",
            "held-old",
            "recent",
        }
        assert [row.title for row in NotificationReminder.query.all()] == [
            "Held reminder"
        ]


def test_retention_cli_is_dry_run_unless_explicitly_confirmed(
    app, monkeypatch
):
    runner = app.test_cli_runner()

    preview = runner.invoke(args=["retention-cleanup"])
    assert preview.exit_code == 0
    assert '"mode": "dry_run"' in preview.output

    refused = runner.invoke(args=["retention-cleanup", "--apply"])
    assert refused.exit_code != 0
    assert "DELETE-EXPIRED-TRANSIENT-DATA" in refused.output

    partial_report = {
        "mode": "apply",
        "status": "partial",
        "rerun_safe": True,
        "batches_committed": 1,
    }

    def fail_after_committed_batch(_service):
        raise RetentionApplyError(partial_report)

    monkeypatch.setattr(
        DataRetentionService,
        "apply",
        fail_after_committed_batch,
    )
    partial = runner.invoke(
        args=[
            "retention-cleanup",
            "--apply",
            "--confirm",
            "DELETE-EXPIRED-TRANSIENT-DATA",
        ]
    )
    assert partial.exit_code != 0
    assert '"status": "partial"' in partial.output
    assert "rerun is safe" in partial.output


def test_retention_redacts_expired_invitation_secrets(app):
    now = datetime(2026, 7, 28, 12, 0, 0)
    with app.app_context():
        user = _user()
        workspace = Workspace(name="Retention workspace", owner_id=user.id)
        db.session.add(workspace)
        db.session.flush()
        invitation = WorkspaceInvitation(
            workspace_id=workspace.id,
            email_digest="a" * 64,
            token_hash="b" * 64,
            role="member",
            status="PENDING",
            invited_by_user_id=user.id,
            expires_at=now - timedelta(seconds=1),
        )
        db.session.add(invitation)
        db.session.commit()

        service = DataRetentionService()
        preview = service.preview(now=now)
        assert preview["classes"]["workspace_invitation"]["eligible"] == 1
        assert WorkspaceInvitation.query.one().status == "PENDING"

        applied = service.apply(now=now)
        assert applied["redacted_total"] == 1
        expired = WorkspaceInvitation.query.one()
        assert expired.status == "EXPIRED"
        assert expired.email_digest is None
        assert expired.token_hash is None


def test_retention_plan_reads_candidates_in_bounded_pages(app):
    now = datetime(2026, 7, 28, 12, 0, 0)
    with app.app_context():
        user = _user()
        old = now - timedelta(days=400)
        db.session.add_all(
            [
                Notification(
                    user_id=user.id,
                    kind=f"old-{index}",
                    title=f"Old {index}",
                    dedupe_key=f"retention-bounded-{index}",
                    created_at=old,
                    read_at=old,
                )
                for index in range(3)
            ]
        )
        db.session.commit()

        statements = []

        def capture_select(
            _connection, _cursor, statement, _parameters, _context, _many
        ):
            normalized = " ".join(statement.lower().split())
            if normalized.startswith("select"):
                statements.append(normalized)

        event.listen(db.engine, "before_cursor_execute", capture_select)
        try:
            service = DataRetentionService()
            service._CHUNK_SIZE = 2
            plan = service.plan(now=now)
        finally:
            event.remove(db.engine, "before_cursor_execute", capture_select)

        notification_selects = [
            statement
            for statement in statements
            if " from notification " in f" {statement} "
        ]
        reminder_selects = [
            statement
            for statement in statements
            if " from notification_reminder " in f" {statement} "
        ]
        assert plan["notification"]["eligible"] == 3
        assert "eligible_ids" not in plan["notification"]
        assert len(notification_selects) == 2
        assert len(reminder_selects) == 1
        assert all(" limit " in f" {statement} " for statement in statements)


def test_retention_hold_normalizes_non_utc_offsets():
    record = Notification(
        data={"retention_hold_until": "2026-07-28T01:00:00-07:00"}
    )

    assert DataRetentionService._is_held(
        record,
        datetime(2026, 7, 28, 7, 30, 0),
    )


def test_retention_hold_without_timezone_fails_closed():
    record = Notification(
        data={"retention_hold_until": "2026-07-28T01:00:00"}
    )

    assert DataRetentionService._is_held(
        record,
        datetime(2027, 7, 28, 7, 30, 0),
    )


@pytest.mark.parametrize(
    "hold_metadata",
    [
        {"legal_hold": "true"},
        {"legal_hold": "false"},
        {"legal_hold": ""},
        {"legal_hold": None},
        {"legal_hold": 1},
        {"retention_hold_until": ""},
        {"retention_hold_until": "   "},
        {"retention_hold_until": None},
        {"retention_hold_until": "not-an-iso-deadline"},
        {"retention_hold_until": "2026-07-28T01:00:00"},
        {
            "legal_hold": False,
            "retention_hold_until": "not-an-iso-deadline",
        },
    ],
)
def test_present_but_malformed_reserved_hold_metadata_fails_closed(
    hold_metadata,
):
    record = Notification(data=hold_metadata)

    assert DataRetentionService._is_held(
        record,
        datetime(2027, 7, 28, 7, 30, 0),
    )


@pytest.mark.parametrize(
    "hold_metadata",
    [
        {},
        {"legal_hold": False},
        {"retention_hold_until": "2026-07-28T07:29:59Z"},
        {
            "legal_hold": False,
            "retention_hold_until": "2026-07-28T07:29:59+00:00",
        },
    ],
)
def test_absent_or_explicitly_released_hold_metadata_is_not_held(
    hold_metadata,
):
    record = Notification(data=hold_metadata)

    assert not DataRetentionService._is_held(
        record,
        datetime(2026, 7, 28, 7, 30, 0),
    )


def test_retention_preview_and_apply_preserve_malformed_hold_metadata(app):
    now = datetime(2026, 7, 28, 12, 0, 0)
    malformed_holds = [
        ("legal-string", {"legal_hold": "true"}),
        ("legal-empty", {"legal_hold": ""}),
        (
            "deadline-naive",
            {"retention_hold_until": "2026-07-28T01:00:00"},
        ),
        (
            "deadline-invalid",
            {"retention_hold_until": "not-an-iso-deadline"},
        ),
        ("deadline-empty", {"retention_hold_until": ""}),
    ]
    with app.app_context():
        user = _user()
        old = now - timedelta(days=400)
        db.session.add_all(
            [
                Notification(
                    user_id=user.id,
                    kind=kind,
                    title=f"Malformed hold: {kind}",
                    dedupe_key=f"retention-malformed-{kind}",
                    data=data,
                    created_at=old,
                    read_at=old,
                )
                for kind, data in malformed_holds
            ]
            + [
                Notification(
                    user_id=user.id,
                    kind="eligible-without-hold",
                    title="Eligible without hold",
                    dedupe_key="retention-no-hold",
                    created_at=old,
                    read_at=old,
                )
            ]
        )
        db.session.commit()

        service = DataRetentionService()
        preview = service.preview(now=now)

        assert preview["classes"]["notification"]["eligible"] == 1
        assert preview["classes"]["notification"]["held"] == len(
            malformed_holds
        )
        assert Notification.query.count() == len(malformed_holds) + 1

        applied = service.apply(now=now)

        assert applied["status"] == "completed"
        assert applied["deleted_total"] == 1
        assert applied["classes"]["notification"]["held"] == len(
            malformed_holds
        )
        assert {
            row.kind for row in Notification.query.order_by(Notification.id)
        } == {kind for kind, _data in malformed_holds}


def test_postgres_retention_integration_requires_explicit_confirmation(
    monkeypatch,
):
    monkeypatch.setenv(
        "POSTGRES_RETENTION_TEST_ADMIN_URL",
        "postgresql://test:test@127.0.0.1:5432/postgres",
    )
    monkeypatch.delenv("POSTGRES_RETENTION_TEST_CONFIRM", raising=False)

    with pytest.raises(pytest.fail.Exception, match="confirmation"):
        with _isolated_retention_database():
            pytest.fail("unconfirmed database creation must not run")


def test_retention_apply_locks_candidates_before_mutation(app, monkeypatch):
    now = datetime(2026, 7, 28, 12, 0, 0)
    with app.app_context():
        user = _user()
        old = now - timedelta(days=400)
        db.session.add(
            Notification(
                user_id=user.id,
                kind="lock-before-delete",
                title="Lock before delete",
                dedupe_key="retention-lock-before-delete",
                created_at=old,
                read_at=old,
            )
        )
        db.session.commit()

        calls = []
        original = Query.with_for_update

        def tracked_with_for_update(query, *args, **kwargs):
            calls.append(kwargs)
            return original(query, *args, **kwargs)

        monkeypatch.setattr(Query, "with_for_update", tracked_with_for_update)

        applied = DataRetentionService().apply(now=now)

        assert applied["deleted_total"] == 1
        assert len(calls) >= 3
        assert all(call.get("skip_locked") is True for call in calls)


def test_retention_apply_commits_each_bounded_page(app, monkeypatch):
    now = datetime(2026, 7, 28, 12, 0, 0)
    with app.app_context():
        user = _user()
        old = now - timedelta(days=400)
        db.session.add_all(
            [
                Notification(
                    user_id=user.id,
                    kind=f"bounded-apply-{index}",
                    title=f"Bounded apply {index}",
                    dedupe_key=f"retention-bounded-apply-{index}",
                    created_at=old,
                    read_at=old,
                )
                for index in range(5)
            ]
        )
        db.session.commit()

        commits = []
        session = db.session()
        original_commit = session.commit

        def tracked_commit():
            original_commit()
            commits.append(True)

        monkeypatch.setattr(session, "commit", tracked_commit)
        service = DataRetentionService()
        service._CHUNK_SIZE = 2

        applied = service.apply(now=now)

        assert applied["status"] == "completed"
        assert applied["deleted_total"] == 5
        assert applied["batches_committed"] == 3
        assert len(commits) == 3
        assert Notification.query.count() == 0


def test_retention_apply_reports_committed_progress_after_batch_failure(
    app, monkeypatch
):
    now = datetime(2026, 7, 28, 12, 0, 0)
    with app.app_context():
        user = _user()
        old = now - timedelta(days=400)
        db.session.add_all(
            [
                Notification(
                    user_id=user.id,
                    kind=f"partial-apply-{index}",
                    title=f"Partial apply {index}",
                    dedupe_key=f"retention-partial-apply-{index}",
                    created_at=old,
                    read_at=old,
                )
                for index in range(3)
            ]
        )
        db.session.commit()

        session = db.session()
        original_commit = session.commit
        commit_calls = 0

        def fail_second_commit():
            nonlocal commit_calls
            commit_calls += 1
            if commit_calls == 2:
                raise RuntimeError("simulated batch failure")
            original_commit()

        monkeypatch.setattr(session, "commit", fail_second_commit)
        service = DataRetentionService()
        service._CHUNK_SIZE = 2

        with pytest.raises(RetentionApplyError) as raised:
            service.apply(now=now)

        assert raised.value.report["status"] == "partial"
        assert raised.value.report["deleted_total"] == 2
        assert raised.value.report["batches_committed"] == 1
        assert raised.value.report["failure_type"] == "RuntimeError"
        assert Notification.query.count() == 1


def test_retention_apply_reports_failed_before_any_batch_commits(
    app, monkeypatch
):
    now = datetime(2026, 7, 28, 12, 0, 0)
    with app.app_context():
        user = _user()
        old = now - timedelta(days=400)
        db.session.add(
            Notification(
                user_id=user.id,
                kind="failed-first-batch",
                title="Failed first batch",
                dedupe_key="retention-failed-first-batch",
                created_at=old,
                read_at=old,
            )
        )
        db.session.commit()

        session = db.session()

        def fail_first_commit():
            raise RuntimeError("simulated first batch failure")

        monkeypatch.setattr(session, "commit", fail_first_commit)

        with pytest.raises(RetentionApplyError) as raised:
            DataRetentionService().apply(now=now)

        assert raised.value.report["status"] == "failed"
        assert raised.value.report["deleted_total"] == 0
        assert raised.value.report["batches_committed"] == 0
        assert raised.value.report["failure_type"] == "RuntimeError"
        assert "before any batch committed" in str(raised.value)
        assert Notification.query.count() == 1


def test_retention_apply_and_hold_on_postgres():
    with _isolated_retention_database() as database_url:
        postgres_app = Flask("retention-postgres-integration")
        postgres_app.config.update(
            SQLALCHEMY_DATABASE_URI=database_url,
            SQLALCHEMY_TRACK_MODIFICATIONS=False,
        )
        db.init_app(postgres_app)

        suffix = uuid4().hex
        now = datetime(2026, 7, 28, 12, 0, 0)
        old = now - timedelta(days=400)
        expired_key = f"retention-postgres-expired-{suffix}"
        held_key = f"retention-postgres-held-{suffix}"
        with postgres_app.app_context():
            try:
                assert db.engine.dialect.name == "postgresql"
                user = User(
                    username=f"retention-postgres-{suffix}",
                    email=f"retention-postgres-{suffix}@example.test",
                    password_hash="hashed",
                )
                db.session.add(user)
                db.session.flush()
                db.session.add_all(
                    [
                        Notification(
                            user_id=user.id,
                            kind="retention-test",
                            title="Expired",
                            dedupe_key=expired_key,
                            created_at=old,
                            read_at=old,
                        ),
                        Notification(
                            user_id=user.id,
                            kind="retention-test",
                            title="Malformed hold fails closed",
                            dedupe_key=held_key,
                            data={"legal_hold": "true"},
                            created_at=old,
                            read_at=old,
                        ),
                    ]
                )
                db.session.commit()

                service = DataRetentionService()
                service._CHUNK_SIZE = 1
                service.preview(now=now)
                assert Notification.query.filter_by(
                    dedupe_key=expired_key
                ).one()
                assert Notification.query.filter_by(
                    dedupe_key=held_key
                ).one()

                applied = service.apply(now=now)

                assert applied["status"] == "completed"
                assert applied["deleted_total"] == 1
                assert applied["batches_committed"] == 2
                assert (
                    Notification.query.filter_by(
                        dedupe_key=expired_key
                    ).first()
                    is None
                )
                assert Notification.query.filter_by(
                    dedupe_key=held_key
                ).one()
            finally:
                db.session.remove()
                db.engine.dispose()
