"""Automatic migration bootstrap / upgrade script (idempotent).

Scenarios handled:
  A) Truly empty application schema (no relations except an optional empty
     alembic_version table):
      - Use db.create_all() to create all tables from current models
      - Stamp alembic_version to the dynamically resolved Alembic head
  B) Non-empty schema with no recorded Alembic revision:
      - Fail closed for operator review; never infer or stamp a revision
  C) Version row(s) plus application relations:
      - Run Alembic upgrade() to head only from the declared in-place upgrade
        baseline or one of its descendants
  D) Version row(s) without application relations:
      - Fail closed instead of silently recreating the application schema

Note: The sprint13 migration (20260513_01_sprint13) is a no-op stub that assumed
tables were pre-existing. On a fresh DB we bypass it via db.create_all() and stamp
the dynamically resolved Alembic head. Unversioned legacy schemas are not
automatically supported because the repository has no authoritative complete
fingerprint for their physical schema.
"""
from __future__ import annotations

import os
import sys
from contextlib import contextmanager

from alembic.config import Config
from alembic.script import ScriptDirectory
from alembic.script.revision import ResolutionError
from sqlalchemy import create_engine, inspect, text


ALEMBIC_VERSION_TABLE = "alembic_version"
MINIMUM_SUPPORTED_UPGRADE_REVISION = "workspace_action_review_queue"
MIGRATION_ADVISORY_LOCK_ID = 0x434850524D494752  # "CHPRMIGR"


def _script_directory() -> ScriptDirectory:
    project_root = os.path.dirname(os.path.abspath(__file__))
    config = Config(os.path.join(project_root, "migrations", "alembic.ini"))
    config.set_main_option(
        "script_location",
        os.path.join(project_root, "migrations"),
    )
    return ScriptDirectory.from_config(config)


def get_head_revision() -> str:
    """Resolve the Alembic head from the migration scripts, never a constant."""
    heads = _script_directory().get_heads()
    if len(heads) != 1:
        raise RuntimeError(f"Expected exactly one Alembic head, found: {heads}")
    return heads[0]


def _database_revisions(connection) -> tuple[str, ...]:
    return tuple(
        connection.execute(
            text(f"SELECT version_num FROM {ALEMBIC_VERSION_TABLE}")
        ).scalars()
    )


def _validate_supported_upgrade_revisions(connection) -> tuple[str, ...]:
    """Fail before Alembic mutates schemas older than the reviewed baseline."""
    revisions = _database_revisions(connection)
    script = _script_directory()
    unsupported = []
    for revision in revisions:
        try:
            lineage = {
                candidate.revision
                for candidate in script.iterate_revisions(revision, "base")
            }
        except ResolutionError:
            unsupported.append(revision)
            continue
        if MINIMUM_SUPPORTED_UPGRADE_REVISION not in lineage:
            unsupported.append(revision)

    if unsupported:
        unsupported_display = ", ".join(sorted(unsupported))
        raise RuntimeError(
            "Database revision(s) predate or fall outside the minimum "
            "supported in-place upgrade baseline "
            f"{MINIMUM_SUPPORTED_UPGRADE_REVISION}: "
            f"{unsupported_display}. Restore a verified backup and use a "
            "reviewed baseline migration; never stamp a legacy schema blindly."
        )
    return revisions


def _migration_mode(connection) -> str:
    """Return ``bootstrap`` or ``upgrade`` without mutating the schema."""
    inspector = inspect(connection)
    tables = set(inspector.get_table_names())
    views = set(inspector.get_view_names())
    has_version_table = ALEMBIC_VERSION_TABLE in tables
    application_relations = tables | views
    if has_version_table:
        application_relations.remove(ALEMBIC_VERSION_TABLE)

    revisions = ()
    if has_version_table:
        revisions = _database_revisions(connection)
        if any(
            not isinstance(revision, str) or not revision.strip()
            for revision in revisions
        ):
            raise RuntimeError("Malformed Alembic revision metadata")

    if revisions:
        if not application_relations:
            raise RuntimeError(
                "Alembic revision metadata exists without an application schema"
            )
        return "upgrade"

    if application_relations:
        raise RuntimeError(
            "A non-empty application schema has no recorded Alembic revision"
        )
    return "bootstrap"


@contextmanager
def _migration_advisory_lock(engine):
    """Serialize every replica's inspect/bootstrap/upgrade decision."""
    if engine.dialect.name != "postgresql":
        raise RuntimeError(
            "Automatic production migrations require PostgreSQL advisory locks"
        )
    connection = engine.connect()
    acquired = False
    try:
        connection.execute(
            text("SELECT pg_advisory_lock(:lock_id)"),
            {"lock_id": MIGRATION_ADVISORY_LOCK_ID},
        )
        # The lock is session-scoped, so ending SQLAlchemy's implicit
        # transaction does not release it. Keeping this connection open holds
        # the fence while Alembic uses its own connection.
        connection.commit()
        acquired = True
        yield
    finally:
        try:
            if acquired:
                try:
                    connection.execute(
                        text("SELECT pg_advisory_unlock(:lock_id)"),
                        {"lock_id": MIGRATION_ADVISORY_LOCK_ID},
                    )
                    connection.commit()
                except Exception as exc:
                    # Discarding the physical PostgreSQL session releases a
                    # session advisory lock when explicit unlock cannot be
                    # acknowledged. Do not return that session to the pool.
                    print(
                        "[migrate_upgrade] Advisory unlock required connection "
                        f"cleanup ({type(exc).__name__}).",
                        file=sys.stderr,
                    )
                    connection.invalidate()
        finally:
            connection.close()


def _run_migration_with_lock_held(engine, head_revision: str) -> None:
    """Inspect and mutate the schema while the process advisory lock is held."""
    bootstrap_attempted = False
    try:
        with engine.begin() as conn:  # transaction
            migration_mode = _migration_mode(conn)

            if migration_mode == "upgrade":
                _validate_supported_upgrade_revisions(conn)
                print("[migrate_upgrade] Normal migration path (versioned schema).")
            else:
                print(
                    "[migrate_upgrade] Empty application schema detected. "
                    "Will use db.create_all() + stamp."
                )
                # Keep model creation and the revision stamp in one transaction
                # so a failed bootstrap cannot leave an unversioned partial
                # schema.
                bootstrap_attempted = True
                project_root = os.path.dirname(os.path.abspath(__file__))
                if project_root not in sys.path:
                    sys.path.insert(0, project_root)
                from src.main import app as _app  # type: ignore
                from src.models.assessment import db as _db

                with _app.app_context():
                    _db.metadata.create_all(bind=conn)
                    conn.execute(text(f"DROP TABLE IF EXISTS {ALEMBIC_VERSION_TABLE}"))
                    conn.execute(
                        text(
                            f"CREATE TABLE {ALEMBIC_VERSION_TABLE} ("
                            "version_num VARCHAR(255) NOT NULL, "
                            "CONSTRAINT alembic_version_pkc "
                            "PRIMARY KEY (version_num))"
                        )
                    )
                    conn.execute(
                        text(
                            f"INSERT INTO {ALEMBIC_VERSION_TABLE} "
                            "(version_num) VALUES (:v)"
                        ),
                        {"v": head_revision},
                    )
    except Exception as exc:
        operation = (
            "db.create_all() bootstrap"
            if bootstrap_attempted
            else "Schema inspection"
        )
        print(
            f"[migrate_upgrade] {operation} failed closed "
            f"({type(exc).__name__}).",
            file=sys.stderr,
        )
        raise

    if bootstrap_attempted:
        print("[migrate_upgrade] db.create_all() complete.")
        print(
            "[migrate_upgrade] Fresh DB bootstrapped and stamped to "
            f"{head_revision}."
        )
        return

    try:
        from src.main import app  # type: ignore
        from flask_migrate import upgrade
        with app.app_context():
            upgrade()
            print("[migrate_upgrade] Standard upgrade to head complete.")
    except Exception as exc:
        print(
            f"[migrate_upgrade] Upgrade failed ({type(exc).__name__}).",
            file=sys.stderr,
        )
        raise


def main():
    head_revision = get_head_revision()
    url = os.environ.get("DATABASE_URL")
    if not url:
        print("[migrate_upgrade] No DATABASE_URL set; skipping.")
        return
    if url.startswith("sqlite"):
        print("[migrate_upgrade] SQLite detected; skipping stamp logic (Flask create_all covers dev).")
        return

    # Normalize: strip +driver for SQLAlchemy engine creation if necessary
    sa_url = url
    try:
        engine = create_engine(sa_url, pool_pre_ping=True)
    except Exception as exc:
        print(
            f"[migrate_upgrade] Failed to create engine ({type(exc).__name__}).",
            file=sys.stderr,
        )
        raise

    try:
        with _migration_advisory_lock(engine):
            _run_migration_with_lock_held(engine, head_revision)
    finally:
        engine.dispose()

if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit(1) from None
