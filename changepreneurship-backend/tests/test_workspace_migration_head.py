from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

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
        assert get_head_revision() == "data_consent_append_only"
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
            "workspace_invitation",
            "workspace_audit_event",
            "credit_checkout_intent",
        }.issubset(inspector.get_table_names())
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

        for migration in reversed(migrations):
            migration.downgrade()
        inspector = sa.inspect(connection)
        assert "workspace_id" not in {
            column["name"] for column in inspector.get_columns("user_action")
        }
        assert {
            "notification_reminder",
            "workspace_invitation",
            "workspace_audit_event",
            "credit_checkout_intent",
        }.isdisjoint(inspector.get_table_names())
        assert "uq_founder_readiness_profile_user_version" not in {
            index["name"]
            for index in inspector.get_indexes("founder_readiness_profile")
        }
