"""Prove legacy-action reconciliation on a schema isolated in disposable PG."""
from datetime import datetime
import importlib.util
from pathlib import Path
import re
from types import SimpleNamespace
from uuid import uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from flask import Flask
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from src.models.assessment import User, db
from src.models.legacy_action_migration import LegacyActionMigrationMap
from src.models.mvp_infrastructure import UserAction as LegacyUserAction
from src.models.mvp_logic import ActionOutcome, ActionPermissionPolicy
from src.models.user_action import UserAction as CanonicalUserAction
from src.models.vos_records import AutomationJobRecord
from src.services.legacy_action_migration import backfill_legacy_actions
from src.services.user_action_service import UserActionService
from tests.postgres_runtime import require_disposable_postgres_runtime_url


def _sqlstate(error):
    """Keep exact server-state assertions across psycopg 3 and psycopg2."""
    return getattr(error, "sqlstate", None) or getattr(error, "pgcode", None)


@pytest.mark.parametrize("attributes,expected", [
    ({"sqlstate": "55000"}, "55000"),
    ({"pgcode": "23502"}, "23502"),
    ({"sqlstate": None, "pgcode": "55000"}, "55000"),
    ({"sqlstate": "23502", "pgcode": "55000"}, "23502"),
    ({}, None),
])
def test_sqlstate_extraction_does_not_invent_or_weaken_server_codes(attributes, expected):
    assert _sqlstate(SimpleNamespace(**attributes)) == expected


@pytest.fixture
def postgres_action_app():
    database_url = require_disposable_postgres_runtime_url()
    root_engine = create_engine(database_url)
    schema = f"legacy_action_{uuid4().hex}"
    quoted_schema = root_engine.dialect.identifier_preparer.quote(schema)
    with root_engine.begin() as connection:
        assert connection.dialect.name == "postgresql"
        connection.execute(text(f"CREATE SCHEMA {quoted_schema}"))

    app = Flask(f"postgres-legacy-action-{uuid4().hex}")
    app.config.update(
        SQLALCHEMY_DATABASE_URI=database_url,
        SQLALCHEMY_ENGINE_OPTIONS={
            "connect_args": {"options": f"-csearch_path={schema}"},
        },
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SECRET_KEY="postgres-legacy-action-test-secret",
        TESTING=True,
    )
    db.init_app(app)
    try:
        with app.app_context():
            assert db.engine.dialect.name == "postgresql"
            db.create_all()
        yield app
    finally:
        with app.app_context():
            db.session.remove()
            db.engine.dispose()
        with root_engine.begin() as connection:
            connection.execute(text(f"DROP SCHEMA {quoted_schema} CASCADE"))
        root_engine.dispose()


def _legacy_action(user_id, *, status):
    action = LegacyUserAction(
        user_id=user_id,
        action_type="mentor_outreach",
        title="Historical mentor draft",
        description="A reviewed draft only; no sending.",
        status=status,
    )
    action.set_proposed_content({"message": "synthetic draft"})
    action.append_audit("proposed", actor_user_id=user_id)
    return action


def test_postgres_create_all_sequences_appended_events_and_preserves_erasure_guards(
    postgres_action_app,
):
    """Exercise the actual metadata-installed trigger, including later UPDATEs."""
    with postgres_action_app.app_context():
        suffix = uuid4().hex
        owner = User(
            username=f"lifecycle-pg-owner-{suffix}",
            email=f"lifecycle-pg-owner-{suffix}@example.test",
            password_hash="hashed",
        )
        db.session.add(owner)
        db.session.flush()
        action = CanonicalUserAction(
            user_id=owner.id,
            action_type="DRAFT_ONLY_WORK",
            approval_status="PROPOSED",
            action_data={},
            audit_trail=[],
            proposed_at=datetime.utcnow(),
        )
        db.session.add(action)
        db.session.commit()
        action_id, owner_id = action.id, owner.id

        for status in ("APPROVED", "EXECUTING"):
            action.audit_trail = [*action.audit_trail, {
                "event": status,
                "at": datetime.utcnow().isoformat(),
                "by": "user",
            }]
            action.approval_status = status
            db.session.commit()
        # Privacy redaction can shorten the source trail; durable history must
        # keep its own monotonically increasing sequence for the next append.
        action.audit_trail = []
        db.session.commit()
        action.audit_trail = [{
            "event": "CANCELLED",
            "at": datetime.utcnow().isoformat(),
            "by": "user",
        }]
        action.approval_status = "CANCELLED"
        db.session.commit()
        records = AutomationJobRecord.query.filter_by(action_id=action_id).order_by(
            AutomationJobRecord.event_sequence
        ).all()
        assert [(row.event_sequence, row.event_type) for row in records] == [
            (1, "CREATED"), (2, "APPROVED"), (3, "EXECUTING"), (4, "CANCELLED"),
        ]
        for statement in (
            "UPDATE automation_job_record SET event_type = 'TAMPERED' WHERE action_id = :action_id",
            "DELETE FROM automation_job_record WHERE action_id = :action_id",
            "TRUNCATE automation_job_record",
        ):
            with pytest.raises(DBAPIError) as denied:
                db.session.execute(text(statement), {"action_id": action_id})
            assert _sqlstate(denied.value.orig) == "55000"
            db.session.rollback()
        db.session.execute(text(
            "SELECT set_config('app.automation_job_erasure_user_id', :owner, true)"
        ), {"owner": str(owner_id + 1)})
        with pytest.raises(DBAPIError) as denied:
            db.session.execute(text(
                "DELETE FROM user_action WHERE id = :action_id"
            ), {"action_id": action_id})
        assert _sqlstate(denied.value.orig) == "55000"
        db.session.rollback()
        assert AutomationJobRecord.query.filter_by(action_id=action_id).count() == 4
        db.session.execute(text(
            "SELECT set_config('app.automation_job_erasure_user_id', :owner, true)"
        ), {"owner": str(owner_id)})
        db.session.execute(text(
            "DELETE FROM user_action WHERE id = :action_id"
        ), {"action_id": action_id})
        db.session.commit()
        assert AutomationJobRecord.query.filter_by(action_id=action_id).count() == 0


def test_postgres_forward_repair_preserves_history_on_a_broken_stamped_database(
    postgres_action_app,
):
    with postgres_action_app.app_context():
        suffix = uuid4().hex
        owner = User(
            username=f"lifecycle-repair-{suffix}",
            email=f"lifecycle-repair-{suffix}@example.test",
            password_hash="hashed",
        )
        db.session.add(owner)
        db.session.flush()
        action = CanonicalUserAction(
            user_id=owner.id, action_type="DRAFT_ONLY_WORK",
            approval_status="PROPOSED", action_data={}, audit_trail=[],
            proposed_at=datetime.utcnow(),
        )
        db.session.add(action)
        db.session.commit()
        action_id = action.id
        original = AutomationJobRecord.query.filter_by(action_id=action_id).one()
        original_identity = (original.id, original.event_sequence, original.created_at)
        function = db.session.execute(text(
            "SELECT pg_get_functiondef('capture_automation_job_lifecycle()'::regprocedure)"
        )).scalar_one()
        broken, replacements = re.subn(
            r"SELECT COALESCE\(MAX\(event_sequence\), 0\) \+ 1 INTO next_sequence\s+"
            r"FROM automation_job_record WHERE action_id = NEW.id;",
            "next_sequence := NULL;", function,
        )
        assert replacements == 1
        db.session.execute(text(broken))
        db.session.commit()
        action.audit_trail = [{
            "event": "APPROVED", "at": datetime.utcnow().isoformat(), "by": "user",
        }]
        with pytest.raises(DBAPIError) as failed:
            db.session.commit()
        assert _sqlstate(failed.value.orig) == "23502"
        db.session.rollback()

        source = Path(__file__).resolve().parents[1] / "migrations/versions/20261020_02_automation_job_update_sequence.py"
        spec = importlib.util.spec_from_file_location("lifecycle_repair_" + suffix, source)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        migration.op = Operations(MigrationContext.configure(db.session.connection()))
        migration.upgrade()
        db.session.commit()
        original = AutomationJobRecord.query.filter_by(action_id=action_id).one()
        assert (original.id, original.event_sequence, original.created_at) == original_identity
        action = db.session.get(CanonicalUserAction, action_id)
        action.audit_trail = [{
            "event": "APPROVED", "at": datetime.utcnow().isoformat(), "by": "user",
        }]
        action.approval_status = "APPROVED"
        db.session.commit()
        records = AutomationJobRecord.query.filter_by(action_id=action_id).order_by(
            AutomationJobRecord.event_sequence
        ).all()
        assert [(row.event_sequence, row.event_type) for row in records] == [
            (1, "CREATED"), (2, "APPROVED"),
        ]
        with pytest.raises(DBAPIError) as denied:
            db.session.execute(text("DELETE FROM automation_job_record WHERE action_id = :id"), {"id": action_id})
        assert _sqlstate(denied.value.orig) == "55000"
        db.session.rollback()


def test_postgres_backfill_is_dry_run_idempotent_and_preserves_policy_history(
    postgres_action_app,
):
    with postgres_action_app.app_context():
        suffix = uuid4().hex
        owner = User(
            username=f"legacy-pg-owner-{suffix}",
            email=f"legacy-pg-owner-{suffix}@example.test",
            password_hash="hashed",
        )
        other = User(
            username=f"legacy-pg-other-{suffix}",
            email=f"legacy-pg-other-{suffix}@example.test",
            password_hash="hashed",
        )
        db.session.add_all([owner, other])
        db.session.flush()
        owner_action = _legacy_action(owner.id, status="approved")
        other_action = _legacy_action(other.id, status="completed")
        db.session.add_all([owner_action, other_action])
        db.session.flush()

        outcome = ActionOutcome(
            action_id=other_action.id,
            user_id=other.id,
            outcome_status="customer_contacted",
            outcome_summary="Synthetic contact was recorded.",
        )
        policy = ActionPermissionPolicy(
            action_id=owner_action.id,
            user_id=owner.id,
            permission_scope="send",
            execution_mode="manual",
            requires_external_effect=True,
            requires_explicit_approval=True,
            allowed_operations_json='["review", "send"]',
        )
        db.session.add_all([outcome, policy])
        db.session.commit()

        dry_run = backfill_legacy_actions(limit=10)
        assert dry_run == {
            "scanned": 2,
            "eligible": 2,
            "migrated": 0,
            "errors": [],
        }
        assert CanonicalUserAction.query.count() == 0
        assert LegacyActionMigrationMap.query.count() == 0

        applied = backfill_legacy_actions(apply=True, limit=10)
        assert applied == {
            "scanned": 2,
            "eligible": 2,
            "migrated": 2,
            "errors": [],
        }
        db.session.expire_all()

        owner_canonical = CanonicalUserAction.query.filter_by(
            user_id=owner.id
        ).one()
        owner_snapshot = owner_canonical.action_data["legacy_mvp_action"]
        assert owner_canonical.approval_status == "APPROVED"
        assert owner_snapshot["legacy_id"] == owner_action.id
        assert owner_snapshot["permission_policies"][0][
            "legacy_permission_policy_id"
        ] == policy.id
        assert owner_snapshot["permission_policies"][0]["record_type"] == (
            "historical_source_snapshot_not_active_authorization"
        )
        # Legacy approval is provenance, not an execution queue grant. The
        # canonical worker must refuse to claim it until the canonical queue
        # path explicitly records queued_at after current review/safety checks.
        assert owner_canonical.queued_at is None
        assert UserActionService().claim_for_worker(
            owner_canonical.id,
            attempt=1,
            idempotency_key=f"legacy-backfill-{suffix}",
            claim_token=f"legacy-backfill-claim-{suffix}",
        ) is None
        db.session.expire_all()
        owner_canonical = CanonicalUserAction.query.filter_by(
            user_id=owner.id
        ).one()
        assert owner_canonical.approval_status == "APPROVED"
        assert owner_canonical.queued_at is None

        other_canonical = CanonicalUserAction.query.filter_by(
            user_id=other.id
        ).one()
        migrated_outcomes = other_canonical.to_dict()["outcome_data"][
            "legacy_mvp_outcomes"
        ]
        assert other_canonical.action_data["legacy_mvp_action"]["legacy_id"] == (
            other_action.id
        )
        assert migrated_outcomes[0]["legacy_outcome_id"] == outcome.id
        assert migrated_outcomes[0]["outcome_summary"] == (
            "Synthetic contact was recorded."
        )

        rerun = backfill_legacy_actions(apply=True, limit=10)
        assert rerun == {
            "scanned": 0,
            "eligible": 0,
            "migrated": 0,
            "errors": [],
        }
        assert CanonicalUserAction.query.count() == 2
        assert LegacyActionMigrationMap.query.count() == 2
        # Reconciliation copies evidence; it never erases or authorizes the source.
        assert LegacyUserAction.query.count() == 2
        assert ActionOutcome.query.count() == 1
        assert ActionPermissionPolicy.query.count() == 1
