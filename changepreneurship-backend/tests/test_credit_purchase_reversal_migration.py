from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def _load_migration():
    path = (
        Path(__file__).parents[1]
        / "migrations"
        / "versions"
        / "20260808_01_credit_purchase_reversals.py"
    )
    spec = spec_from_file_location(path.stem, path)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def _legacy_schema(
    checkout_user_fk_name="fk_credit_checkout_intent_user_id",
):
    metadata = sa.MetaData()
    user = sa.Table(
        "user",
        metadata,
        sa.Column("id", sa.Integer(), primary_key=True),
    )
    checkout = sa.Table(
        "credit_checkout_intent",
        metadata,
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("checkout_key", sa.String(64), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("credits", sa.Integer(), nullable=False),
        sa.Column("amount_cents", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("provider_session_id", sa.String(255)),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("resolved_at", sa.DateTime()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "status IN ('CREATING', 'OPEN', 'CREDITED', 'EXPIRED', "
            "'FAILED', 'RECONCILIATION_REQUIRED')",
            name="ck_credit_checkout_intent_status",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["user.id"],
            name=checkout_user_fk_name,
            ondelete="RESTRICT",
        ),
    )
    ledger = sa.Table(
        "credit_ledger_entry",
        metadata,
        sa.Column("id", sa.Integer(), primary_key=True),
    )
    return metadata, user, checkout, ledger


def test_reversal_migration_upgrades_schema_and_guards_detached_downgrade():
    engine = sa.create_engine("sqlite://")
    metadata, _user, checkout, _ledger = _legacy_schema()
    migration = _load_migration()

    with engine.begin() as connection:
        metadata.create_all(connection)
        migration.op = Operations(MigrationContext.configure(connection))
        migration.upgrade()

        inspector = sa.inspect(connection)
        assert {
            "credit_purchase_adjustment",
            "stripe_webhook_event",
        }.issubset(inspector.get_table_names())
        connection.execute(checkout.insert().values(
            id=1,
            checkout_key="detached-checkout",
            user_id=None,
            credits=100,
            amount_cents=1000,
            currency="eur",
            status="REVERSED",
            expires_at=sa.func.current_timestamp(),
            created_at=sa.func.current_timestamp(),
            updated_at=sa.func.current_timestamp(),
        ))

        with pytest.raises(RuntimeError, match="detached credit checkout"):
            migration.downgrade()

        inspector = sa.inspect(connection)
        assert {
            "credit_purchase_adjustment",
            "stripe_webhook_event",
        }.issubset(inspector.get_table_names())
        assert {
            "reversed_credits",
            "reversed_amount_cents",
        }.issubset({
            column["name"]
            for column in inspector.get_columns("credit_ledger_entry")
        })


def test_reversal_migration_refuses_to_discard_active_owner_financial_evidence():
    engine = sa.create_engine("sqlite://")
    metadata, user, _checkout, _ledger = _legacy_schema()
    migration = _load_migration()

    with engine.begin() as connection:
        metadata.create_all(connection)
        migration.op = Operations(MigrationContext.configure(connection))
        migration.upgrade()
        connection.execute(user.insert().values(id=1))
        connection.execute(sa.text("""
            INSERT INTO credit_checkout_intent (
                id,
                checkout_key,
                user_id,
                credits,
                amount_cents,
                currency,
                status,
                provider_session_id,
                provider_payment_intent_id,
                provider_livemode,
                expires_at,
                created_at,
                updated_at
            ) VALUES (
                1,
                'active-owner-checkout',
                1,
                100,
                1000,
                'eur',
                'CREDITED',
                'cs_test_active_owner',
                'pi_test_active_owner',
                false,
                CURRENT_TIMESTAMP,
                CURRENT_TIMESTAMP,
                CURRENT_TIMESTAMP
            )
        """))

        with pytest.raises(RuntimeError, match="financial reversal evidence"):
            migration.downgrade()

        inspector = sa.inspect(connection)
        assert {
            "credit_purchase_adjustment",
            "stripe_webhook_event",
        }.issubset(inspector.get_table_names())
        assert "provider_payment_intent_id" in {
            column["name"]
            for column in inspector.get_columns("credit_checkout_intent")
        }


def test_reversal_migration_handles_create_all_style_owner_fk_name():
    engine = sa.create_engine("sqlite://")
    metadata, _user, _checkout, _ledger = _legacy_schema(
        "credit_checkout_intent_user_id_fkey"
    )
    migration = _load_migration()

    with engine.begin() as connection:
        metadata.create_all(connection)
        migration.op = Operations(MigrationContext.configure(connection))
        migration.upgrade()
        migration.downgrade()

        inspector = sa.inspect(connection)
        assert "credit_purchase_adjustment" not in inspector.get_table_names()
        assert "stripe_webhook_event" not in inspector.get_table_names()
        assert "provider_payment_intent_id" not in {
            column["name"]
            for column in inspector.get_columns("credit_checkout_intent")
        }
