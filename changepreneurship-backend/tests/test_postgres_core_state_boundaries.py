from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from inspect import unwrap
from threading import Event, local
from time import monotonic, sleep
from types import SimpleNamespace
from uuid import uuid4

import pytest
from flask import Flask
from sqlalchemy import delete, event, select, text
from werkzeug.security import check_password_hash, generate_password_hash

from src.models.account_erasure_receipt import AccountErasureReceipt
from src.models import assessment as assessment_models
from src.models.assessment import (
    Assessment,
    AssessmentResponse,
    EntrepreneurProfile,
    User,
    UserSession,
    db,
    lock_user_rows_for_update,
)
from src.models.founder_profile import FounderReadinessProfile
from src.models.notification import Notification, NotificationReminder
from src.models.user_action import UserAction
from src.models.workspace import (
    Workspace,
    WorkspaceAuditEvent,
    WorkspaceInvitation,
    WorkspaceMembership,
)
from src.routes import assessment as assessment_routes
from src.routes import account as account_routes
from src.routes import data_import as data_import_routes
from src.routes import workspaces as workspace_routes
from src.services.auth_service import AuthService
from src.services.data_privacy_service import DataPrivacyService
from src.services.insights_report_service import InsightsReportService
from src.services.notification_reminder_worker import NotificationReminderWorker
from src.services.user_action_service import UserActionService
from tests.postgres_runtime import require_disposable_postgres_runtime_url


@pytest.fixture
def postgres_core_app():
    database_url = require_disposable_postgres_runtime_url()

    app = Flask(f"postgres-core-state-{uuid4().hex}")
    app.config.update(
        SQLALCHEMY_DATABASE_URI=database_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SECRET_KEY="postgres-core-state-test-secret",
        INVITATION_LOOKUP_KEY="postgres-core-state-invitation-test-key",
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
                action_owners = list(connection.scalars(
                    select(UserAction.user_id).where(action_filter).distinct()
                ))
                for action_owner in action_owners:
                    connection.execute(
                        text(
                            "SELECT set_config("
                            "'app.automation_job_erasure_user_id', :user_id, true)"
                        ),
                        {"user_id": str(action_owner)},
                    )
                    connection.execute(
                        delete(UserAction.__table__).where(
                            action_filter, UserAction.user_id == action_owner
                        )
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
                    delete(UserSession.__table__).where(
                        UserSession.user_id.in_(user_ids)
                    )
                )
                for user_id in user_ids:
                    if connection.scalar(
                        select(AccountErasureReceipt.receipt_id)
                        .where(
                            AccountErasureReceipt.anonymized_user_id
                            == user_id
                        )
                        .limit(1)
                    ) is not None:
                        continue
                    for marker in (
                        'app.data_consent_erasure_user_id',
                        'app.owner_audit_erasure_user_id',
                        'app.automation_job_erasure_user_id',
                    ):
                        connection.execute(
                            text(
                                "SELECT set_config("
                                ":marker, :user_id, true)"
                            ),
                            {
                                "marker": marker,
                                "user_id": str(user_id),
                            },
                        )
                    connection.execute(
                        delete(User.__table__).where(User.id == user_id)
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


def test_postgres_password_rotation_revokes_a_concurrent_old_password_login(
    postgres_core_app,
    monkeypatch,
):
    app, tracked_user_ids = postgres_core_app
    suffix = uuid4().hex
    username = f"password-race-{suffix}"
    old_password = "OldPassword12345!"
    new_password = "NewPassword67890!"
    initial_token = f"password-race-initial-{suffix}"
    with app.app_context():
        user = User(
            username=username,
            email=f"{username}@example.test",
            password_hash=generate_password_hash(old_password),
        )
        db.session.add(user)
        db.session.flush()
        db.session.add(UserSession(
            user_id=user.id,
            session_token=initial_token,
            expires_at=datetime.utcnow() + timedelta(hours=1),
        ))
        db.session.commit()
        user_id = user.id
        tracked_user_ids.append(user_id)

    login_holds_user_lock = Event()
    allow_login_commit = Event()
    password_application_name = f"p116-password-rotation-{uuid4().hex}"
    build_session = AuthService._build_session

    def blocking_session_build(locked_user_id):
        login_holds_user_lock.set()
        assert allow_login_commit.wait(timeout=10)
        return build_session(locked_user_id)

    monkeypatch.setattr(
        AuthService,
        "_build_session",
        staticmethod(blocking_session_build),
    )

    def old_password_login():
        with app.app_context():
            try:
                authenticated = AuthService.authenticate(
                    username,
                    old_password,
                )
                assert authenticated is not None
                return authenticated[1].session_token
            finally:
                db.session.remove()

    def rotate_password():
        with app.test_request_context(
            "/api/v1/auth/change-password",
            method="POST",
            headers={"Authorization": f"Bearer {initial_token}"},
            json={
                "current_password": old_password,
                "new_password": new_password,
            },
        ):
            try:
                _set_application_name(password_application_name)
                return unwrap(account_routes.change_password)()
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=2) as executor:
        logging_in = executor.submit(old_password_login)
        assert login_holds_user_lock.wait(timeout=10)
        rotating = executor.submit(rotate_password)
        try:
            _assert_database_lock_wait(app, password_application_name)
        finally:
            allow_login_commit.set()
        concurrent_token = logging_in.result(timeout=20)
        assert _response_status(rotating.result(timeout=20)) == 200

    with app.app_context():
        user = db.session.get(User, user_id)
        assert check_password_hash(user.password_hash, new_password)
        assert not check_password_hash(user.password_hash, old_password)
        sessions = UserSession.query.filter_by(user_id=user_id).all()
        assert {session.session_token for session in sessions} == {
            initial_token,
            concurrent_token,
        }
        assert all(session.is_active is False for session in sessions)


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


def test_postgres_phase_write_rechecks_gate_after_concurrent_revocation(
    postgres_core_app,
    monkeypatch,
):
    app, tracked_user_ids = postgres_core_app
    suffix = uuid4().hex
    with app.app_context():
        user = User(
            username=f"phase-gate-race-{suffix}",
            email=f"phase-gate-race-{suffix}@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        phase1 = Assessment(
            user_id=user.id,
            phase_id="self_discovery",
            phase_name="Self Discovery",
            is_completed=True,
            progress_percentage=100.0,
            completed_at=datetime.utcnow(),
        )
        phase2 = Assessment(
            user_id=user.id,
            phase_id="idea_discovery",
            phase_name="Idea Discovery",
        )
        profile = FounderReadinessProfile(user_id=user.id)
        db.session.add_all((phase1, phase2, profile))
        db.session.commit()
        user_id = user.id
        phase1_id = phase1.id
        phase2_id = phase2.id
        tracked_user_ids.append(user_id)

    monkeypatch.setattr(
        assessment_routes,
        "verify_session_token",
        lambda: (SimpleNamespace(id=user_id), None, None, 200),
    )
    revocation_holds_owner_fence = Event()
    allow_revocation_commit = Event()
    writer_application_name = f"p116-phase-gate-writer-{uuid4().hex}"

    def revoke_phase1_prerequisite():
        with app.app_context():
            try:
                lock_user_rows_for_update({user_id})
                phase1_row = db.session.scalar(
                    select(Assessment)
                    .where(Assessment.id == phase1_id)
                    .with_for_update()
                )
                profile_row = db.session.scalar(
                    select(FounderReadinessProfile)
                    .where(FounderReadinessProfile.user_id == user_id)
                    .with_for_update()
                )
                phase1_row.is_completed = False
                phase1_row.progress_percentage = 0.0
                phase1_row.completed_at = None
                db.session.delete(profile_row)
                revocation_holds_owner_fence.set()
                assert allow_revocation_commit.wait(timeout=10)
                db.session.commit()
            finally:
                db.session.remove()

    def write_phase2_response():
        with app.test_request_context(
            f"/api/assessment/{phase2_id}/response",
            method="POST",
            json={
                "section_id": "general",
                "question_id": "problem-experiences",
                "question_text": "What recurring problem have you observed?",
                "response_type": "text",
                "response_value": "This must not survive revocation",
            },
        ):
            try:
                _set_application_name(writer_application_name)
                return unwrap(assessment_routes.save_response)(phase2_id)
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=2) as executor:
        revoking = executor.submit(revoke_phase1_prerequisite)
        assert revocation_holds_owner_fence.wait(timeout=10)
        writing = executor.submit(write_phase2_response)
        try:
            _assert_database_lock_wait(app, writer_application_name)
        finally:
            allow_revocation_commit.set()
        revoking.result(timeout=20)
        assert _response_status(writing.result(timeout=20)) == 403

    with app.app_context():
        phase1 = db.session.get(Assessment, phase1_id)
        assert phase1.is_completed is False
        assert phase1.progress_percentage == 0.0
        assert (
            FounderReadinessProfile.query.filter_by(user_id=user_id).count()
            == 0
        )
        assert AssessmentResponse.query.filter_by(
            assessment_id=phase2_id
        ).count() == 0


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
    deletion_reached_action_lock = Event()
    thread_state = local()
    with app.app_context():
        engine = db.engine

    def capture_deletion_action_lock(
        _connection,
        _cursor,
        statement,
        _parameters,
        _context,
        _executemany,
    ):
        if not getattr(thread_state, "deleting_reviewer", False):
            return
        normalized = statement.casefold()
        if "user_action" in normalized and "for update" in normalized:
            deletion_reached_action_lock.set()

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
                thread_state.deleting_reviewer = True
                deletion_started.set()
                return DataPrivacyService().delete_account(
                    deleted_reviewer_id,
                    str(uuid4()),
                )
            finally:
                thread_state.deleting_reviewer = False
                db.session.remove()

    event.listen(engine, "before_cursor_execute", capture_deletion_action_lock)
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            appending = executor.submit(append_review)
            assert action_locked.wait(timeout=10)
            deleting = executor.submit(delete_reviewer)
            assert deletion_started.wait(timeout=10)
            try:
                assert deletion_reached_action_lock.wait(timeout=10)
            finally:
                allow_append_commit.set()
            appending.result(timeout=20)
            receipt = deleting.result(timeout=30)
    finally:
        event.remove(
            engine,
            "before_cursor_execute",
            capture_deletion_action_lock,
        )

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


def test_postgres_reminder_claim_waits_for_user_before_reminder(
    postgres_core_app,
):
    app, tracked_user_ids = postgres_core_app
    suffix = uuid4().hex
    with app.app_context():
        user = User(
            username=f"reminder-claim-lock-{suffix}",
            email=f"reminder-claim-lock-{suffix}@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        reminder = NotificationReminder(
            user_id=user.id,
            title="Concurrent reminder",
            due_at=datetime.utcnow() - timedelta(seconds=1),
        )
        db.session.add(reminder)
        db.session.commit()
        user_id = user.id
        reminder_id = reminder.id
        tracked_user_ids.append(user_id)

    user_locked = Event()
    allow_reminder_lock = Event()
    worker_application_name = f"p116-reminder-worker-{uuid4().hex}"

    def cancel_like_account_erasure():
        with app.app_context():
            try:
                lock_user_rows_for_update([user_id])
                user_locked.set()
                assert allow_reminder_lock.wait(timeout=10)
                row = db.session.scalar(
                    select(NotificationReminder)
                    .where(NotificationReminder.id == reminder_id)
                    .with_for_update()
                )
                row.status = "CANCELLED"
                row.cancelled_at = datetime.utcnow()
                db.session.commit()
            finally:
                db.session.remove()

    def claim_due_reminder():
        with app.app_context():
            try:
                _set_application_name(worker_application_name)
                return NotificationReminderWorker().run_once()
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=2) as executor:
        cancelling = executor.submit(cancel_like_account_erasure)
        assert user_locked.wait(timeout=10)
        claiming = executor.submit(claim_due_reminder)
        try:
            _assert_database_lock_wait(app, worker_application_name)
        finally:
            allow_reminder_lock.set()
        cancelling.result(timeout=20)
        assert claiming.result(timeout=20) == "idle"

    with app.app_context():
        assert db.session.get(NotificationReminder, reminder_id).status == (
            "CANCELLED"
        )
        assert Notification.query.filter_by(user_id=user_id).count() == 0


def test_postgres_retry_claim_waits_for_user_before_action(
    postgres_core_app,
):
    app, tracked_user_ids = postgres_core_app
    suffix = uuid4().hex
    with app.app_context():
        user = User(
            username=f"retry-claim-lock-{suffix}",
            email=f"retry-claim-lock-{suffix}@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        action = UserAction(
            user_id=user.id,
            action_type="SEND_MESSAGE",
            approval_status="EXECUTING",
            queued_at=datetime.utcnow(),
            execution_started_at=datetime.utcnow(),
            is_stale=False,
            audit_trail=[{
                "event": "RETRY_SCHEDULED",
                "at": datetime.utcnow().isoformat(),
                "by": "action_queue_worker",
                "data": {"attempt": 2, "due_at": 0},
            }],
        )
        db.session.add(action)
        db.session.commit()
        user_id = user.id
        action_id = action.id
        tracked_user_ids.append(user_id)

    user_locked = Event()
    allow_action_lock = Event()
    worker_application_name = f"p116-retry-worker-{uuid4().hex}"

    def fail_like_account_erasure():
        with app.app_context():
            try:
                lock_user_rows_for_update([user_id])
                user_locked.set()
                assert allow_action_lock.wait(timeout=10)
                row = db.session.scalar(
                    select(UserAction)
                    .where(UserAction.id == action_id)
                    .with_for_update()
                )
                row.approval_status = "FAILED"
                row.failure_reason = "Account erasure won the race"
                db.session.commit()
            finally:
                db.session.remove()

    def claim_retry():
        with app.app_context():
            try:
                _set_application_name(worker_application_name)
                return UserActionService().claim_for_worker(
                    action_id,
                    2,
                    f"user-action:{action_id}",
                    "postgres-retry-lock-token",
                )
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=2) as executor:
        failing = executor.submit(fail_like_account_erasure)
        assert user_locked.wait(timeout=10)
        claiming = executor.submit(claim_retry)
        try:
            _assert_database_lock_wait(app, worker_application_name)
        finally:
            allow_action_lock.set()
        failing.result(timeout=20)
        assert claiming.result(timeout=20) is None

    with app.app_context():
        action = db.session.get(UserAction, action_id)
        assert action.approval_status == "FAILED"
        assert action.failure_reason == "Account erasure won the race"
