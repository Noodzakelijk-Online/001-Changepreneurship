from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from inspect import unwrap
from threading import Event, local
from time import monotonic, sleep
from types import SimpleNamespace
from uuid import uuid4

import pytest
from flask import Flask
from sqlalchemy import delete, select, text

from src.models import assessment as assessment_models
from src.models.assessment import (
    Assessment,
    AssessmentResponse,
    EntrepreneurProfile,
    User,
    db,
    lock_user_rows_for_update,
)
from src.models.user_action import UserAction
from src.models.workspace import (
    Workspace,
    WorkspaceAuditEvent,
    WorkspaceInvitation,
    WorkspaceMembership,
)
from src.routes import assessment as assessment_routes
from src.routes import data_import as data_import_routes
from src.routes import workspaces as workspace_routes
from src.services.data_privacy_service import DataPrivacyService
from src.services.insights_report_service import InsightsReportService
from tests.postgres_runtime import require_disposable_postgres_runtime_url


@pytest.fixture
def postgres_core_app():
    database_url = require_disposable_postgres_runtime_url()

    app = Flask(f"postgres-core-state-{uuid4().hex}")
    app.config.update(
        SQLALCHEMY_DATABASE_URI=database_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SECRET_KEY="postgres-core-state-test-secret",
        TESTING=True,
    )
    db.init_app(app)
    tracked_user_ids = []
    with app.app_context():
        assert db.engine.dialect.name == "postgresql"

    yield app, tracked_user_ids

    with app.app_context():
        db.session.remove()
        user_ids = sorted(set(tracked_user_ids))
        if user_ids:
            with db.engine.begin() as connection:
                workspace_ids = list(connection.scalars(
                    select(Workspace.id).where(Workspace.owner_id.in_(user_ids))
                ))
                membership_workspace_ids = list(connection.scalars(
                    select(WorkspaceMembership.workspace_id).where(
                        WorkspaceMembership.user_id.in_(user_ids)
                    )
                ))
                workspace_ids = sorted(
                    set(workspace_ids) | set(membership_workspace_ids)
                )

                action_filter = UserAction.user_id.in_(user_ids)
                if workspace_ids:
                    action_filter = (
                        action_filter
                        | UserAction.workspace_id.in_(workspace_ids)
                    )
                connection.execute(
                    delete(UserAction.__table__).where(action_filter)
                )
                connection.execute(
                    delete(WorkspaceAuditEvent.__table__).where(
                        (WorkspaceAuditEvent.actor_user_id.in_(user_ids))
                        | (WorkspaceAuditEvent.subject_user_id.in_(user_ids))
                        | (
                            WorkspaceAuditEvent.workspace_id.in_(workspace_ids)
                            if workspace_ids
                            else False
                        )
                    )
                )
                connection.execute(
                    delete(WorkspaceInvitation.__table__).where(
                        (WorkspaceInvitation.invited_by_user_id.in_(user_ids))
                        | (WorkspaceInvitation.accepted_by_user_id.in_(user_ids))
                        | (
                            WorkspaceInvitation.workspace_id.in_(workspace_ids)
                            if workspace_ids
                            else False
                        )
                    )
                )
                membership_filter = WorkspaceMembership.user_id.in_(user_ids)
                if workspace_ids:
                    membership_filter = (
                        membership_filter
                        | WorkspaceMembership.workspace_id.in_(workspace_ids)
                    )
                connection.execute(
                    delete(WorkspaceMembership.__table__).where(
                        membership_filter
                    )
                )
                if workspace_ids:
                    connection.execute(
                        delete(Workspace.__table__).where(
                            Workspace.id.in_(workspace_ids)
                        )
                    )

                assessment_ids = list(connection.scalars(
                    select(Assessment.id).where(
                        Assessment.user_id.in_(user_ids)
                    )
                ))
                if assessment_ids:
                    connection.execute(
                        delete(AssessmentResponse.__table__).where(
                            AssessmentResponse.assessment_id.in_(assessment_ids)
                        )
                    )
                connection.execute(
                    delete(Assessment.__table__).where(
                        Assessment.user_id.in_(user_ids)
                    )
                )
                connection.execute(
                    delete(EntrepreneurProfile.__table__).where(
                        EntrepreneurProfile.user_id.in_(user_ids)
                    )
                )
                connection.execute(
                    text(
                        "SELECT set_config("
                        "'app.data_consent_erasure_user_id', :user_id, true)"
                    ),
                    {"user_id": str(user_ids[0])},
                )
                connection.execute(
                    delete(User.__table__).where(User.id.in_(user_ids))
                )
        db.engine.dispose()


def _set_application_name(application_name):
    db.session.execute(
        text(
            "SELECT set_config("
            "'application_name', :application_name, true)"
        ),
        {"application_name": application_name},
    )


def _assert_database_lock_wait(app, application_name):
    deadline = monotonic() + 10
    with app.app_context():
        try:
            while monotonic() < deadline:
                waiting = db.session.execute(
                    text(
                        """
                        SELECT EXISTS (
                            SELECT 1
                            FROM pg_catalog.pg_locks AS lock
                            JOIN pg_catalog.pg_stat_activity AS activity
                              ON activity.pid = lock.pid
                            WHERE activity.datname = current_database()
                              AND activity.application_name = :application_name
                              AND lock.granted = false
                              AND activity.wait_event_type = 'Lock'
                        )
                        """
                    ),
                    {"application_name": application_name},
                ).scalar_one()
                db.session.rollback()
                if waiting:
                    return
                sleep(0.02)
        finally:
            db.session.remove()
    pytest.fail(
        f"PostgreSQL did not expose a lock waiter for {application_name}"
    )


def _response_status(result):
    if isinstance(result, tuple):
        return result[1]
    return result.status_code


def test_postgres_assessment_update_locks_user_before_assessment(
    postgres_core_app,
    monkeypatch,
):
    app, tracked_user_ids = postgres_core_app
    suffix = uuid4().hex
    with app.app_context():
        user = User(
            username=f"assessment-lock-{suffix}",
            email=f"assessment-lock-{suffix}@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        assessment = Assessment(
            user_id=user.id,
            phase_id="self_discovery",
            phase_name="Self Discovery",
        )
        db.session.add(assessment)
        db.session.commit()
        user_id = user.id
        assessment_id = assessment.id
        tracked_user_ids.append(user_id)

    monkeypatch.setattr(
        assessment_routes,
        "verify_session_token",
        lambda: (SimpleNamespace(id=user_id), None, None, 200),
    )

    def persist_without_bridge(_user_id, _assessment):
        db.session.commit()
        return {"status": "not_run"}

    monkeypatch.setattr(
        assessment_routes,
        "_persist_assessment_with_bridge",
        persist_without_bridge,
    )
    user_locked = Event()
    allow_assessment_lock = Event()
    writer_application_name = f"p116-assessment-writer-{uuid4().hex}"

    def erase_assessment_shape():
        with app.app_context():
            try:
                lock_user_rows_for_update({user_id})
                user_locked.set()
                assert allow_assessment_lock.wait(timeout=10)
                row = db.session.scalar(
                    select(Assessment)
                    .where(Assessment.id == assessment_id)
                    .with_for_update()
                )
                db.session.delete(row)
                db.session.commit()
            finally:
                db.session.remove()

    def update_assessment():
        with app.test_request_context(
            f"/api/assessments/{assessment_id}/progress",
            method="PUT",
            json={"progress_percentage": 42},
        ):
            try:
                _set_application_name(writer_application_name)
                return unwrap(assessment_routes.update_progress)(
                    assessment_id
                )
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=2) as executor:
        erasing = executor.submit(erase_assessment_shape)
        assert user_locked.wait(timeout=10)
        writing = executor.submit(update_assessment)
        try:
            _assert_database_lock_wait(app, writer_application_name)
        finally:
            allow_assessment_lock.set()
        erasing.result(timeout=20)
        assert _response_status(writing.result(timeout=20)) == 404

    with app.app_context():
        assert db.session.get(Assessment, assessment_id) is None


def test_postgres_workspace_mutation_locks_user_before_membership(
    postgres_core_app,
    monkeypatch,
):
    app, tracked_user_ids = postgres_core_app
    suffix = uuid4().hex
    with app.app_context():
        actor = User(
            username=f"workspace-actor-{suffix}",
            email=f"workspace-actor-{suffix}@example.test",
            password_hash="hashed",
        )
        target = User(
            username=f"workspace-target-{suffix}",
            email=f"workspace-target-{suffix}@example.test",
            password_hash="hashed",
        )
        db.session.add_all((actor, target))
        db.session.flush()
        workspace = Workspace(name="Core state workspace", owner_id=actor.id)
        db.session.add(workspace)
        db.session.flush()
        db.session.add(WorkspaceMembership(
            workspace_id=workspace.id,
            user_id=actor.id,
            role="owner",
        ))
        target_membership = WorkspaceMembership(
            workspace_id=workspace.id,
            user_id=target.id,
            role="member",
        )
        db.session.add(target_membership)
        db.session.commit()
        actor_id = actor.id
        target_id = target.id
        workspace_id = workspace.id
        membership_id = target_membership.id
        tracked_user_ids.extend((actor_id, target_id))

    monkeypatch.setattr(
        workspace_routes,
        "_current_user",
        lambda: (SimpleNamespace(id=actor_id), None),
    )
    user_locked = Event()
    allow_membership_lock = Event()
    writer_application_name = f"p116-workspace-writer-{uuid4().hex}"

    def erase_membership_shape():
        with app.app_context():
            try:
                lock_user_rows_for_update({target_id})
                user_locked.set()
                assert allow_membership_lock.wait(timeout=10)
                membership = db.session.scalar(
                    select(WorkspaceMembership)
                    .where(WorkspaceMembership.id == membership_id)
                    .with_for_update()
                )
                membership.revoked_at = datetime.utcnow()
                db.session.commit()
            finally:
                db.session.remove()

    def mutate_membership():
        with app.test_request_context(
            f"/api/v1/workspaces/{workspace_id}/members/{membership_id}",
            method="PATCH",
            json={"role": "reviewer"},
        ):
            try:
                _set_application_name(writer_application_name)
                return unwrap(workspace_routes.update_member)(
                    workspace_id,
                    membership_id,
                )
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=2) as executor:
        erasing = executor.submit(erase_membership_shape)
        assert user_locked.wait(timeout=10)
        writing = executor.submit(mutate_membership)
        try:
            _assert_database_lock_wait(app, writer_application_name)
        finally:
            allow_membership_lock.set()
        erasing.result(timeout=20)
        assert _response_status(writing.result(timeout=20)) == 404

    with app.app_context():
        membership = db.session.get(WorkspaceMembership, membership_id)
        assert membership.role == "member"
        assert membership.revoked_at is not None


def test_postgres_privacy_redaction_preserves_concurrent_review_append(
    postgres_core_app,
    monkeypatch,
):
    app, tracked_user_ids = postgres_core_app
    suffix = uuid4().hex
    with app.app_context():
        deleted_reviewer = User(
            username=f"deleted-reviewer-{suffix}",
            email=f"deleted-reviewer-{suffix}@example.test",
            password_hash="hashed",
        )
        action_owner = User(
            username=f"action-owner-{suffix}",
            email=f"action-owner-{suffix}@example.test",
            password_hash="hashed",
        )
        active_reviewer = User(
            username=f"active-reviewer-{suffix}",
            email=f"active-reviewer-{suffix}@example.test",
            password_hash="hashed",
        )
        db.session.add_all((
            deleted_reviewer,
            action_owner,
            active_reviewer,
        ))
        db.session.flush()
        workspace = Workspace(
            name="Concurrent review workspace",
            owner_id=action_owner.id,
        )
        db.session.add(workspace)
        db.session.flush()
        db.session.add_all((
            WorkspaceMembership(
                workspace_id=workspace.id,
                user_id=action_owner.id,
                role="owner",
            ),
            WorkspaceMembership(
                workspace_id=workspace.id,
                user_id=deleted_reviewer.id,
                role="reviewer",
            ),
            WorkspaceMembership(
                workspace_id=workspace.id,
                user_id=active_reviewer.id,
                role="reviewer",
            ),
        ))
        action = UserAction(
            user_id=action_owner.id,
            workspace_id=workspace.id,
            action_type="SEND_MESSAGE",
            audit_trail=[{
                "event": "APPROVED",
                "at": "2026-07-29T00:00:00",
                "by": f"user:{deleted_reviewer.id}",
                "data": {
                    "review_decision": "approve",
                    "reviewer_user_id": deleted_reviewer.id,
                },
            }],
        )
        db.session.add(action)
        db.session.flush()
        db.session.add(WorkspaceAuditEvent(
            workspace_id=workspace.id,
            event_type="review.approved",
            actor_user_id=deleted_reviewer.id,
            subject_user_id=action_owner.id,
            payload={"action_id": action.id},
        ))
        db.session.commit()
        deleted_reviewer_id = deleted_reviewer.id
        owner_id = action_owner.id
        active_reviewer_id = active_reviewer.id
        workspace_id = workspace.id
        action_id = action.id
        tracked_user_ids.extend((
            deleted_reviewer_id,
            owner_id,
            active_reviewer_id,
        ))

    monkeypatch.setattr(
        InsightsReportService,
        "invalidate_cache",
        lambda _service, _user_id: True,
    )
    action_locked = Event()
    allow_append_commit = Event()
    deletion_started = Event()
    deletion_application_name = f"p116-review-erasure-{uuid4().hex}"

    def append_review():
        with app.app_context():
            try:
                lock_user_rows_for_update({
                    owner_id,
                    active_reviewer_id,
                })
                db.session.scalar(
                    select(WorkspaceMembership)
                    .where(
                        WorkspaceMembership.workspace_id == workspace_id,
                        WorkspaceMembership.user_id == active_reviewer_id,
                    )
                    .with_for_update()
                )
                row = db.session.scalar(
                    select(UserAction)
                    .where(UserAction.id == action_id)
                    .with_for_update()
                )
                trail = list(row.audit_trail or [])
                trail.append({
                    "event": "CANCELLED",
                    "at": "2026-07-29T00:01:00",
                    "by": f"user:{active_reviewer_id}",
                    "data": {
                        "review_decision": "reject",
                        "reviewer_user_id": active_reviewer_id,
                    },
                })
                row.audit_trail = trail
                action_locked.set()
                assert allow_append_commit.wait(timeout=10)
                db.session.commit()
            finally:
                db.session.remove()

    def delete_reviewer():
        with app.app_context():
            try:
                _set_application_name(deletion_application_name)
                deletion_started.set()
                return DataPrivacyService()._execute_deletion(
                    deleted_reviewer_id
                )
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=2) as executor:
        appending = executor.submit(append_review)
        assert action_locked.wait(timeout=10)
        deleting = executor.submit(delete_reviewer)
        assert deletion_started.wait(timeout=10)
        try:
            _assert_database_lock_wait(app, deletion_application_name)
        finally:
            allow_append_commit.set()
        appending.result(timeout=20)
        receipt = deleting.result(timeout=30)

    assert receipt["is_complete"] is True
    assert receipt["counts"]["user_action_audit_trails_redacted"] == 1
    with app.app_context():
        action = db.session.get(UserAction, action_id)
        assert len(action.audit_trail) == 2
        assert action.audit_trail[0]["by"] == "deleted_user"
        assert action.audit_trail[0]["data"]["reviewer_user_id"] is None
        assert action.audit_trail[1]["by"] == f"user:{active_reviewer_id}"
        assert (
            action.audit_trail[1]["data"]["reviewer_user_id"]
            == active_reviewer_id
        )


def test_postgres_profile_creation_serializes_assessment_and_resume_paths(
    postgres_core_app,
    monkeypatch,
):
    app, tracked_user_ids = postgres_core_app
    suffix = uuid4().hex
    with app.app_context():
        user = User(
            username=f"profile-race-{suffix}",
            email=f"profile-race-{suffix}@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.commit()
        user_id = user.id
        tracked_user_ids.append(user_id)

    monkeypatch.setattr(
        assessment_routes,
        "verify_session_token",
        lambda: (SimpleNamespace(id=user_id), None, None, 200),
    )
    thread_state = local()
    assessment_user_locked = Event()
    allow_assessment_create = Event()
    original_lock_users = assessment_models.lock_user_rows_for_update

    def pause_first_assessment_lock(user_ids, *, session=None):
        rows = original_lock_users(user_ids, session=session)
        if getattr(thread_state, "pause_after_lock", False):
            thread_state.pause_after_lock = False
            assessment_user_locked.set()
            assert allow_assessment_create.wait(timeout=10)
        return rows

    monkeypatch.setattr(
        assessment_models,
        "lock_user_rows_for_update",
        pause_first_assessment_lock,
    )
    import_application_name = f"p116-profile-import-{uuid4().hex}"

    def update_assessment_profile():
        with app.test_request_context(
            "/api/assessments/profile/update",
            method="PUT",
            json={"entrepreneur_archetype": "Evidence-led builder"},
        ):
            try:
                thread_state.pause_after_lock = True
                return unwrap(assessment_routes.update_profile)()
            finally:
                db.session.remove()

    def update_resume_profile():
        with app.app_context():
            try:
                _set_application_name(import_application_name)
                profile = data_import_routes._get_or_create_profile(user_id)
                profile.set_json_field(
                    "resume_data",
                    {"source": "concurrent resume import"},
                )
                db.session.commit()
                return profile.id
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=2) as executor:
        assessment_update = executor.submit(update_assessment_profile)
        assert assessment_user_locked.wait(timeout=10)
        resume_update = executor.submit(update_resume_profile)
        try:
            _assert_database_lock_wait(app, import_application_name)
        finally:
            allow_assessment_create.set()
        assert _response_status(assessment_update.result(timeout=20)) == 200
        profile_id = resume_update.result(timeout=20)

    with app.app_context():
        profiles = EntrepreneurProfile.query.filter_by(
            user_id=user_id
        ).all()
        assert len(profiles) == 1
        assert profiles[0].id == profile_id
        assert profiles[0].entrepreneur_archetype == "Evidence-led builder"
        assert profiles[0].get_json_field("resume_data") == {
            "source": "concurrent resume import",
        }
