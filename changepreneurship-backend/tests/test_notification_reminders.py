import json
from datetime import datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy.orm import Query

from src.models.assessment import User, UserSession, db
from src.models.data_consent_log import (
    CATEGORY_OUTCOME_FOLLOWUP,
    record_consent,
)
from src.models.notification import Notification, NotificationReminder
from src.models.owner_audit_event import OwnerAuditEvent
from src.models.venture_outcomes import ExitSnapshotRecord, FollowUpRecord
from src.routes.notifications import MAX_REMINDER_REQUEST_BYTES
from src.services.data_retention_service import DataRetentionService
from src.services.notification_reminder_worker import (
    CLAIM_LEASE,
    REMINDER_WORKER_HEARTBEAT_KEY,
    REMINDER_WORKER_HEARTBEAT_TTL_SECONDS,
    NotificationReminderWorker,
)
from src.services.notification_service import (
    MAX_REMINDER_DATA_BYTES,
    MAX_REMINDER_DATA_DEPTH,
    MAX_REMINDER_DATA_ITEMS,
    NotificationService,
)
from src.utils.limiter import limiter
import src.services.notification_reminder_worker as reminder_worker_module
import src.services.notification_service as notification_service_module


def _user(username="reminder-owner", token="reminder-owner-token"):
    user = User(username=username, email=f"{username}@example.com", password_hash="hashed")
    db.session.add(user)
    db.session.flush()
    db.session.add(UserSession(user_id=user.id, session_token=token, expires_at=datetime.utcnow() + timedelta(hours=1)))
    db.session.commit()
    return user


def _reminder_payload(*, data=None, operation_id="11111111-1111-4111-8111-111111111111"):
    payload = {
        "operation_id": operation_id,
        "title": "Review evidence",
        "due_at": "2099-01-01T09:00:00Z",
    }
    if data is not None:
        payload["data"] = data
    return payload


def _request_body_with_size(size):
    payload = {**_reminder_payload(), "body": ""}
    base = json.dumps(payload, separators=(",", ":"))
    payload["body"] = "x" * (size - len(base.encode("utf-8")))
    body = json.dumps(payload, separators=(",", ":"))
    assert len(body.encode("utf-8")) == size
    return body


def _reminder_data_with_size(size):
    base_size = len(json.dumps({"blob": ""}, separators=(",", ":")).encode("utf-8"))
    data = {"blob": "x" * (size - base_size)}
    assert len(json.dumps(data, separators=(",", ":")).encode("utf-8")) == size
    return data


def _reminder_data_with_depth(depth):
    data = {}
    for _ in range(depth - 1):
        data = {"nested": data}
    return data


def _reminder_data_with_item_count(item_count):
    return {"items": [None] * (item_count - 1)}


def test_reminders_are_owner_scoped_and_cancellable(app, client):
    with app.app_context():
        owner = _user()
        other = _user("reminder-other", "reminder-other-token")
        reminder, created = NotificationService.schedule_reminder(
            owner.id,
            operation_id="22222222-2222-4222-8222-222222222222",
            title="Review runway",
            due_at=datetime.utcnow() + timedelta(hours=1),
        )
        assert created is True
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
        "operation_id": "77777777-7777-4777-8777-777777777777",
        "title": "Review evidence",
        "due_at": "2030-01-01T09:00:00",
    })
    assert response.status_code == 400
    response = client.post("/api/v1/notifications/reminders", headers=headers, json={
        "operation_id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
        "title": "Review evidence",
        "due_at": "0001-01-01T00:00:00+14:00",
    })
    assert response.status_code == 400
    response = client.post("/api/v1/notifications/reminders", headers=headers, json={
        "operation_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
        "title": "Review evidence",
        "due_at": "2030-01-01T09:00:00Z",
        "recurrence_seconds": 86400,
    })
    assert response.status_code == 201
    reminder = response.get_json()["reminder"]
    assert reminder["recurrence_seconds"] == 86400
    assert reminder["due_at"] == "2030-01-01T09:00:00Z"
    assert reminder["created_at"].endswith("Z")


def test_reminder_operation_retry_returns_the_original_row(app, client, monkeypatch):
    with app.app_context():
        _user()
    headers = {"Authorization": "Bearer reminder-owner-token"}
    operation_id = "33333333-3333-4333-8333-333333333333"
    payload = _reminder_payload(operation_id=operation_id)

    created = client.post(
        "/api/v1/notifications/reminders",
        headers=headers,
        json=payload,
    )
    monkeypatch.setattr(
        notification_service_module,
        "_utcnow",
        lambda: datetime(2100, 1, 1),
    )
    replayed = client.post(
        "/api/v1/notifications/reminders",
        headers=headers,
        json=payload,
    )

    assert created.status_code == 201
    assert created.get_json()["idempotent_replay"] is False
    assert replayed.status_code == 200
    assert replayed.get_json()["idempotent_replay"] is True
    assert replayed.get_json()["reminder"] == created.get_json()["reminder"]
    assert created.get_json()["reminder"]["operation_id"] == operation_id
    with app.app_context():
        assert NotificationReminder.query.count() == 1
        audit = OwnerAuditEvent.query.filter_by(
            event_type="reminder.created"
        ).one()
        assert audit.event_metadata == {"status": "SCHEDULED"}
        assert operation_id not in audit.correlation_key
    assert "Review evidence" not in json.dumps(audit.to_dict())


def test_reminder_api_rejects_unknown_fields(app, client):
    with app.app_context():
        _user()
    response = client.post(
        "/api/v1/notifications/reminders",
        headers={"Authorization": "Bearer reminder-owner-token"},
        json={**_reminder_payload(), "contract_version": 1},
    )

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "Reminder request contains unsupported fields",
        "error_code": "INVALID_REMINDER",
        "success": False,
    }
    with app.app_context():
        assert NotificationReminder.query.count() == 0


def test_reminder_operation_reuse_for_different_payload_is_a_conflict(app, client):
    with app.app_context():
        _user()
    headers = {"Authorization": "Bearer reminder-owner-token"}
    operation_id = "44444444-4444-4444-8444-444444444444"
    original = _reminder_payload(operation_id=operation_id)
    changed = {**original, "title": "A different reminder"}

    assert client.post(
        "/api/v1/notifications/reminders",
        headers=headers,
        json=original,
    ).status_code == 201
    conflict = client.post(
        "/api/v1/notifications/reminders",
        headers=headers,
        json=changed,
    )

    assert conflict.status_code == 409
    assert conflict.get_json() == {
        "error": "Reminder operation ID was already used for different reminder data",
        "error_code": "REMINDER_OPERATION_CONFLICT",
        "success": False,
    }
    with app.app_context():
        reminder = NotificationReminder.query.one()
        assert reminder.title == original["title"]
        assert OwnerAuditEvent.query.filter_by(
            event_type="reminder.created"
        ).count() == 1


def test_reminder_operation_ids_are_unique_per_owner(app, client):
    operation_id = "55555555-5555-4555-8555-555555555555"
    with app.app_context():
        _user()
        _user("reminder-other", "reminder-other-token")

    first = client.post(
        "/api/v1/notifications/reminders",
        headers={"Authorization": "Bearer reminder-owner-token"},
        json=_reminder_payload(operation_id=operation_id),
    )
    second = client.post(
        "/api/v1/notifications/reminders",
        headers={"Authorization": "Bearer reminder-other-token"},
        json=_reminder_payload(operation_id=operation_id),
    )

    assert first.status_code == second.status_code == 201
    assert first.get_json()["reminder"]["id"] != second.get_json()["reminder"]["id"]
    with app.app_context():
        assert NotificationReminder.query.filter_by(
            operation_id=operation_id
        ).count() == 2


@pytest.mark.parametrize(
    "operation_id",
    (
        None,
        "not-a-uuid",
        "00000000-0000-0000-0000-000000000000",
        "12345678123456781234567812345678",
    ),
)
def test_reminder_api_rejects_invalid_operation_ids(
    app,
    client,
    operation_id,
):
    with app.app_context():
        _user()
    response = client.post(
        "/api/v1/notifications/reminders",
        headers={"Authorization": "Bearer reminder-owner-token"},
        json=_reminder_payload(operation_id=operation_id),
    )

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "operation_id must be a canonical UUID",
        "error_code": "INVALID_REMINDER",
        "success": False,
    }
    with app.app_context():
        assert NotificationReminder.query.count() == 0


@pytest.mark.parametrize("lengthless", (False, True), ids=("content-length", "lengthless"))
def test_reminder_api_applies_field_validation_at_exact_body_limit(app, client, lengthless):
    with app.app_context():
        _user()
    body = _request_body_with_size(MAX_REMINDER_REQUEST_BYTES)
    headers = {
        "Authorization": "Bearer reminder-owner-token",
        "Content-Type": "application/json",
    }
    if lengthless:
        response = client.open(
            "/api/v1/notifications/reminders",
            method="POST",
            headers=headers,
            data=body,
            environ_overrides={
                "CONTENT_LENGTH": "",
                "wsgi.input_terminated": True,
            },
        )
    else:
        response = client.post(
            "/api/v1/notifications/reminders",
            headers=headers,
            data=body,
        )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Reminder text is too long"
    with app.app_context():
        assert NotificationReminder.query.count() == 0


@pytest.mark.parametrize("lengthless", (False, True), ids=("content-length", "lengthless"))
def test_reminder_api_rejects_request_over_body_limit(app, client, lengthless):
    with app.app_context():
        _user()
    body = _request_body_with_size(MAX_REMINDER_REQUEST_BYTES + 1)
    headers = {
        "Authorization": "Bearer reminder-owner-token",
        "Content-Type": "application/json",
    }
    if lengthless:
        response = client.open(
            "/api/v1/notifications/reminders",
            method="POST",
            headers=headers,
            data=body,
            environ_overrides={
                "CONTENT_LENGTH": "",
                "wsgi.input_terminated": True,
            },
        )
    else:
        response = client.post(
            "/api/v1/notifications/reminders",
            headers=headers,
            data=body,
        )

    assert response.status_code == 413
    assert response.get_json() == {
        "error": "Reminder request is too large",
        "error_code": "REMINDER_REQUEST_TOO_LARGE",
        "success": False,
    }
    with app.app_context():
        assert NotificationReminder.query.count() == 0


def test_reminder_api_rejects_malformed_lengthless_json_without_persisting(app, client):
    with app.app_context():
        _user()
    response = client.open(
        "/api/v1/notifications/reminders",
        method="POST",
        headers={
            "Authorization": "Bearer reminder-owner-token",
            "Content-Type": "application/json",
        },
        data='{"title":',
        environ_overrides={
            "CONTENT_LENGTH": "",
            "wsgi.input_terminated": True,
        },
    )

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "Request body must be an object",
        "success": False,
    }
    with app.app_context():
        assert NotificationReminder.query.count() == 0


def test_reminder_api_rejects_extremely_deep_raw_json_without_persisting(app, client):
    with app.app_context():
        _user()
    nested_data = '{"nested":' * 2_000 + '{}' + '}' * 2_000
    body = (
        '{"operation_id":"88888888-8888-4888-8888-888888888888",'
        '"title":"Review evidence","due_at":"2099-01-01T09:00:00Z","data":'
        f'{nested_data}}}'
    )
    assert len(body.encode("utf-8")) < MAX_REMINDER_REQUEST_BYTES

    response = client.post(
        "/api/v1/notifications/reminders",
        headers={"Authorization": "Bearer reminder-owner-token"},
        data=body,
        content_type="application/json",
    )

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "Reminder data is too deeply nested",
        "error_code": "INVALID_REMINDER",
        "success": False,
    }
    with app.app_context():
        assert NotificationReminder.query.count() == 0


@pytest.mark.parametrize(
    "data",
    (
        pytest.param(
            _reminder_data_with_size(MAX_REMINDER_DATA_BYTES),
            id="serialized-bytes",
        ),
        pytest.param(
            _reminder_data_with_depth(MAX_REMINDER_DATA_DEPTH),
            id="container-depth",
        ),
        pytest.param(
            _reminder_data_with_item_count(MAX_REMINDER_DATA_ITEMS),
            id="aggregate-items",
        ),
    ),
)
def test_reminder_api_accepts_data_at_exact_limits(app, client, data):
    with app.app_context():
        _user()
    response = client.post(
        "/api/v1/notifications/reminders",
        headers={"Authorization": "Bearer reminder-owner-token"},
        json=_reminder_payload(data=data),
    )

    assert response.status_code == 201
    with app.app_context():
        assert NotificationReminder.query.count() == 1


@pytest.mark.parametrize(
    ("data", "message"),
    (
        pytest.param(
            _reminder_data_with_size(MAX_REMINDER_DATA_BYTES + 1),
            "Reminder data is too large",
            id="serialized-bytes",
        ),
        pytest.param(
            _reminder_data_with_depth(MAX_REMINDER_DATA_DEPTH + 1),
            "Reminder data is too deeply nested",
            id="container-depth",
        ),
        pytest.param(
            _reminder_data_with_item_count(MAX_REMINDER_DATA_ITEMS + 1),
            "Reminder data contains too many items",
            id="aggregate-items",
        ),
    ),
)
def test_reminder_api_rejects_data_over_limits(app, client, data, message):
    with app.app_context():
        _user()
    response = client.post(
        "/api/v1/notifications/reminders",
        headers={"Authorization": "Bearer reminder-owner-token"},
        json=_reminder_payload(data=data),
    )

    assert response.status_code == 400
    assert response.get_json() == {
        "error": message,
        "error_code": "INVALID_REMINDER",
        "success": False,
    }
    with app.app_context():
        assert NotificationReminder.query.count() == 0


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
            "operation_id": "99999999-9999-4999-8999-999999999999",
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
            "operation_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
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


def test_outcome_reminder_delivery_rechecks_consent_and_marks_checkpoint_due(app):
    with app.app_context():
        owner = _user(username="outcome-worker-consented")
        record_consent(owner.id, CATEGORY_OUTCOME_FOLLOWUP, given=True)
        snapshot = ExitSnapshotRecord(
            user_id=owner.id,
            outcome_status="ACTIVE",
            source_kind="SELF_REPORTED",
            survey_version="outcome-v1",
        )
        db.session.add(snapshot)
        db.session.flush()
        now = datetime.utcnow()
        follow_up = FollowUpRecord(
            user_id=owner.id,
            exit_snapshot_id=snapshot.id,
            checkpoint="30D",
            scheduled_for=now - timedelta(seconds=1),
        )
        db.session.add(follow_up)
        db.session.flush()
        reminder = NotificationReminder(
            user_id=owner.id,
            title="Outcome follow-up",
            due_at=now - timedelta(seconds=1),
            data={"purpose": "OUTCOME_FOLLOWUP", "follow_up_id": follow_up.id},
        )
        db.session.add(reminder)
        db.session.commit()

        assert NotificationReminderWorker().run_once(now=now) == "delivered"
        db.session.refresh(reminder)
        db.session.refresh(follow_up)
        assert reminder.status == "DELIVERED"
        assert follow_up.status == "DUE"
        assert follow_up.sent_at == now
        assert Notification.query.filter_by(user_id=owner.id, kind="REMINDER").count() == 1


def test_outcome_reminder_is_cancelled_without_active_follow_up_consent(app):
    with app.app_context():
        owner = _user(username="outcome-worker-revoked")
        record_consent(owner.id, CATEGORY_OUTCOME_FOLLOWUP, given=True)
        record_consent(owner.id, CATEGORY_OUTCOME_FOLLOWUP, given=False)
        snapshot = ExitSnapshotRecord(
            user_id=owner.id,
            outcome_status="ACTIVE",
            source_kind="SELF_REPORTED",
            survey_version="outcome-v1",
        )
        db.session.add(snapshot)
        db.session.flush()
        now = datetime.utcnow()
        follow_up = FollowUpRecord(
            user_id=owner.id,
            exit_snapshot_id=snapshot.id,
            checkpoint="90D",
            scheduled_for=now - timedelta(seconds=1),
        )
        db.session.add(follow_up)
        db.session.flush()
        reminder = NotificationReminder(
            user_id=owner.id,
            title="Outcome follow-up",
            due_at=now - timedelta(seconds=1),
            data={"purpose": "OUTCOME_FOLLOWUP", "follow_up_id": follow_up.id},
        )
        db.session.add(reminder)
        db.session.commit()

        assert NotificationReminderWorker().run_once(now=now) == "cancelled"
        db.session.refresh(reminder)
        db.session.refresh(follow_up)
        assert reminder.status == "CANCELLED"
        assert follow_up.status == "CANCELLED"
        assert Notification.query.filter_by(user_id=owner.id, kind="REMINDER").count() == 0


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


def test_reminder_worker_locks_owner_before_reminder_mutations(
    app,
    monkeypatch,
):
    with app.app_context():
        owner = _user()
        reminder = NotificationReminder(
            user_id=owner.id,
            title="Lock order",
            due_at=datetime.utcnow() - timedelta(seconds=1),
        )
        db.session.add(reminder)
        db.session.commit()
        reminder_id = reminder.id
        events = []
        original_with_for_update = Query.with_for_update

        def track_owner_lock(user_ids):
            assert list(user_ids) == [owner.id]
            events.append("user")
            return [(owner.id, "hashed")]

        def track_dependent_lock(query, *args, **kwargs):
            events.append("reminder")
            return original_with_for_update(query, *args, **kwargs)

        monkeypatch.setattr(
            reminder_worker_module,
            "lock_user_rows_for_update",
            track_owner_lock,
        )
        monkeypatch.setattr(Query, "with_for_update", track_dependent_lock)

        now = datetime.utcnow()
        claimed, token = NotificationReminderWorker._claim_due(now)
        assert claimed.id == reminder_id
        assert events == ["user", "reminder"]

        events.clear()
        assert NotificationReminderWorker._record_delivery(
            reminder_id,
            token,
            now,
        ) == "delivered"
        assert events == ["user", "reminder"]


def test_reminder_worker_contains_claim_failures_without_logging_details(
    app,
    monkeypatch,
    caplog,
):
    attempts = 0

    def fail_once(_now):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise RuntimeError("private database detail")
        return None, None

    monkeypatch.setattr(
        NotificationReminderWorker,
        "_claim_due",
        staticmethod(fail_once),
    )

    with app.app_context(), caplog.at_level("WARNING"):
        worker = NotificationReminderWorker()
        assert worker.run_once() == "claim_failed"
        assert worker.run_once() == "idle"

    assert "error_type=RuntimeError" in caplog.text
    assert "private database detail" not in caplog.text


def test_reminder_worker_heartbeat_is_expiring_and_contains_no_founder_data():
    calls = []

    class Redis:
        def set(self, *args, **kwargs):
            calls.append((args, kwargs))
            return True

    worker = NotificationReminderWorker(redis_client=Redis())

    assert worker._publish_heartbeat() is True
    assert len(calls) == 1
    args, kwargs = calls[0]
    assert args[0] == REMINDER_WORKER_HEARTBEAT_KEY
    assert str(args[1]).isdigit()
    assert kwargs == {"ex": REMINDER_WORKER_HEARTBEAT_TTL_SECONDS}


def test_reminder_worker_heartbeat_failure_is_sanitized(caplog):
    class Redis:
        def set(self, *_args, **_kwargs):
            raise RuntimeError("redis://user:private-password@host/founder")

    with caplog.at_level("WARNING"):
        assert NotificationReminderWorker(redis_client=Redis())._publish_heartbeat() is False

    assert "error_type=RuntimeError" in caplog.text
    assert "private-password" not in caplog.text
    assert "founder" not in caplog.text


@pytest.mark.parametrize("emit_fails", (False, True), ids=("delivery", "failure"))
def test_reminder_worker_contains_post_claim_persistence_failures(
    app,
    monkeypatch,
    caplog,
    emit_fails,
):
    reminder = SimpleNamespace(
        id=7,
        user_id=9,
        title="Review evidence",
        body=None,
        data={},
        due_at=datetime(2099, 1, 1),
    )
    monkeypatch.setattr(
        NotificationReminderWorker,
        "_claim_due",
        staticmethod(lambda _now: (reminder, "claim-token")),
    )
    if emit_fails:
        monkeypatch.setattr(
            NotificationService,
            "emit",
            staticmethod(lambda *_args, **_kwargs: (_ for _ in ()).throw(
                RuntimeError("private delivery detail")
            )),
        )
        monkeypatch.setattr(
            NotificationReminderWorker,
            "_record_failure",
            staticmethod(lambda *_args: (_ for _ in ()).throw(
                RuntimeError("private failure persistence detail")
            )),
        )
    else:
        monkeypatch.setattr(
            NotificationService,
            "emit",
            staticmethod(lambda *_args, **_kwargs: (None, False)),
        )
        monkeypatch.setattr(
            NotificationReminderWorker,
            "_record_delivery",
            staticmethod(lambda *_args: (_ for _ in ()).throw(
                RuntimeError("private delivery persistence detail")
            )),
        )

    with app.app_context(), caplog.at_level("WARNING"):
        assert NotificationReminderWorker().run_once() == "persistence_failed"

    assert "error_type=RuntimeError" in caplog.text
    assert "private" not in caplog.text


def test_reminder_cursor_does_not_skip_when_prior_rows_are_delivered(
    app,
    client,
):
    with app.app_context():
        owner = _user()
        due_at = datetime(2099, 1, 1, 9, 0)
        reminders = [
            NotificationReminder(
                user_id=owner.id,
                title=f"Cursor reminder {index}",
                due_at=due_at + timedelta(minutes=index // 2),
            )
            for index in range(5)
        ]
        db.session.add_all(reminders)
        db.session.commit()
        expected_ids = [reminder.id for reminder in reminders]

    headers = {"Authorization": "Bearer reminder-owner-token"}
    first = client.get(
        "/api/v1/notifications/reminders?limit=2",
        headers=headers,
    )
    first_payload = first.get_json()
    assert first.status_code == 200
    assert [item["id"] for item in first_payload["reminders"]] == expected_ids[:2]
    cursor = first_payload["pagination"]["next_cursor"]
    assert cursor

    with app.app_context():
        for reminder_id in expected_ids[:2]:
            reminder = db.session.get(NotificationReminder, reminder_id)
            reminder.status = "DELIVERED"
            reminder.delivered_at = datetime.utcnow()
        db.session.commit()

    second = client.get(
        f"/api/v1/notifications/reminders?limit=2&cursor={cursor}",
        headers=headers,
    )
    assert second.status_code == 200
    assert [item["id"] for item in second.get_json()["reminders"]] == expected_ids[2:4]
    assert second.get_json()["pagination"] == {
        "limit": 2,
        "next_cursor": second.get_json()["pagination"]["next_cursor"],
    }
    assert second.get_json()["pagination"]["next_cursor"]


def test_reminder_cursor_requires_refresh_when_current_due_times_change(app, client):
    with app.app_context():
        owner = _user()
        initial_due = datetime(2099, 1, 1, 9, 0)
        reminders = [
            NotificationReminder(
                user_id=owner.id,
                title=f"Mutable reminder {index}",
                due_at=initial_due + timedelta(hours=index),
                status="FAILED" if index == 2 else "SCHEDULED",
            )
            for index in range(3)
        ]
        db.session.add_all(reminders)
        db.session.commit()
        expected_ids = [reminder.id for reminder in reminders]

    headers = {"Authorization": "Bearer reminder-owner-token"}
    first = client.get(
        "/api/v1/notifications/reminders?include_inactive=true&limit=1",
        headers=headers,
    ).get_json()
    assert [item["id"] for item in first["reminders"]] == expected_ids[:1]

    assert client.post(
        f"/api/v1/notifications/reminders/{expected_ids[2]}/retry",
        headers=headers,
    ).status_code == 200

    cursor = first["pagination"]["next_cursor"]
    stale = client.get(
        "/api/v1/notifications/reminders?include_inactive=true&limit=1"
        f"&cursor={cursor}",
        headers=headers,
    )
    assert stale.status_code == 409
    assert stale.get_json()["error_code"] == "REMINDER_CURSOR_STALE"

    refreshed = client.get(
        "/api/v1/notifications/reminders?include_inactive=true&limit=3",
        headers=headers,
    ).get_json()
    assert [item["id"] for item in refreshed["reminders"]] == [
        expected_ids[2],
        expected_ids[0],
        expected_ids[1],
    ]


def test_failed_reminder_is_visible_and_retryable_when_requested(app, client):
    with app.app_context():
        owner = _user()
        reminder = NotificationReminder(
            user_id=owner.id,
            title="Retry founder follow-up",
            due_at=datetime.utcnow() - timedelta(minutes=1),
            status="FAILED",
            attempt_count=3,
        )
        db.session.add(reminder)
        db.session.commit()
        reminder_id = reminder.id

    headers = {"Authorization": "Bearer reminder-owner-token"}
    hidden = client.get(
        "/api/v1/notifications/reminders",
        headers=headers,
    )
    visible = client.get(
        "/api/v1/notifications/reminders?include_failed=true",
        headers=headers,
    )
    retried = client.post(
        f"/api/v1/notifications/reminders/{reminder_id}/retry",
        headers=headers,
    )

    assert hidden.get_json()["reminders"] == []
    assert [item["id"] for item in visible.get_json()["reminders"]] == [
        reminder_id
    ]
    assert retried.status_code == 200
    assert retried.get_json()["reminder"]["status"] == "SCHEDULED"


@pytest.mark.parametrize(
    "query",
    (
        "cursor=not-a-cursor",
        "cursor=",
        "cursor=" + "x" * 257,
        "limit=0",
        "limit=101",
        "limit=two",
        "include_inactive=1",
        "include_failed=1",
        "limit=2&limit=3",
        "page=1",
        "per_page=50",
    ),
)
def test_reminder_cursor_contract_rejects_invalid_or_obsolete_inputs(
    app,
    client,
    query,
):
    with app.app_context():
        _user()
    response = client.get(
        f"/api/v1/notifications/reminders?{query}",
        headers={"Authorization": "Bearer reminder-owner-token"},
    )

    assert response.status_code == 400
    assert response.get_json()["error_code"] == "INVALID_REMINDER_CURSOR"


def test_reminder_cursor_never_crosses_owner_scope(app, client):
    with app.app_context():
        first_owner = _user()
        second_owner = _user("reminder-other", "reminder-other-token")
        for owner, prefix in ((first_owner, "first"), (second_owner, "second")):
            db.session.add_all((
                NotificationReminder(
                    user_id=owner.id,
                    title=f"{prefix} one",
                    due_at=datetime(2099, 1, 1, 9, 0),
                ),
                NotificationReminder(
                    user_id=owner.id,
                    title=f"{prefix} two",
                    due_at=datetime(2099, 1, 1, 10, 0),
                ),
            ))
        db.session.commit()

    first_page = client.get(
        "/api/v1/notifications/reminders?limit=1",
        headers={"Authorization": "Bearer reminder-owner-token"},
    ).get_json()
    other_page = client.get(
        "/api/v1/notifications/reminders?limit=10&cursor="
        + first_page["pagination"]["next_cursor"],
        headers={"Authorization": "Bearer reminder-other-token"},
    )

    assert other_page.status_code == 200
    assert all(
        item["title"].startswith("second")
        for item in other_page.get_json()["reminders"]
    )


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
