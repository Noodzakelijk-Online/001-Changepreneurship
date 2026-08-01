from importlib.util import module_from_spec, spec_from_file_location
from datetime import datetime
from pathlib import Path
from uuid import UUID

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def _migration():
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


def _legacy_schema(metadata):
    user = sa.Table(
        "user",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
    )
    reminder = sa.Table(
        "notification_reminder",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer,
            sa.ForeignKey("user.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("body", sa.Text),
        sa.Column("data", sa.JSON),
        sa.Column("due_at", sa.DateTime, nullable=False),
        sa.Column("recurrence_seconds", sa.Integer),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("attempt_count", sa.Integer, nullable=False),
        sa.Column("last_error", sa.String(300)),
        sa.Column("claim_token", sa.String(64)),
        sa.Column("claimed_at", sa.DateTime),
        sa.Column("delivered_at", sa.DateTime),
        sa.Column("cancelled_at", sa.DateTime),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
    )
    return user, reminder


def test_sqlite_reminder_integrity_migration_backfills_and_refuses_lossy_downgrade():
    engine = sa.create_engine("sqlite://")
    metadata = sa.MetaData()
    user, reminder = _legacy_schema(metadata)

    with engine.begin() as connection:
        metadata.create_all(connection)
        now = datetime.utcnow()
        connection.execute(user.insert(), ({"id": 1}, {"id": 2}))
        connection.execute(reminder.insert().values(
            id=7,
            user_id=1,
            title="Legacy reminder",
            due_at=now,
            status="SCHEDULED",
            attempt_count=0,
            created_at=now,
            updated_at=now,
        ))

        migration = _migration()
        migration.op = Operations(MigrationContext.configure(connection))
        migration.upgrade()

        inspector = sa.inspect(connection)
        columns = {
            column["name"]: column
            for column in inspector.get_columns("notification_reminder")
        }
        assert columns["operation_id"]["nullable"] is False
        assert columns["request_fingerprint"]["nullable"] is False
        assert {
            unique["name"]
            for unique in inspector.get_unique_constraints(
                "notification_reminder"
            )
        } >= {"uq_notification_reminder_user_operation"}
        assert {
            index["name"]: tuple(index["column_names"])
            for index in inspector.get_indexes("notification_reminder")
        }["ix_notification_reminder_user_due_id_status"] == (
            "user_id",
            "due_at",
            "id",
            "status",
        )

        migrated = sa.Table(
            "notification_reminder",
            sa.MetaData(),
            autoload_with=connection,
        )
        row = connection.execute(
            sa.select(
                migrated.c.operation_id,
                migrated.c.request_fingerprint,
            ).where(migrated.c.id == 7)
        ).one()
        assert str(UUID(row.operation_id)) == row.operation_id
        assert len(row.request_fingerprint) == 64

        duplicate_values = {
            "user_id": 1,
            "title": "Duplicate",
            "due_at": now,
            "status": "SCHEDULED",
            "attempt_count": 0,
            "created_at": now,
            "updated_at": now,
            "operation_id": row.operation_id,
            "request_fingerprint": "a" * 64,
        }
        with pytest.raises(sa.exc.IntegrityError):
            connection.execute(migrated.insert().values(**duplicate_values))
        connection.execute(migrated.insert().values(
            **{**duplicate_values, "user_id": 2}
        ))

        with pytest.raises(RuntimeError, match="replay identity would be lost"):
            migration.downgrade()
        connection.execute(sa.delete(migrated))
        migration.downgrade()
        assert {
            column["name"]
            for column in sa.inspect(connection).get_columns(
                "notification_reminder"
            )
        }.isdisjoint({
            "operation_id",
            "request_fingerprint",
        })
