"""Automatic migration bootstrap / upgrade script (idempotent).

Scenarios handled:
  A) Truly fresh DB (no tables at all, including no alembic_version):
      - Use db.create_all() to create all tables from current models
      - Stamp alembic_version to the dynamically resolved Alembic head
  B) Empty alembic_version table (table exists but no rows) + no core tables:
      - Same as (A): db.create_all() + stamp to the current Alembic head
  C) Legacy DB: tables (like user) exist but alembic_version table missing.
      - The legacy application schema already includes the May baseline, so
        stamp that revision and apply every subsequent migration.
  D) Normal subsequent deploy: alembic_version exists with a row => upgrade() to head.

Note: The sprint13 migration (20260513_01_sprint13) is a no-op stub that assumed
tables were pre-existing. On a fresh DB we bypass it via db.create_all() and stamp
the dynamically resolved Alembic head.
"""
from __future__ import annotations
import os
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text, inspect, create_engine
from sqlalchemy.exc import ProgrammingError

# Legacy deployments predate Alembic metadata but already include the schema
# through this revision.  Starting earlier would replay non-idempotent column
# additions; starting at the dynamic head would skip newly added migrations.
LEGACY_BASELINE_REVISION = "20260515_01_user_subscription"


def get_head_revision() -> str:
    """Resolve the Alembic head from the migration scripts, never a constant."""
    project_root = os.path.dirname(os.path.abspath(__file__))
    config = Config(os.path.join(project_root, "migrations", "alembic.ini"))
    config.set_main_option("script_location", os.path.join(project_root, "migrations"))
    heads = ScriptDirectory.from_config(config).get_heads()
    if len(heads) != 1:
        raise RuntimeError(f"Expected exactly one Alembic head, found: {heads}")
    return heads[0]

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
    except Exception as e:
        print(f"[migrate_upgrade] Failed to create engine: {e}")
        return

    use_create_all = False

    with engine.begin() as conn:  # transaction
        inspector = inspect(conn)
        tables = inspector.get_table_names()
        has_version = "alembic_version" in tables
        core_tables_present = "user" in tables

        if not core_tables_present:
            # Fresh or empty DB (alembic_version may or may not exist with no rows).
            # The sprint13 migration is a stub, so flask db upgrade would fail.
            # Use db.create_all() to create all tables from current models instead.
            print("[migrate_upgrade] Fresh DB detected (no core tables). Will use db.create_all() + stamp.")
            use_create_all = True
        elif not has_version and core_tables_present:
            # Legacy schema without Alembic metadata: preserve its known schema
            # baseline, then run only migrations added since that release.
            print("[migrate_upgrade] Legacy schema detected (tables exist, no alembic_version).")
            # Create version table & stamp the supported legacy baseline.
            # VARCHAR(255): some later revision ids (e.g. 20260720_03_private_knowledge_context)
            # exceed Alembic's default VARCHAR(32) and would truncate-error on stamp/insert.
            conn.execute(text("CREATE TABLE IF NOT EXISTS alembic_version (version_num VARCHAR(255) NOT NULL)"))
            # Clear any existing row just in case
            try:
                conn.execute(text("DELETE FROM alembic_version"))
            except Exception:
                pass
            conn.execute(text("INSERT INTO alembic_version (version_num) VALUES (:v)"), {"v": LEGACY_BASELINE_REVISION})
            print(f"[migrate_upgrade] Stamped legacy baseline {LEGACY_BASELINE_REVISION}.")
            # Continue through the normal Alembic upgrade below.  Stamping the
            # latest revision here would silently skip any newer migrations.
        else:
            print("[migrate_upgrade] Normal migration path (version table present and core tables exist).")

    # Handle fresh DB: create all tables from models then stamp to head
    if use_create_all:
        try:
            import sys
            project_root = os.path.dirname(os.path.abspath(__file__))
            if project_root not in sys.path:
                sys.path.insert(0, project_root)
            from src.main import app as _app  # type: ignore
            from src.models.assessment import db as _db
            # Import all model modules so db.create_all() knows every table
            import src.models.venture_record   # noqa: F401
            import src.models.founder_profile  # noqa: F401
            import src.models.market_research  # noqa: F401
            import src.models.business_development  # noqa: F401
            import src.models.business_pillars  # noqa: F401
            import src.models.concept_testing  # noqa: F401
            import src.models.prototype_testing  # noqa: F401
            import src.models.user_action  # noqa: F401
            import src.models.venture  # noqa: F401
            import src.models.data_consent_log  # noqa: F401
            import src.models.external_connection  # noqa: F401
            import src.models.benchmark_data  # noqa: F401
            import src.models.email_send_log  # noqa: F401
            import src.models.ecosystem    # noqa: F401
            import src.models.onboarding   # noqa: F401
            import src.models.subscription  # noqa: F401
            import src.models.credits  # noqa: F401
            import src.models.sandbox_execution_log  # noqa: F401
            import src.models.sandbox_receipt  # noqa: F401
            with _app.app_context():
                _db.create_all()
                print("[migrate_upgrade] db.create_all() complete.")
                with _db.engine.connect() as conn2:
                    # VARCHAR(255): see comment above the legacy-schema stamp for why
                    # this can't be VARCHAR(32) — the head revision id itself is
                    # longer than that once inserted below.
                    conn2.execute(text(
                        "CREATE TABLE IF NOT EXISTS alembic_version "
                        "(version_num VARCHAR(255) NOT NULL)"
                    ))
                    conn2.execute(text("DELETE FROM alembic_version"))
                    conn2.execute(text(
                        "INSERT INTO alembic_version (version_num) VALUES (:v)"
                    ), {"v": head_revision})
                    conn2.commit()
            print(f"[migrate_upgrade] Fresh DB bootstrapped and stamped to {head_revision}.")
        except Exception as e:
            print(f"[migrate_upgrade] db.create_all() bootstrap failed: {e}")
            raise  # Re-raise so entrypoint knows it failed
        return

    # Already-versioned DB -> run upgrade() normally
    try:
        from src.main import app  # type: ignore
        from flask_migrate import upgrade
        with app.app_context():
            upgrade()
            print("[migrate_upgrade] Standard upgrade to head complete.")
    except Exception as e:
        print(f"[migrate_upgrade] Upgrade failed: {e}")
        raise

if __name__ == "__main__":
    main()
