"""Automatic migration bootstrap / upgrade script (idempotent).

Scenarios handled:
  A) Truly fresh DB (no tables at all, including no alembic_version):
      - Use db.create_all() to create all tables from current models
      - Stamp alembic_version to HEAD_REVISION directly
  B) Empty alembic_version table (table exists but no rows) + no core tables:
      - Same as (A): db.create_all() + stamp to HEAD_REVISION
  C) Legacy DB: tables (like user) exist but alembic_version table missing.
      - Stamp base revision, apply manual patches, advance to HEAD_REVISION.
  D) Normal subsequent deploy: alembic_version exists with a row => upgrade() to head.

Note: The sprint13 migration (20260513_01_sprint13) is a no-op stub that assumed
tables were pre-existing. On a fresh DB we bypass it via db.create_all() + stamp.
"""
from __future__ import annotations
import os
from sqlalchemy import text, inspect, create_engine
from sqlalchemy.exc import ProgrammingError

BASE_REVISION = "479a67b65e65"               # initial schema revision id
HEAD_REVISION = "20260515_01_user_subscription"      # current head revision id

def main():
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

    stamped = False
    manual_patch_applied = False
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
            # Legacy schema without alembic_version: stamp & apply manual diffs.
            print("[migrate_upgrade] Legacy schema detected (tables exist, no alembic_version).")
            # Create version table & stamp base
            conn.execute(text("CREATE TABLE IF NOT EXISTS alembic_version (version_num VARCHAR(32) NOT NULL)"))
            # Clear any existing row just in case
            try:
                conn.execute(text("DELETE FROM alembic_version"))
            except Exception:
                pass
            conn.execute(text("INSERT INTO alembic_version (version_num) VALUES (:v)"), {"v": BASE_REVISION})
            print(f"[migrate_upgrade] Stamped base revision {BASE_REVISION}.")
            stamped = True

            # Manual patch: expand password_hash length if still 128
            try:
                q = text("""
                    SELECT character_maximum_length
                    FROM information_schema.columns
                    WHERE table_name='user' AND column_name='password_hash'
                """)
                res = conn.execute(q).scalar()
                if res is not None and res < 300:
                    print(f"[migrate_upgrade] Expanding password_hash from {res} to 300...")
                    conn.execute(text("ALTER TABLE \"user\" ALTER COLUMN password_hash TYPE VARCHAR(300)"))
                    manual_patch_applied = True
                else:
                    print("[migrate_upgrade] password_hash already >= 300; no manual alter needed.")
            except Exception as e:
                print(f"[migrate_upgrade] Manual patch (password_hash) failed: {e}")

            # Advance version table straight to head if manual patch covered latest structural change
            try:
                conn.execute(text("DELETE FROM alembic_version"))
                conn.execute(text("INSERT INTO alembic_version (version_num) VALUES (:v)"), {"v": HEAD_REVISION})
                print(f"[migrate_upgrade] Set alembic_version to head {HEAD_REVISION} (manual path).")
            except Exception as e:
                print(f"[migrate_upgrade] Failed setting head revision: {e}")
        else:
            print("[migrate_upgrade] Normal migration path (version table present and core tables exist).")

    # Handle fresh DB: create all tables from models then stamp to head
    if use_create_all:
        try:
            import sys
            sys.path.insert(0, '/app')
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
            import src.models.adaptive_assessment  # noqa: F401
            import src.models.benchmark_data  # noqa: F401
            import src.models.ecosystem    # noqa: F401
            import src.models.onboarding   # noqa: F401
            import src.models.vos_records  # noqa: F401
            import src.models.subscription  # noqa: F401
            with _app.app_context():
                _db.create_all()
                print("[migrate_upgrade] db.create_all() complete.")
                with _db.engine.connect() as conn2:
                    conn2.execute(text("DELETE FROM alembic_version"))
                    conn2.execute(text(
                        "INSERT INTO alembic_version (version_num) VALUES (:v)"
                    ), {"v": HEAD_REVISION})
                    conn2.commit()
            print(f"[migrate_upgrade] Fresh DB bootstrapped and stamped to {HEAD_REVISION}.")
        except Exception as e:
            print(f"[migrate_upgrade] db.create_all() bootstrap failed: {e}")
            raise  # Re-raise so entrypoint knows it failed
        return

    # If we stamped legacy DB we already set head; skip full upgrade to avoid duplicate table errors.
    if stamped:
        print("[migrate_upgrade] Legacy stamping complete. Skipping alembic upgrade().")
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
