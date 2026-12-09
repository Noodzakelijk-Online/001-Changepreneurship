from importlib.util import module_from_spec, spec_from_file_location
from datetime import datetime
from pathlib import Path

import sqlalchemy as sa
import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from flask import Flask

from migrate_upgrade import (
    MINIMUM_SUPPORTED_UPGRADE_REVISION,
    _script_directory,
    get_head_revision,
)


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
    "20261016_01_venture_sector.py",
    "20261016_02_credit_user_monthly_cap.py",
    "20261016_03_commitment_confirmation.py",
    "20261016_04_phase6_document_content.py",
    "20261017_01_opportunity_pipeline.py",
    "20261017_02_institutional_pricing.py",
    "20261017_03_legacy_action_migration_map.py",
    "20261017_04_venture_financial_records.py",
    "20261017_05_longitudinal_outcomes.py",
    "20261017_06_outcome_capture_idempotency.py",
    "20261017_07_prevented_harm_records.py",
    "20261017_08_macro_dimension_assessments.py",
    "20261017_09_financial_record_append_only.py",
    "20261018_01_outcome_checkpoint_horizon.py",
    "20261018_02_optional_insolvency_followup.py",
    "20261018_03_idea_record_history.py",
    "20261018_04_automation_job_records.py",
    "20260905_01_exact_usage_amounts.py",
    "20260905_02_exact_credit_reversals.py",
    "20260906_01_component_identity.py",
    "20261020_01_readiness_snapshot_provenance.py",
    "20261020_02_automation_job_update_sequence.py",
    "20261023_01_ai_execution_registry.py",
    "20261023_02_ai_input_disposition.py",
    "20261023_03_owner_http_operation.py",
    "20261023_04_insights_approval_consumption.py",
    "20261113_01_startup_readiness_foundations.py",
    "20261209_01_stichting_anbi_entity_track.py",
)


def _load_migration(filename):
    path = Path(__file__).parents[1] / "migrations" / "versions" / filename
    spec = spec_from_file_location(path.stem, path)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def test_reviewed_workspace_upgrade_chain_covers_the_current_alembic_head():
    reviewed = [_load_migration(filename) for filename in MIGRATIONS]
    assert reviewed[0].revision == MINIMUM_SUPPORTED_UPGRADE_REVISION
    actual_chain = list(reversed(list(_script_directory().iterate_revisions(
        get_head_revision(), reviewed[0].down_revision,
    ))))
    # The explicit upgrade/downgrade fixture must execute every revision, not
    # merely assert that Alembic can discover a newer head elsewhere.
    assert tuple(Path(revision.path).name for revision in actual_chain) == MIGRATIONS
    assert tuple(revision.revision for revision in actual_chain) == tuple(
        migration.revision for migration in reviewed
    )
    for previous, current in zip(reviewed, reviewed[1:]):
        assert current.down_revision == previous.revision
    assert reviewed[-1].revision == 'stichting_anbi_entity_track'


def test_sqlite_workspace_membership_baseline_upgrades_through_current_head():
    engine = sa.create_engine("sqlite://")
    metadata = sa.MetaData()
    sa.Table("user", metadata, sa.Column("id", sa.Integer, primary_key=True))
    sa.Table("workspace", metadata, sa.Column("id", sa.Integer, primary_key=True))
    sa.Table(
        "user_action",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer),
        sa.Column("action_type", sa.String(80)),
        sa.Column("approval_status", sa.String(30)),
        sa.Column("proposed_at", sa.DateTime),
        sa.Column("audit_trail", sa.JSON),
        sa.Column("phase_id", sa.String(80)),
        sa.Column("source", sa.String(40)),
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
        sa.Column("action_type", sa.String(80)),
        sa.Column("status", sa.String(40)),
        sa.Column("description", sa.String(255)),
        sa.Column("created_at", sa.DateTime),
    )
    sa.Table(
        "credit_account",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("balance", sa.Integer, nullable=False),
        sa.Column("monthly_cap", sa.Integer),
        sa.Column("monthly_spend", sa.Integer, nullable=False),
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
    sa.Table(
        "document_record",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
    )
    sa.Table(
        "venture_component_record",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("venture_id", sa.Integer),
        sa.Column("component_id", sa.String(80), nullable=False),
    )
    sa.Table(
        "mvp_founder_readiness_profile",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("created_at", sa.DateTime),
        sa.Column("updated_at", sa.DateTime),
    )

    with engine.begin() as connection:
        metadata.create_all(connection)
        # Exact-amount migrations deliberately require an offline SQLite
        # connection. Verify its default state; never toggle their guard.
        assert connection.exec_driver_sql('PRAGMA foreign_keys').scalar_one() == 0
        connection.exec_driver_sql('INSERT INTO user (id) VALUES (1)')
        connection.exec_driver_sql(
            'INSERT INTO credit_account (id, user_id, balance, monthly_cap, monthly_spend) '
            'VALUES (1, 1, 149, 500, 7)'
        )
        connection.exec_driver_sql(
            'INSERT INTO credit_ledger_entry (id, user_id, billed_credits, balance_after) '
            'VALUES (1, 1, -1, 149)'
        )
        connection.exec_driver_sql(
            "INSERT INTO mvp_founder_readiness_profile (id, created_at, updated_at) "
            "VALUES (1, '2026-10-01 00:00:00', '2026-10-02 00:00:00')"
        )
        operations = Operations(MigrationContext.configure(connection))
        migrations = []
        for filename in MIGRATIONS:
            migration = _load_migration(filename)
            migration.op = operations
            migration.upgrade()
            migrations.append(migration)

        inspector = sa.inspect(connection)
        assert migrations[-1].revision == get_head_revision() == "stichting_anbi_entity_track"
        assert connection.exec_driver_sql('PRAGMA foreign_key_check').all() == []
        assert connection.exec_driver_sql(
            'SELECT balance, monthly_cap, monthly_spend FROM credit_account WHERE id=1'
        ).one() == ('149', '500', '7')
        assert connection.exec_driver_sql(
            'SELECT billed_credits, balance_after, actual_cost_eur_exact, calculation_version, '
            'reversed_credits, reversal_calculation_version FROM credit_ledger_entry WHERE id=1'
        ).one() == ('-1', '149', None, 'legacy_whole_credit', '0', 'legacy_whole_credit')
        assert {'uq_component_default_scope', 'uq_component_venture_scope'}.issubset(
            index['name'] for index in inspector.get_indexes('venture_component_record')
        )
        assert {
            'source_assessment_fingerprint', 'observed_assessment_fingerprint', 'owner_modified_at',
        }.issubset(column['name'] for column in inspector.get_columns('mvp_founder_readiness_profile'))
        assert connection.exec_driver_sql(
            'SELECT owner_modified_at FROM mvp_founder_readiness_profile WHERE id=1'
        ).scalar_one() == '2026-10-02 00:00:00'
        assert "workspace_id" in {
            column["name"] for column in inspector.get_columns("user_action")
        }
        snapshot_columns = {
            column["name"] for column in inspector.get_columns("exit_snapshot_record")
        }
        assert {"request_key_hash", "request_fingerprint"}.issubset(snapshot_columns)
        assert "uq_exit_snapshot_owner_request_key" in {
            constraint["name"]
            for constraint in inspector.get_unique_constraints("exit_snapshot_record")
        }
        financial_columns = {
            column['name'] for column in inspector.get_columns('financial_record')
        }
        assert {
            'user_id', 'venture_id', 'record_kind', 'record_basis', 'amount',
            'currency', 'unit', 'period_start', 'period_end', 'source_label',
            'source_evidence_id', 'supersedes_record_id', 'created_at',
        }.issubset(financial_columns)
        assert next(
            column for column in inspector.get_columns('financial_record')
            if column['name'] == 'period_start'
        )['nullable'] is False
        financial_indexes = {
            index['name'] for index in inspector.get_indexes('financial_record')
        }
        assert {
            'ix_financial_record_owner_venture_created',
            'uq_financial_record_single_successor',
        }.issubset(financial_indexes)
        idea_columns = {
            column['name'] for column in inspector.get_columns('idea_record')
        }
        assert {
            'user_id', 'venture_id', 'version', 'snapshot', 'source_label',
            'source_version', 'created_at',
        }.issubset(idea_columns)
        assert 'ix_idea_record_owner_venture_created' in {
            index['name'] for index in inspector.get_indexes('idea_record')
        }
        idea_foreign_keys = inspector.get_foreign_keys('idea_record')
        assert any(
            fk['constrained_columns'] == ['venture_id']
            and fk['referred_table'] == 'venture_record'
            and fk['options'].get('ondelete') == 'RESTRICT'
            for fk in idea_foreign_keys
        )
        automation_columns = {
            column['name']
            for column in inspector.get_columns('automation_job_record')
        }
        assert {
            'user_id', 'action_id', 'event_sequence', 'event_type',
            'event_status', 'actor_label', 'source_label', 'occurred_at',
        }.issubset(automation_columns)
        assert 'ix_automation_job_owner_action_sequence' in {
            index['name']
            for index in inspector.get_indexes('automation_job_record')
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
            "commitment_confirmation",
            "owner_audit_event",
            "stripe_webhook_event",
            "opportunity_record",
            "opportunity_stage_record",
            "institutional_verification_request",
            "legacy_action_migration_map",
            "financial_record",
            "exit_snapshot_record",
            "venture_outcome_follow_up",
            "venture_outcome_follow_up_response",
            "bankruptcy_insolvency_record",
            "idea_record",
            "automation_job_record",
        }.issubset(inspector.get_table_names())
        response_columns = {
            column["name"]
            for column in inspector.get_columns("venture_outcome_follow_up_response")
        }
        assert {"insolvency_status", "insolvency_event_date"}.issubset(response_columns)
        assert {
            "ix_exit_snapshot_owner_venture_recorded",
        }.issubset(
            index["name"] for index in inspector.get_indexes("exit_snapshot_record")
        )
        assert {
            "uq_outcome_follow_up_snapshot_checkpoint",
            "ix_outcome_follow_up_due",
            "ix_outcome_follow_up_owner_status",
        }.issubset(
            {constraint["name"] for constraint in inspector.get_unique_constraints("venture_outcome_follow_up")}
            | {index["name"] for index in inspector.get_indexes("venture_outcome_follow_up")}
        )
        checkpoint_constraint = next(
            constraint
            for constraint in inspector.get_check_constraints("venture_outcome_follow_up")
            if constraint["name"] == "ck_outcome_follow_up_checkpoint"
        )
        assert "'2Y'" in checkpoint_constraint["sqltext"]
        assert "'7Y'" in checkpoint_constraint["sqltext"]
        assert {
            "uq_outcome_follow_up_response_follow_up",
            "ix_outcome_response_owner_created",
        }.issubset(
            {constraint["name"] for constraint in inspector.get_unique_constraints("venture_outcome_follow_up_response")}
            | {index["name"] for index in inspector.get_indexes("venture_outcome_follow_up_response")}
        )
        assert {
            "ix_bankruptcy_insolvency_owner_venture_event",
            "uq_bankruptcy_insolvency_single_successor",
        }.issubset(
            {index["name"] for index in inspector.get_indexes("bankruptcy_insolvency_record")}
        )
        migration_map_columns = {
            column['name']
            for column in inspector.get_columns('legacy_action_migration_map')
        }
        assert {
            'legacy_action_id',
            'canonical_action_id',
            'user_id',
            'legacy_fingerprint',
            'migrated_at',
        }.issubset(migration_map_columns)
        assert {
            'uq_legacy_action_migration_map_canonical_action_id',
        }.issubset(
            constraint['name']
            for constraint in inspector.get_unique_constraints(
                'legacy_action_migration_map'
            )
        )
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
            "markup_multiplier",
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
        assert inspector.get_columns("document_record")[-1]["name"] == "document_content"
        venture_columns = {
            column["name"]: column
            for column in inspector.get_columns("venture_record")
        }
        assert {"entity_track", "legal_form"}.issubset(venture_columns)
        assert venture_columns["entity_track"]["nullable"] is True
        assert venture_columns["legal_form"]["nullable"] is True

        for migration in reversed(migrations):
            migration.downgrade()
        inspector = sa.inspect(connection)
        assert connection.exec_driver_sql('PRAGMA foreign_key_check').all() == []
        assert connection.exec_driver_sql(
            'SELECT balance, monthly_cap, monthly_spend FROM credit_account WHERE id=1'
        ).one() == (149, 500, 7)
        assert connection.exec_driver_sql(
            'SELECT billed_credits, balance_after FROM credit_ledger_entry WHERE id=1'
        ).one() == (-1, 149)
        assert all(isinstance(column['type'], sa.Integer) for column in inspector.get_columns(
            'credit_account'
        ) if column['name'] in {'balance', 'monthly_cap', 'monthly_spend'})
        assert {
            'actual_cost_eur_exact', 'calculation_version', 'reversal_calculation_version',
        }.isdisjoint(column['name'] for column in inspector.get_columns('credit_ledger_entry'))
        assert {'uq_component_default_scope', 'uq_component_venture_scope'}.isdisjoint(
            index['name'] for index in inspector.get_indexes('venture_component_record')
        )
        assert {
            'source_assessment_fingerprint', 'observed_assessment_fingerprint', 'owner_modified_at',
        }.isdisjoint(column['name'] for column in inspector.get_columns('mvp_founder_readiness_profile'))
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
        assert "idea_record" not in inspector.get_table_names()
        assert "automation_job_record" not in inspector.get_table_names()
        assert {"entity_track", "legal_form"}.isdisjoint(
            column["name"] for column in inspector.get_columns("venture_record")
        )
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


def test_outcome_capture_idempotency_migration_round_trips_on_sqlite():
    engine = sa.create_engine("sqlite://")
    metadata = sa.MetaData()
    sa.Table("user", metadata, sa.Column("id", sa.Integer, primary_key=True))
    sa.Table(
        "exit_snapshot_record",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, nullable=False),
    )
    migration = _load_migration("20261017_06_outcome_capture_idempotency.py")

    with engine.begin() as connection:
        metadata.create_all(connection)
        migration.op = Operations(MigrationContext.configure(connection))
        migration.upgrade()
        inspector = sa.inspect(connection)
        assert {"request_key_hash", "request_fingerprint"}.issubset(
            column["name"] for column in inspector.get_columns("exit_snapshot_record")
        )
        assert "uq_exit_snapshot_owner_request_key" in {
            constraint["name"]
            for constraint in inspector.get_unique_constraints("exit_snapshot_record")
        }

        migration.downgrade()
        assert {"request_key_hash", "request_fingerprint"}.isdisjoint(
            column["name"] for column in sa.inspect(connection).get_columns("exit_snapshot_record")
        )


def test_prevented_harm_migration_round_trips_on_sqlite():
    engine = sa.create_engine("sqlite://")
    metadata = sa.MetaData()
    sa.Table("user", metadata, sa.Column("id", sa.Integer, primary_key=True))
    sa.Table("mvp_metric_hard_blocker_metric", metadata, sa.Column("id", sa.Integer, primary_key=True))
    sa.Table("mvp_user_action", metadata, sa.Column("id", sa.Integer, primary_key=True))
    migration = _load_migration("20261017_07_prevented_harm_records.py")

    with engine.begin() as connection:
        metadata.create_all(connection)
        migration.op = Operations(MigrationContext.configure(connection))
        migration.upgrade()
        inspector = sa.inspect(connection)
        assert "mvp_metric_prevented_harm_record" in inspector.get_table_names()
        assert "uq_prevented_harm_warning" in {
            constraint["name"]
            for constraint in inspector.get_unique_constraints("mvp_metric_prevented_harm_record")
        }
        migration.downgrade()
        assert "mvp_metric_prevented_harm_record" not in sa.inspect(connection).get_table_names()


def test_macro_dimension_assessment_migration_round_trips_on_sqlite():
    engine = sa.create_engine("sqlite://")
    metadata = sa.MetaData()
    sa.Table("founder_readiness_profile", metadata, sa.Column("id", sa.Integer, primary_key=True))
    migration = _load_migration("20261017_08_macro_dimension_assessments.py")

    with engine.begin() as connection:
        metadata.create_all(connection)
        migration.op = Operations(MigrationContext.configure(connection))
        migration.upgrade()
        columns = {column["name"] for column in sa.inspect(connection).get_columns("founder_readiness_profile")}
        assert "macro_dimension_assessments" in columns
        connection.exec_driver_sql(
            "INSERT INTO founder_readiness_profile (id, macro_dimension_assessments) VALUES (1, '{}')"
        )
        assert connection.exec_driver_sql(
            "SELECT macro_dimension_assessments FROM founder_readiness_profile WHERE id = 1"
        ).scalar_one() == "{}"
        migration.downgrade()
        assert "macro_dimension_assessments" not in {
            column["name"] for column in sa.inspect(connection).get_columns("founder_readiness_profile")
        }


def test_automation_job_migration_backfills_history_and_installs_append_only_triggers():
    engine = sa.create_engine("sqlite://")
    metadata = sa.MetaData()
    sa.Table("user", metadata, sa.Column("id", sa.Integer, primary_key=True))
    user_action = sa.Table(
        "user_action",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("action_type", sa.String(80), nullable=False),
        sa.Column("approval_status", sa.String(30), nullable=False),
        sa.Column("proposed_at", sa.DateTime),
        sa.Column("audit_trail", sa.JSON),
    )
    migration = _load_migration("20261018_04_automation_job_records.py")

    with engine.begin() as connection:
        metadata.create_all(connection)
        connection.execute(sa.text("INSERT INTO user (id) VALUES (1)"))
        connection.execute(user_action.insert().values(
            id=9,
            user_id=1,
            action_type="LEGACY_JOB",
            approval_status="EXECUTED",
            proposed_at=datetime(2026, 10, 1),
            audit_trail=[
                {
                    "event": "APPROVED",
                    "at": "2026-10-01T10:00:00",
                    "by": "user:77",
                    "data": {"private": "not copied"},
                },
                {
                    "event": "EXECUTED",
                    "at": "2026-10-01T10:01:00",
                    "by": "worker",
                    "data": {"private": "not copied"},
                },
            ],
        ))
        migration.op = Operations(MigrationContext.configure(connection))
        migration.upgrade()

        records = connection.execute(sa.text(
            "SELECT event_sequence, event_type, event_status, source_label, actor_label "
            "FROM automation_job_record WHERE action_id=9 ORDER BY event_sequence"
        )).mappings().all()
        assert [(row["event_sequence"], row["event_type"], row["event_status"]) for row in records] == [
            (1, "APPROVED", "APPROVED"),
            (2, "EXECUTED", "EXECUTED"),
            (3, "MIGRATED_BASELINE", "EXECUTED"),
        ]
        assert all(row["source_label"] == "LEGACY_AUDIT_BACKFILL" for row in records[:2])
        assert records[0]["actor_label"] == "user"
        assert records[2]["source_label"] == "MIGRATION_BASELINE"

        connection.execute(user_action.update().where(user_action.c.id == 9).values(
            approval_status="OUTCOME_RECORDED",
            audit_trail=[
                {
                    "event": "APPROVED",
                    "at": "2026-10-01T10:00:00",
                    "by": "user",
                    "data": {"private": "not copied"},
                },
                {
                    "event": "EXECUTED",
                    "at": "2026-10-01T10:01:00",
                    "by": "worker",
                    "data": {"private": "not copied"},
                },
                {
                    "event": "OUTCOME_RECORDED",
                    "at": "2026-10-01T10:02:00",
                    "by": "user",
                    "data": {"private": "not copied"},
                },
            ],
        ))
        assert connection.execute(sa.text(
            "SELECT event_sequence FROM automation_job_record "
            "WHERE action_id=9 ORDER BY event_sequence DESC LIMIT 1"
        )).scalar_one() == 4
        connection.execute(user_action.update().where(user_action.c.id == 9).values(
            audit_trail=[{
                "event": "APPROVED",
                "at": "2026-10-01T10:00:00",
                "by": "deleted_user",
                "data": {"private": None},
            }],
        ))
        assert connection.execute(sa.text(
            "SELECT COUNT(*) FROM automation_job_record WHERE action_id=9"
        )).scalar_one() == 4
        with pytest.raises(RuntimeError, match="lifecycle records"):
            migration.downgrade()

        connection.execute(sa.text("DELETE FROM automation_job_record WHERE action_id=9"))
        migration.downgrade()
        assert "automation_job_record" not in sa.inspect(connection).get_table_names()
