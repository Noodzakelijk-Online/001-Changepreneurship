from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Event
from time import monotonic, sleep
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

from tests.postgres_runtime import require_disposable_postgres_runtime_url
from tests.test_assumption_provenance_forward_migration import (
    _migration as _forward_migration,
    _old_revision_schema,
)


def _use_schema(connection, quoted_schema):
    connection.exec_driver_sql(f"SET LOCAL search_path TO {quoted_schema}")


def _wait_until_backend_is_blocked(engine, backend_pid):
    deadline = monotonic() + 3
    while monotonic() < deadline:
        with engine.connect() as observer:
            wait_type = observer.scalar(
                sa.text(
                    "SELECT wait_event_type FROM pg_stat_activity "
                    "WHERE pid = :pid"
                ),
                {"pid": backend_pid},
            )
        if wait_type == "Lock":
            return
        sleep(0.02)
    raise AssertionError("migration backend did not wait on the writer lock")


def _check_names(connection, table_name):
    return {
        item["name"]
        for item in sa.inspect(connection).get_check_constraints(table_name)
    }


def _backend_pid_without_query(connection):
    driver_connection = connection.connection.driver_connection
    get_backend_pid = getattr(driver_connection, "get_backend_pid", None)
    if callable(get_backend_pid):
        return get_backend_pid()
    return driver_connection.info.backend_pid


def test_forward_migration_backfills_legacy_null_freshness_before_validation():
    database_url = require_disposable_postgres_runtime_url()
    engine = sa.create_engine(database_url)
    schema = f"assumption_forward_freshness_{uuid4().hex}"
    quoted_schema = engine.dialect.identifier_preparer.quote(schema)
    metadata = sa.MetaData()
    venture, evidence, assumption = _old_revision_schema(metadata)
    today = datetime.utcnow().date()
    expired_collected_at = today - timedelta(days=61)
    fresh_collected_at = today - timedelta(days=59)
    future_created_at = datetime.combine(today, datetime.min.time())

    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(f"CREATE SCHEMA {quoted_schema}")
            _use_schema(connection, quoted_schema)
            metadata.create_all(connection)
            connection.execute(venture.insert(), {
                "id": 1,
                "user_id": 1,
                "assumptions": [],
            })
            connection.execute(evidence.insert(), ({
                "id": 1,
                "user_id": 1,
                "venture_id": 1,
                "evidence_type": "revenue_signal",
                "strength": "DIRECT",
                "collected_at": expired_collected_at,
                "created_at": future_created_at,
                "externally_validated": False,
                "validated_by": None,
                "stale_at": None,
            }, {
                "id": 2,
                "user_id": 1,
                "venture_id": 1,
                "evidence_type": "PAYMENT",
                "strength": "DIRECT",
                "collected_at": fresh_collected_at,
                "created_at": future_created_at,
                "externally_validated": False,
                "validated_by": None,
                "stale_at": None,
            }, {
                "id": 3,
                "user_id": 1,
                "venture_id": 1,
                "evidence_type": "PAYMENT",
                "strength": "DIRECT",
                "collected_at": datetime.max.date(),
                "created_at": future_created_at,
                "externally_validated": False,
                "validated_by": None,
                "stale_at": datetime.max,
            }))
            connection.execute(assumption.insert(), ({
                "id": 1,
                "user_id": 1,
                "venture_id": 1,
                "phase": 3,
                "assumption_text": "Expired legacy direct evidence",
                "assumption_type": "STRONG_VALIDATION",
                "status": "VALIDATED",
                "evidence_ids": [1],
                "provenance": "EVIDENCE",
            }, {
                "id": 2,
                "user_id": 1,
                "venture_id": 1,
                "phase": 3,
                "assumption_text": "Fresh legacy direct evidence",
                "assumption_type": "STRONG_VALIDATION",
                "status": "VALIDATED",
                "evidence_ids": [2],
                "provenance": "EVIDENCE",
            }))

            migration = _forward_migration()
            migration.op = Operations(MigrationContext.configure(connection))
            migration.upgrade()

            evidence_rows = connection.execute(
                sa.select(evidence).order_by(evidence.c.id)
            ).all()
            assumption_rows = connection.execute(
                sa.select(assumption).order_by(assumption.c.id)
            ).all()
            assert evidence_rows[0].stale_at < datetime.utcnow()
            assert evidence_rows[1].stale_at > datetime.utcnow()
            assert evidence_rows[2].stale_at == (
                future_created_at + timedelta(days=60)
            )
            assert (
                assumption_rows[0].assumption_type,
                assumption_rows[0].status,
            ) == ("HYPOTHESIS", "UNTESTED")
            assert (
                assumption_rows[1].assumption_type,
                assumption_rows[1].status,
            ) == ("STRONG_VALIDATION", "VALIDATED")
    finally:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                f"DROP SCHEMA IF EXISTS {quoted_schema} CASCADE"
            )
        engine.dispose()


def test_forward_migration_waits_then_normalizes_the_committed_venture_value():
    database_url = require_disposable_postgres_runtime_url()
    engine = sa.create_engine(database_url)
    schema = f"assumption_forward_wait_{uuid4().hex}"
    quoted_schema = engine.dialect.identifier_preparer.quote(schema)
    metadata = sa.MetaData()
    venture, _, _ = _old_revision_schema(metadata)
    initial = [{
        "claim": "Initial value",
        "assumption_type": "HYPOTHESIS",
        "provenance": "USER",
        "tested": False,
    }]
    committed = [{
        "claim": "Committed while migration waited",
        "assumption_type": "HYPOTHESIS",
        "provenance": "USER",
    }]

    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(f"CREATE SCHEMA {quoted_schema}")
            _use_schema(connection, quoted_schema)
            metadata.create_all(connection)
            connection.execute(venture.insert(), {
                "id": 1,
                "user_id": 1,
                "assumptions": initial,
            })

        writer = engine.connect()
        writer_transaction = writer.begin()
        _use_schema(writer, quoted_schema)
        writer.execute(
            venture.update()
            .where(venture.c.id == 1)
            .values(assumptions=committed)
        )

        migration = _forward_migration()
        barrier_started = Event()
        backend_pid = []
        original_barrier = migration._acquire_write_barrier

        def observed_barrier(connection):
            backend_pid.append(_backend_pid_without_query(connection))
            barrier_started.set()
            original_barrier(connection)

        migration._acquire_write_barrier = observed_barrier

        def run_migration():
            with engine.connect().execution_options(
                isolation_level="REPEATABLE READ"
            ) as connection:
                with connection.begin():
                    _use_schema(connection, quoted_schema)
                    migration.op = Operations(
                        MigrationContext.configure(connection)
                    )
                    migration.upgrade()

        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(run_migration)
            assert barrier_started.wait(timeout=2)
            _wait_until_backend_is_blocked(engine, backend_pid[0])
            writer_transaction.commit()
            writer.close()
            future.result(timeout=10)

        with engine.connect() as connection:
            _use_schema(connection, quoted_schema)
            stored = connection.scalar(
                sa.select(venture.c.assumptions).where(venture.c.id == 1)
            )
            assert stored == [dict(committed[0], tested=False)]
    finally:
        if "writer_transaction" in locals() and writer_transaction.is_active:
            writer_transaction.rollback()
        if "writer" in locals():
            writer.close()
        with engine.begin() as connection:
            connection.exec_driver_sql(
                f"DROP SCHEMA IF EXISTS {quoted_schema} CASCADE"
            )
        engine.dispose()


def test_forward_migration_rolls_back_backfill_when_later_step_fails():
    database_url = require_disposable_postgres_runtime_url()
    engine = sa.create_engine(database_url)
    schema = f"assumption_forward_atomic_{uuid4().hex}"
    quoted_schema = engine.dialect.identifier_preparer.quote(schema)
    metadata = sa.MetaData()
    venture, evidence, assumption = _old_revision_schema(metadata)

    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(f"CREATE SCHEMA {quoted_schema}")
            _use_schema(connection, quoted_schema)
            metadata.create_all(connection)
            connection.execute(venture.insert(), {
                "id": 1,
                "user_id": 1,
                "assumptions": [],
            })
            connection.execute(evidence.insert(), {
                "id": 1,
                "user_id": 1,
                "venture_id": 1,
                "evidence_type": "revenue_signal",
                "strength": "DIRECT",
                "collected_at": datetime.utcnow().date() - timedelta(days=61),
                "externally_validated": True,
                "validated_by": "Founder-entered reviewer",
                "stale_at": None,
            })
            connection.execute(assumption.insert(), {
                "id": 1,
                "user_id": 1,
                "venture_id": 1,
                "phase": 3,
                "assumption_text": "Must roll back atomically",
                "assumption_type": "STRONG_VALIDATION",
                "status": "VALIDATED",
                "evidence_ids": [1],
                "provenance": "EVIDENCE",
            })

        migration = _forward_migration()

        def fail_after_backfill(_connection):
            raise RuntimeError("injected post-backfill failure")

        migration._install_truth_constraints = fail_after_backfill
        with pytest.raises(RuntimeError, match="post-backfill failure"):
            with engine.begin() as connection:
                _use_schema(connection, quoted_schema)
                migration.op = Operations(MigrationContext.configure(connection))
                migration.upgrade()

        with engine.connect() as connection:
            _use_schema(connection, quoted_schema)
            evidence_row = connection.execute(sa.select(evidence)).one()
            assumption_row = connection.execute(sa.select(assumption)).one()
            assert evidence_row.stale_at is None
            assert evidence_row.externally_validated is True
            assert evidence_row.validated_by == "Founder-entered reviewer"
            assert assumption_row.assumption_type == "STRONG_VALIDATION"
            assert assumption_row.status == "VALIDATED"
            assert "ck_assumption_record_evidence_truth" not in _check_names(
                connection, "assumption_record"
            )
            assert "ck_evidence_ledger_no_self_validation" not in _check_names(
                connection, "evidence_ledger_entry"
            )
    finally:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                f"DROP SCHEMA IF EXISTS {quoted_schema} CASCADE"
            )
        engine.dispose()


def test_forward_migration_lock_timeout_rolls_back_without_partial_changes():
    database_url = require_disposable_postgres_runtime_url()
    engine = sa.create_engine(database_url)
    schema = f"assumption_forward_timeout_{uuid4().hex}"
    quoted_schema = engine.dialect.identifier_preparer.quote(schema)
    metadata = sa.MetaData()
    venture, evidence, assumption = _old_revision_schema(metadata)

    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(f"CREATE SCHEMA {quoted_schema}")
            _use_schema(connection, quoted_schema)
            metadata.create_all(connection)
            connection.execute(venture.insert(), {
                "id": 1,
                "user_id": 1,
                "assumptions": [],
            })
            connection.execute(evidence.insert(), {
                "id": 1,
                "user_id": 1,
                "venture_id": 1,
                "strength": "OPINION",
                "externally_validated": True,
                "validated_by": "Founder-entered reviewer",
                "stale_at": None,
            })
            connection.execute(assumption.insert(), {
                "id": 1,
                "user_id": 1,
                "venture_id": 1,
                "phase": 3,
                "assumption_text": "False external validation",
                "assumption_type": "VERIFIED_FACT",
                "status": "VALIDATED",
                "evidence_ids": [1],
                "provenance": "EVIDENCE",
            })

        writer = engine.connect()
        writer_transaction = writer.begin()
        _use_schema(writer, quoted_schema)
        writer.execute(
            venture.update()
            .where(venture.c.id == 1)
            .values(assumptions=[])
        )

        migration = _forward_migration()
        migration._POSTGRES_LOCK_TIMEOUT = "100ms"
        with pytest.raises(RuntimeError, match="write barrier within 100ms"):
            with engine.begin() as connection:
                _use_schema(connection, quoted_schema)
                migration.op = Operations(MigrationContext.configure(connection))
                migration.upgrade()

        writer_transaction.commit()
        writer.close()
        with engine.connect() as connection:
            _use_schema(connection, quoted_schema)
            evidence_row = connection.execute(sa.select(evidence)).one()
            assumption_row = connection.execute(sa.select(assumption)).one()
            assert evidence_row.externally_validated is True
            assert evidence_row.validated_by == "Founder-entered reviewer"
            assert evidence_row.stale_at is None
            assert assumption_row.assumption_type == "VERIFIED_FACT"
            assert assumption_row.status == "VALIDATED"
            assert "ck_assumption_record_evidence_truth" not in _check_names(
                connection, "assumption_record"
            )
            assert "ck_evidence_ledger_no_self_validation" not in _check_names(
                connection, "evidence_ledger_entry"
            )
    finally:
        if "writer_transaction" in locals() and writer_transaction.is_active:
            writer_transaction.rollback()
        if "writer" in locals():
            writer.close()
        with engine.begin() as connection:
            connection.exec_driver_sql(
                f"DROP SCHEMA IF EXISTS {quoted_schema} CASCADE"
            )
        engine.dispose()
