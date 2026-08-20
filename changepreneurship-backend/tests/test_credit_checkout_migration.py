from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def _load_migration():
    path = (
        Path(__file__).parents[1]
        / "migrations"
        / "versions"
        / "20260729_02_credit_checkout_lifecycle.py"
    )
    spec = spec_from_file_location(path.stem, path)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def test_credit_checkout_lifecycle_migration_upgrades_and_downgrades():
    engine = sa.create_engine("sqlite://")
    metadata = sa.MetaData()
    sa.Table(
        "user",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
    )

    with engine.begin() as connection:
        metadata.create_all(connection)
        migration = _load_migration()
        migration.op = Operations(MigrationContext.configure(connection))

        migration.upgrade()
        inspector = sa.inspect(connection)
        assert "credit_checkout_intent" in inspector.get_table_names()
        assert {
            "checkout_key",
            "user_id",
            "credits",
            "amount_cents",
            "currency",
            "status",
            "provider_session_id",
            "expires_at",
            "resolved_at",
            "created_at",
            "updated_at",
        }.issubset({
            column["name"]
            for column in inspector.get_columns("credit_checkout_intent")
        })
        assert {
            "uq_credit_checkout_intent_checkout_key",
            "uq_credit_checkout_intent_provider_session_id",
        }.issubset({
            constraint["name"]
            for constraint in inspector.get_unique_constraints(
                "credit_checkout_intent"
            )
        })
        assert {
            "ix_credit_checkout_intent_user_status",
        }.issubset({
            index["name"]
            for index in inspector.get_indexes("credit_checkout_intent")
        })
        foreign_keys = inspector.get_foreign_keys(
            "credit_checkout_intent"
        )
        assert any(
            key["constrained_columns"] == ["user_id"]
            and key["referred_table"] == "user"
            and key["options"].get("ondelete") == "RESTRICT"
            for key in foreign_keys
        )

        migration.downgrade()
        assert "credit_checkout_intent" not in (
            sa.inspect(connection).get_table_names()
        )
