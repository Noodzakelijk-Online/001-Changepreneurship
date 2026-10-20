"""Prove legacy-action reconciliation on a schema isolated in disposable PG."""
from uuid import uuid4

import pytest
from flask import Flask
from sqlalchemy import create_engine, text

from src.models.assessment import User, db
from src.models.legacy_action_migration import LegacyActionMigrationMap
from src.models.mvp_infrastructure import UserAction as LegacyUserAction
from src.models.mvp_logic import ActionOutcome, ActionPermissionPolicy
from src.models.user_action import UserAction as CanonicalUserAction
from src.services.legacy_action_migration import backfill_legacy_actions
from src.services.user_action_service import UserActionService
from tests.postgres_runtime import require_disposable_postgres_runtime_url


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
