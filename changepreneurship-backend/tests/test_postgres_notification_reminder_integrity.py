from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from threading import Barrier, Event
from uuid import uuid4

from alembic.migration import MigrationContext
from alembic.operations import Operations
from flask import Flask
import pytest
import sqlalchemy as sa
from sqlalchemy import delete, text

from src.models.assessment import User, db
from src.models.notification import NotificationReminder
from src.models.owner_audit_event import OwnerAuditEvent
from src.services.notification_service import NotificationService
from tests.postgres_runtime import require_disposable_postgres_runtime_url


def _notification_reminder_integrity_migration():
    path = (
        Path(__file__).parents[1]
        / "migrations"
        / "versions"
        / "20260801_02_notification_reminder_integrity.py"
    )
    spec = spec_from_file_location(path.stem, path)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def test_postgres_concurrent_reminder_retry_returns_one_durable_row():
    database_url = require_disposable_postgres_runtime_url()
    app = Flask(f"postgres-reminder-idempotency-{uuid4().hex}")
    app.config.update(
        SQLALCHEMY_DATABASE_URI=database_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        TESTING=True,
    )
    db.init_app(app)
    suffix = uuid4().hex
    operation_id = str(uuid4())
    due_at = datetime.utcnow() + timedelta(hours=1)
    user_id = None

    try:
        with app.app_context():
            user = User(
                username=f"reminder-idempotency-{suffix}",
                email=f"reminder-idempotency-{suffix}@example.test",
                password_hash="hashed",
            )
            db.session.add(user)
            db.session.commit()
            user_id = user.id

        start = Barrier(2)

        def schedule():
            with app.app_context():
                try:
                    start.wait(timeout=10)
                    reminder, created = NotificationService.schedule_reminder(
                        user_id,
                        operation_id=operation_id,
                        title="Concurrent exact retry",
                        due_at=due_at,
                    )
                    return reminder.id, created
                finally:
                    db.session.remove()

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = [
                future.result(timeout=20)
                for future in (executor.submit(schedule), executor.submit(schedule))
            ]

        assert len({reminder_id for reminder_id, _created in results}) == 1
        assert sorted(created for _reminder_id, created in results) == [False, True]
        with app.app_context():
            assert NotificationReminder.query.filter_by(
                user_id=user_id,
                operation_id=operation_id,
            ).count() == 1
            assert OwnerAuditEvent.query.filter_by(
                user_id=user_id,
                event_type="reminder.created",
            ).count() == 1
    finally:
        if user_id is not None:
            with app.app_context():
                db.session.remove()
                with db.engine.begin() as connection:
                    connection.execute(
                        delete(NotificationReminder.__table__).where(
                            NotificationReminder.user_id == user_id
                        )
                    )
                    connection.execute(
                        text(
                            "SELECT set_config("
                            "'app.owner_audit_erasure_user_id', :user_id, true)"
                        ),
                        {"user_id": str(user_id)},
                    )
                    connection.execute(
                        delete(OwnerAuditEvent.__table__).where(
                            OwnerAuditEvent.user_id == user_id
                        )
                    )
                    connection.execute(
                        delete(User.__table__).where(User.id == user_id)
                    )
                db.engine.dispose()


def test_postgres_downgrade_lock_fences_insert_after_empty_row_check():
    database_url = require_disposable_postgres_runtime_url()
    engine = sa.create_engine(database_url)
    schema = f"notification_lock_{uuid4().hex}"
    quoted_schema = engine.dialect.identifier_preparer.quote(schema)
    row_check_completed = Event()
    allow_downgrade_ddl = Event()

    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(f"CREATE SCHEMA {quoted_schema}")
            connection.exec_driver_sql(
                f"SET LOCAL search_path TO {quoted_schema}"
            )
            connection.exec_driver_sql("""
                CREATE TABLE notification_reminder (
                    id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    title VARCHAR(255) NOT NULL,
                    due_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
                    status VARCHAR(20) NOT NULL DEFAULT 'SCHEDULED'
                )
            """)

        migration = _notification_reminder_integrity_migration()
        with engine.connect() as connection:
            connection.exec_driver_sql(
                f"SET search_path TO {quoted_schema}"
            )
            connection.commit()
            migration.op = Operations(MigrationContext.configure(connection))
            with connection.begin():
                migration.upgrade()

        def downgrade():
            with engine.connect() as connection:
                connection.exec_driver_sql(
                    f"SET search_path TO {quoted_schema}"
                )
                connection.commit()
                operations = Operations(MigrationContext.configure(connection))

                class PausingOperations:
                    def __getattr__(self, name):
                        return getattr(operations, name)

                    def drop_index(self, *args, **kwargs):
                        held_modes = connection.execute(sa.text("""
                            SELECT mode
                            FROM pg_locks
                            WHERE pid = pg_backend_pid()
                              AND relation = to_regclass(
                                  'notification_reminder'
                              )
                              AND granted
                        """)).scalars().all()
                        assert "AccessExclusiveLock" in held_modes
                        row_check_completed.set()
                        if not allow_downgrade_ddl.wait(timeout=10):
                            raise AssertionError(
                                "Timed out waiting to continue reminder downgrade"
                            )
                        return operations.drop_index(*args, **kwargs)

                migration.op = PausingOperations()
                with connection.begin():
                    migration.downgrade()

        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(downgrade)
            try:
                assert row_check_completed.wait(timeout=10)
                with engine.connect() as concurrent_insert:
                    concurrent_insert.exec_driver_sql(
                        f"SET search_path TO {quoted_schema}"
                    )
                    concurrent_insert.commit()
                    with pytest.raises(sa.exc.DBAPIError) as blocked:
                        with concurrent_insert.begin():
                            concurrent_insert.exec_driver_sql(
                                "SET LOCAL lock_timeout = '250ms'"
                            )
                            concurrent_insert.execute(
                                sa.text("""
                                    INSERT INTO notification_reminder (
                                        user_id,
                                        title,
                                        due_at
                                    ) VALUES (
                                        1,
                                        'Concurrent reminder',
                                        TIMESTAMP '2099-01-01 09:00:00'
                                    )
                                """)
                            )
                    assert (
                        getattr(blocked.value.orig, "sqlstate", None)
                        or getattr(blocked.value.orig, "pgcode", None)
                    ) == "55P03"
            finally:
                allow_downgrade_ddl.set()
            future.result(timeout=10)

        with engine.begin() as connection:
            connection.exec_driver_sql(
                f"SET LOCAL search_path TO {quoted_schema}"
            )
            assert {
                column["name"]
                for column in sa.inspect(connection).get_columns(
                    "notification_reminder"
                )
            }.isdisjoint({"operation_id", "request_fingerprint"})
            connection.execute(sa.text("""
                INSERT INTO notification_reminder (user_id, title, due_at)
                VALUES (1, 'After downgrade', TIMESTAMP '2099-01-01 09:00:00')
            """))
            assert connection.scalar(sa.text(
                "SELECT count(*) FROM notification_reminder"
            )) == 1
    finally:
        allow_downgrade_ddl.set()
        with engine.begin() as connection:
            connection.exec_driver_sql(
                f"DROP SCHEMA IF EXISTS {quoted_schema} CASCADE"
            )
        engine.dispose()
