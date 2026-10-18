from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import sqlalchemy as sa
import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from flask import Flask

from migrate_upgrade import get_head_revision


MIGRATIONS = (
    "20260728_03_workspace_action_review_queue.py",
    "20260728_04_notification_reminders.py",
    "20260728_04_workspace_collaboration_events.py",
    "20260728_05_collection_query_indexes.py",
    "20260728_06_assessment_collection_integrity.py",
    "20260729_01_founder_profile_version_integrity.py",
    "20260729_02_credit_checkout_lifecycle.py",
    "20260729_03_data_consent_append_only.py",
    "20260801_01_owner_lifecycle_audit.py",
    "20260801_02_notification_reminder_integrity.py",
    "20260801_03_assumption_provenance_truth.py",
    "20260801_04_assumption_provenance_forward.py",
    "20260808_01_credit_purchase_reversals.py",
    "20260905_01_exact_usage_amounts.py",
    "20260905_02_exact_credit_reversals.py",
    "20260906_01_component_identity.py",
)


def _load_migration(filename):
    path = Path(__file__).parents[1] / "migrations" / "versions" / filename
    spec = spec_from_file_location(path.stem, path)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def test_sqlite_workspace_membership_baseline_upgrades_through_current_head():
    engine = sa.create_engine("sqlite://")
    metadata = sa.MetaData()
    sa.Table("user", metadata, sa.Column("id", sa.Integer, primary_key=True))
    sa.Table("workspace", metadata, sa.Column("id", sa.Integer, primary_key=True))
    sa.Table("user_action", metadata, sa.Column("id", sa.Integer, primary_key=True))
    sa.Table('venture_component_record', metadata, sa.Column('id', sa.Integer, primary_key=True),
             sa.Column('user_id', sa.Integer, nullable=False), sa.Column('venture_id', sa.Integer),
             sa.Column('component_id', sa.String(100), nullable=False))
    sa.Table(
        'credit_account', metadata,
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('balance', sa.Integer, nullable=False),
        sa.Column('monthly_cap', sa.Integer),
        sa.Column('monthly_spend', sa.Integer, nullable=False),
    )
    sa.Table(
        "workspace_membership",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("workspace_id", sa.Integer),
        sa.Column("user_id", sa.Integer),
        sa.Column("revoked_at", sa.DateTime),
        sa.Column("created_at", sa.DateTime),
    )
    sa.Table(
        "credit_ledger_entry",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column('billed_credits', sa.Integer, nullable=False),
        sa.Column('balance_after', sa.Integer, nullable=False),
        sa.Column("user_id", sa.Integer),
        sa.Column("created_at", sa.DateTime),
    )
    sa.Table(
        "assessment",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer),
        sa.Column("phase_id", sa.String(50)),
        sa.Column("phase_name", sa.String(100)),
        sa.Column("started_at", sa.DateTime),
        sa.Column("completed_at", sa.DateTime),
        sa.Column("is_completed", sa.Boolean),
        sa.Column("progress_percentage", sa.Integer),
        sa.Column("assessment_data", sa.JSON),
    )
    sa.Table(
        "assessment_response",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("assessment_id", sa.Integer),
        sa.Column("question_id", sa.String(100)),
        sa.Column("created_at", sa.DateTime),
        sa.Column("updated_at", sa.DateTime),
    )
    sa.Table(
        "evidence_ledger_entry",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer),
        sa.Column("venture_id", sa.Integer),
        sa.Column("created_at", sa.DateTime),
        sa.Column("collected_at", sa.Date),
        sa.Column("evidence_type", sa.String(50)),
        sa.Column("strength", sa.String(20)),
        sa.Column("externally_validated", sa.Boolean),
        sa.Column("validated_by", sa.String(200)),
        sa.Column("stale_at", sa.DateTime),
    )
    sa.Table(
        "venture_record",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("assumptions", sa.JSON, nullable=False),
    )
    sa.Table(
        "assumption_record",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("venture_id", sa.Integer),
        sa.Column("phase", sa.Integer),
        sa.Column("assumption_text", sa.Text, nullable=False),
        sa.Column("assumption_type", sa.String(50), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("evidence_ids", sa.JSON, nullable=False),
        sa.Column("source_action_id", sa.Integer),
        sa.Column("source_version", sa.String(100)),
    )
    sa.Table(
        "competitor_entry",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer),
        sa.Column("venture_id", sa.Integer),
        sa.Column("created_at", sa.DateTime),
    )
    sa.Table(
        "founder_readiness_profile",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("is_latest", sa.Boolean, nullable=False),
    )

    with engine.begin() as connection:
        metadata.create_all(connection)
        operations = Operations(MigrationContext.configure(connection))
        migrations = []
        for filename in MIGRATIONS:
            migration = _load_migration(filename)
            migration.op = operations
            migration.upgrade()
            migrations.append(migration)

        inspector = sa.inspect(connection)
        assert get_head_revision() == "component_identity"
        assert "workspace_id" in {
            column["name"] for column in inspector.get_columns("user_action")
        }
        workspace_fks = inspector.get_foreign_keys("user_action")
        assert any(
            fk["constrained_columns"] == ["workspace_id"]
            and fk["referred_table"] == "workspace"
            and fk["options"].get("ondelete") == "SET NULL"
            for fk in workspace_fks
        )
        assert {
            "notification_reminder",
            "account_erasure_receipt",
            "workspace_invitation",
            "workspace_audit_event",
            "credit_checkout_intent",
            "credit_purchase_adjustment",
            "owner_audit_event",
            "stripe_webhook_event",
        }.issubset(inspector.get_table_names())
        checkout_columns = {
            column["name"]: column
            for column in inspector.get_columns("credit_checkout_intent")
        }
        assert checkout_columns["user_id"]["nullable"] is True
        assert {
            "provider_payment_intent_id",
            "provider_charge_id",
            "provider_livemode",
            "reversed_amount_cents",
            "reversed_credits",
            "reconciliation_required",
        }.issubset(checkout_columns)
        assert {
            "reversed_amount_cents",
            "reversed_credits",
        }.issubset({
            column["name"]
            for column in inspector.get_columns("credit_ledger_entry")
        })
        assert {
            "ix_credit_ledger_entry_user_created_id",
        }.issubset(
            index["name"] for index in inspector.get_indexes("credit_ledger_entry")
        )
        assert {
            "ix_workspace_membership_user_active_created_id",
            "ix_workspace_membership_workspace_active_created_id",
        }.issubset(
            index["name"] for index in inspector.get_indexes("workspace_membership")
        )
        assert {
            "uq_assessment_user_phase",
        }.issubset(
            constraint["name"]
            for constraint in inspector.get_unique_constraints("assessment")
        )
        assert {
            "uq_assessment_response_question",
        }.issubset(
            constraint["name"]
            for constraint in inspector.get_unique_constraints(
                "assessment_response"
            )
        )
        assert {
            "ix_assessment_response_assessment_created_id",
        }.issubset(
            index["name"]
            for index in inspector.get_indexes("assessment_response")
        )
        assert {
            "uq_founder_readiness_profile_user_version",
        }.issubset(
            index["name"]
            for index in inspector.get_indexes("founder_readiness_profile")
        )
        reminder_columns = {
            column["name"]: column
            for column in inspector.get_columns("notification_reminder")
        }
        assert reminder_columns["operation_id"]["nullable"] is False
        assert reminder_columns["request_fingerprint"]["nullable"] is False
        assert {
            "uq_notification_reminder_user_operation",
        }.issubset(
            constraint["name"]
            for constraint in inspector.get_unique_constraints(
                "notification_reminder"
            )
        )
        assert {
            "ix_notification_reminder_user_due_id_status",
        }.issubset(
            index["name"]
            for index in inspector.get_indexes("notification_reminder")
        )
        assert {
            "ck_assumption_record_type",
            "ck_assumption_record_status",
            "ck_assumption_record_provenance",
            "ck_assumption_record_ai_provenance",
            "ck_assumption_record_evidence_truth",
        }.issubset(
            constraint["name"]
            for constraint in inspector.get_check_constraints(
                "assumption_record"
            )
        )
        assert "ck_evidence_ledger_no_self_validation" in {
            constraint["name"]
            for constraint in inspector.get_check_constraints(
                "evidence_ledger_entry"
            )
        }
        assert {
            column["name"]: column
            for column in inspector.get_columns("assumption_record")
        }["provenance"]["nullable"] is False

        for migration in reversed(migrations):
            migration.downgrade()
        inspector = sa.inspect(connection)
        assert "workspace_id" not in {
            column["name"] for column in inspector.get_columns("user_action")
        }
        assert {
            "notification_reminder",
            "account_erasure_receipt",
            "workspace_invitation",
            "workspace_audit_event",
            "credit_checkout_intent",
            "credit_purchase_adjustment",
            "owner_audit_event",
            "stripe_webhook_event",
        }.isdisjoint(inspector.get_table_names())
        assert "uq_founder_readiness_profile_user_version" not in {
            index["name"]
            for index in inspector.get_indexes("founder_readiness_profile")
        }


def test_owner_lifecycle_migration_rekeys_invites_and_refuses_evidence_loss():
    engine = sa.create_engine("sqlite://")
    metadata = sa.MetaData()
    user = sa.Table(
        "user",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("email", sa.String, nullable=False),
    )
    invitation = sa.Table(
        "workspace_invitation",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("workspace_id", sa.Integer, nullable=False),
        sa.Column("email_digest", sa.String(64)),
        sa.Column("token_hash", sa.String(64)),
        sa.Column("status", sa.String(20), nullable=False),
    )
    app = Flask("owner-lifecycle-migration-test")
    app.config.update(
        SECRET_KEY="pre-migration-session-key",
        INVITATION_LOOKUP_KEY="stable-invitation-lookup-key",
    )
    migration = _load_migration("20260801_01_owner_lifecycle_audit.py")

    with app.app_context(), engine.begin() as connection:
        metadata.create_all(connection)
        connection.execute(user.insert().values(
            id=1,
            email="existing-founder@example.test",
        ))
        connection.execute(invitation.insert(), (
            {
                "id": 1,
                "workspace_id": 1,
                "email_digest": migration._legacy_invitation_digest(
                    "existing-founder@example.test",
                    app.config["SECRET_KEY"],
                ),
                "token_hash": "a" * 64,
                "status": "PENDING",
            },
            {
                "id": 2,
                "workspace_id": 1,
                "email_digest": migration._legacy_invitation_digest(
                    "not-registered@example.test",
                    app.config["SECRET_KEY"],
                ),
                "token_hash": "b" * 64,
                "status": "PENDING",
            },
        ))
        migration.op = Operations(MigrationContext.configure(connection))
        migration.upgrade()

        rows = connection.execute(
            sa.select(invitation).order_by(invitation.c.id)
        ).mappings().all()
        assert rows[0]["email_digest"] == migration._invitation_digest(
            "existing-founder@example.test",
            app.config["INVITATION_LOOKUP_KEY"],
        )
        assert rows[0]["status"] == "PENDING"
        assert rows[1]["email_digest"] is None
        assert rows[1]["token_hash"] is None
        assert rows[1]["status"] == "EXPIRED"

        connection.execute(sa.text(
            "INSERT INTO owner_audit_event "
            "(user_id, actor_kind, event_type, resource_type, resource_id, "
            "correlation_key, event_metadata) VALUES "
            "(1, 'OWNER', 'account.created', 'user', '1', "
            "'migration-proof', '{}')"
        ))
        with pytest.raises(RuntimeError, match="retained evidence"):
            migration.downgrade()
        assert {
            "account_erasure_receipt",
            "owner_audit_event",
        }.issubset(sa.inspect(connection).get_table_names())

        connection.execute(sa.text("DELETE FROM owner_audit_event"))
        receipt = sa.Table(
            "account_erasure_receipt",
            sa.MetaData(),
            autoload_with=connection,
        )
        connection.execute(receipt.insert().values(
            receipt_id=f"del_{'a' * 32}",
            anonymized_user_id=1,
            deleted_at=sa.func.current_timestamp(),
            operation_token_hash="b" * 64,
            counts={"user_anonymized": 1},
        ))
        with pytest.raises(RuntimeError, match="retained evidence"):
            migration.downgrade()
        assert {
            "account_erasure_receipt",
            "owner_audit_event",
        }.issubset(sa.inspect(connection).get_table_names())

        connection.execute(receipt.delete())
        migration.downgrade()
        assert {
            "account_erasure_receipt",
            "owner_audit_event",
        }.isdisjoint(sa.inspect(connection).get_table_names())
