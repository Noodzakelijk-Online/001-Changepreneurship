from datetime import datetime, timedelta

import pytest

from src.models.assessment import User, UserSession, db
from src.models.notification import Notification, NotificationReminder
from src.services.data_retention_service import DataRetentionService
from src.services.notification_reminder_worker import CLAIM_LEASE, NotificationReminderWorker
from src.services.notification_service import NotificationService
from src.utils.limiter import limiter


def _user(username="reminder-owner", token="reminder-owner-token"):
    user = User(username=username, email=f"{username}@example.com", password_hash="hashed")
    db.session.add(user)
    db.session.flush()
    db.session.add(UserSession(user_id=user.id, session_token=token, expires_at=datetime.utcnow() + timedelta(hours=1)))
    db.session.commit()
    return user


def test_reminders_are_owner_scoped_and_cancellable(app, client):
    with app.app_context():
        owner = _user()
        other = _user("reminder-other", "reminder-other-token")
        reminder = NotificationService.schedule_reminder(
            owner.id, title="Review runway", due_at=datetime.utcnow() + timedelta(hours=1),
        )
        reminder_id = reminder.id

    owner_headers = {"Authorization": "Bearer reminder-owner-token"}
    other_headers = {"Authorization": "Bearer reminder-other-token"}
    assert client.get("/api/v1/notifications/reminders", headers=other_headers).get_json()["reminders"] == []
    assert client.post(f"/api/v1/notifications/reminders/{reminder_id}/cancel", headers=other_headers).status_code == 404
    response = client.post(f"/api/v1/notifications/reminders/{reminder_id}/cancel", headers=owner_headers)
    assert response.status_code == 200
    assert response.get_json()["reminder"]["status"] == "CANCELLED"


def test_reminder_api_requires_a_future_timezone_aware_due_time(app, client):
    with app.app_context():
        _user()
    headers = {"Authorization": "Bearer reminder-owner-token"}
    assert client.post("/api/v1/notifications/reminders", headers=headers, json=[]).status_code == 400
    response = client.post("/api/v1/notifications/reminders", headers=headers, json={
        "title": "Review evidence",
        "due_at": "2030-01-01T09:00:00",
    })
    assert response.status_code == 400
    response = client.post("/api/v1/notifications/reminders", headers=headers, json={
        "title": "Review evidence",
        "due_at": "2030-01-01T09:00:00Z",
        "recurrence_seconds": 86400,
    })
    assert response.status_code == 201
    assert response.get_json()["reminder"]["recurrence_seconds"] == 86400


@pytest.mark.parametrize(
    "reserved_data",
    (
        {"legal_hold": True},
        {"retention_hold_until": "2099-01-01T00:00:00Z"},
    ),
)
def test_reminder_api_rejects_user_controlled_retention_holds(
    app,
    client,
    reserved_data,
):
    with app.app_context():
        _user()
    response = client.post(
        "/api/v1/notifications/reminders",
        headers={"Authorization": "Bearer reminder-owner-token"},
        json={
            "title": "Attempt a retention bypass",
            "due_at": "2030-01-01T09:00:00Z",
            "data": reserved_data,
        },
    )

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "Reminder data contains reserved retention fields",
        "error_code": "INVALID_REMINDER",
        "success": False,
    }
    with app.app_context():
        assert NotificationReminder.query.count() == 0


def test_ordinary_api_reminder_data_remains_retention_eligible(app, client):
    with app.app_context():
        _user()
    response = client.post(
        "/api/v1/notifications/reminders",
        headers={"Authorization": "Bearer reminder-owner-token"},
        json={
            "title": "Review retained evidence",
            "due_at": "2030-01-01T09:00:00Z",
            "data": {
                "project": "alpha",
                "retention": {"legal_hold": True},
            },
        },
    )

    assert response.status_code == 201
    assert response.get_json()["reminder"]["data"] == {
        "project": "alpha",
        "retention": {"legal_hold": True},
    }
    with app.app_context():
        reminder = db.session.get(
            NotificationReminder,
            response.get_json()["reminder"]["id"],
        )
        old = datetime.utcnow() - timedelta(
            days=DataRetentionService.REMINDER_DAYS + 1,
        )
        reminder.status = "DELIVERED"
        reminder.created_at = old
        reminder.updated_at = old
        db.session.commit()

        preview = DataRetentionService().preview(now=datetime.utcnow())

    assert preview["classes"]["notification_reminder"]["eligible"] == 1
    assert preview["classes"]["notification_reminder"]["held"] == 0


def test_other_user_cannot_access_or_cancel_trusted_held_reminder(app, client):
    with app.app_context():
        owner = _user()
        _user("reminder-other", "reminder-other-token")
        held = NotificationReminder(
            user_id=owner.id,
            title="Operator-held reminder",
            due_at=datetime.utcnow() + timedelta(hours=1),
            data={"legal_hold": True},
        )
        db.session.add(held)
        db.session.commit()
        held_id = held.id

    other_headers = {"Authorization": "Bearer reminder-other-token"}
    listed = client.get(
        "/api/v1/notifications/reminders?include_inactive=true",
        headers=other_headers,
    )
    cancelled = client.post(
        f"/api/v1/notifications/reminders/{held_id}/cancel",
        headers=other_headers,
    )

    assert listed.status_code == 200
    assert listed.get_json()["reminders"] == []
    assert cancelled.status_code == 404
    with app.app_context():
        assert db.session.get(NotificationReminder, held_id).status == "SCHEDULED"


def test_reminder_worker_delivers_once_and_recovers_expired_claim(app):
    with app.app_context():
        owner = _user()
        reminder = NotificationReminder(
            user_id=owner.id, title="Call a customer", due_at=datetime.utcnow() - timedelta(minutes=1),
        )
        db.session.add(reminder)
        db.session.commit()

        worker = NotificationReminderWorker()
        assert worker.run_once() == "delivered"
        delivered = db.session.get(NotificationReminder, reminder.id)
        assert delivered.status == "DELIVERED"
        assert Notification.query.filter_by(user_id=owner.id, kind="REMINDER").count() == 1

        recovered = NotificationReminder(
            user_id=owner.id,
            title="Recover claim",
            due_at=datetime.utcnow() - timedelta(minutes=1),
            status="PROCESSING",
            claim_token="lost-worker",
            claimed_at=datetime.utcnow() - CLAIM_LEASE - timedelta(seconds=1),
        )
        db.session.add(recovered)
        db.session.commit()
        assert worker.run_once() == "delivered"
        assert db.session.get(NotificationReminder, recovered.id).status == "DELIVERED"


def test_reminder_worker_retries_then_delivers_and_recurs(app, monkeypatch):
    with app.app_context():
        owner = _user()
        reminder = NotificationReminder(
            user_id=owner.id,
            title="Weekly check-in",
            due_at=datetime.utcnow() - timedelta(seconds=1),
            recurrence_seconds=7 * 24 * 60 * 60,
        )
        db.session.add(reminder)
        db.session.commit()
        original_emit = NotificationService.emit

        def unavailable(*_args, **_kwargs):
            raise RuntimeError("temporary notification store outage")

        monkeypatch.setattr(NotificationService, "emit", unavailable)
        worker = NotificationReminderWorker()
        assert worker.run_once() == "retried"
        retried = db.session.get(NotificationReminder, reminder.id)
        assert retried.status == "SCHEDULED"
        assert retried.attempt_count == 1
        retried.due_at = datetime.utcnow() - timedelta(seconds=1)
        db.session.commit()

        monkeypatch.setattr(NotificationService, "emit", original_emit)
        assert worker.run_once() == "rescheduled"
        recurring = db.session.get(NotificationReminder, reminder.id)
        assert recurring.status == "SCHEDULED"
        assert recurring.attempt_count == 0
        assert recurring.due_at > datetime.utcnow()


def test_notification_list_is_paginated_and_validates_cursor(app, client):
    with app.app_context():
        owner = _user()
        for index in range(3):
            NotificationService.emit(owner.id, kind="TEST", title=f"Message {index}", dedupe_key=f"page:{index}")

    headers = {"Authorization": "Bearer reminder-owner-token"}
    first = client.get("/api/v1/notifications?limit=2", headers=headers)
    assert first.status_code == 200
    first_payload = first.get_json()
    assert len(first_payload["notifications"]) == 2
    cursor = first_payload["pagination"]["next_cursor"]
    assert cursor
    second = client.get(f"/api/v1/notifications?limit=2&before={cursor}", headers=headers)
    assert [item["title"] for item in second.get_json()["notifications"]] == ["Message 0"]
    assert client.get("/api/v1/notifications?limit=101", headers=headers).status_code == 400


def test_notification_requests_are_rate_limited_per_authenticated_owner(app, client):
    with app.app_context():
        _user()
    headers = {"Authorization": "Bearer reminder-owner-token"}
    previous_enabled = limiter.enabled
    limiter.enabled = True
    limiter.reset()
    try:
        responses = [client.get("/api/v1/notifications", headers=headers) for _ in range(121)]
    finally:
        limiter.reset()
        limiter.enabled = previous_enabled
    assert [response.status_code for response in responses[:120]] == [200] * 120
    assert responses[120].status_code == 429
