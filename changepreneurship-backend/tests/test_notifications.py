from datetime import datetime, timedelta

from src.models.assessment import User, UserSession, db
from src.models.notification import Notification
from src.services.notification_service import NotificationService
from src.services.user_action_service import UserActionService


def _user(username, token):
    user = User(username=username, email=f"{username}@example.com", password_hash="hashed")
    db.session.add(user)
    db.session.flush()
    db.session.add(UserSession(user_id=user.id, session_token=token, expires_at=datetime.utcnow() + timedelta(hours=1)))
    return user


def test_notifications_are_owner_scoped_and_persist_state(app, client):
    with app.app_context():
        owner = _user("notification-owner", "notification-owner-token")
        other = _user("notification-other", "notification-other-token")
        notification, created = NotificationService.emit(
            owner.id, kind="ACTION_READY", title="Review action", dedupe_key="action:1",
        )
        assert created
        owner_id = owner.id
        notification_id = notification.id
        db.session.commit()

    owner_headers = {"Authorization": "Bearer notification-owner-token"}
    other_headers = {"Authorization": "Bearer notification-other-token"}
    assert client.get("/api/v1/notifications", headers=other_headers).get_json()["notifications"] == []
    assert client.post(f"/api/v1/notifications/{notification_id}/read", headers=other_headers).status_code == 404
    assert client.post(f"/api/v1/notifications/{notification_id}/dismiss", headers=owner_headers).status_code == 200

    with app.app_context():
        persisted = NotificationService.list_for_user(owner_id, include_dismissed=True)[0]
        assert persisted.read_at is not None
        assert persisted.dismissed_at is not None


def test_emit_is_idempotent_per_owner_and_read_is_idempotent(app):
    with app.app_context():
        owner = _user("notification-dedupe", "notification-dedupe-token")
        first, created = NotificationService.emit(owner.id, kind="ACTION_READY", title="Review action", dedupe_key="action:1")
        duplicate, duplicate_created = NotificationService.emit(owner.id, kind="ACTION_READY", title="Changed title", dedupe_key="action:1")
        assert created and not duplicate_created
        assert first.id == duplicate.id

        read_once = NotificationService.mark_read(owner.id, first.id)
        read_at = read_once.read_at
        read_twice = NotificationService.mark_read(owner.id, first.id)
        assert read_twice.read_at == read_at


def test_action_lifecycle_emits_idempotent_owner_scoped_notifications(app):
    with app.app_context():
        owner = _user("notification-lifecycle", "notification-lifecycle-token")
        db.session.commit()
        service = UserActionService()

        action = service.propose_action(owner.id, "CUSTOM_ACTION", {"step": "review"})
        service.approve_action(action.id, owner.id)
        assert action.transition("EXECUTING", actor="test")
        db.session.commit()
        service.mark_executed(action.id, {"outcome": "DONE"})
        service.record_outcome(action.id, "DONE")

        rejected = service.propose_action(owner.id, "CUSTOM_ACTION", {"step": "reject"})
        service.reject_action(rejected.id, owner.id, "Not now")
        auto_approved = service.propose_action(owner.id, "DRAFT_DOCUMENT", {"step": "draft"})

        # A retry of an already-emitted event reuses the action-specific key.
        service._emit_lifecycle_notification(
            action, "RESULT", "Action completed", "{action} is complete. Record the outcome when you are ready.",
        )
        notifications = NotificationService.list_for_user(owner.id, include_dismissed=True)
        by_kind = {notification.kind: notification for notification in notifications}
        auto_events = [notification for notification in notifications if notification.data["action_id"] == auto_approved.id]
        assert len(notifications) == 8
        assert set(by_kind) == {
            "ACTION_PROPOSED", "ACTION_APPROVED", "ACTION_RESULT",
            "ACTION_OUTCOME_RECORDED", "ACTION_REJECTED",
        }
        assert {(notification.kind, notification.title) for notification in auto_events} == {
            ("ACTION_PROPOSED", "Action created"),
            ("ACTION_APPROVED", "Action approved"),
        }
        assert by_kind["ACTION_RESULT"].data["action_id"] == action.id
        assert Notification.query.filter_by(user_id=owner.id, kind="ACTION_RESULT").count() == 1


def test_notification_failure_does_not_rollback_committed_action(app, monkeypatch):
    with app.app_context():
        owner = _user("notification-best-effort", "notification-best-effort-token")
        db.session.commit()

        def fail_emit(*args, **kwargs):
            raise RuntimeError("notification store unavailable")

        monkeypatch.setattr(NotificationService, "emit", fail_emit)
        action = UserActionService().propose_action(owner.id, "CUSTOM_ACTION", {"step": "persist"})

        persisted = db.session.get(type(action), action.id)
        assert persisted is not None
        assert persisted.approval_status == "PROPOSED"
