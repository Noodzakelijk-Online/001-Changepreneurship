from datetime import datetime, timedelta, timezone

from src.models.assessment import User, UserSession, db
from src.models.data_consent_log import DataConsentLog
from src.models.notification import NotificationReminder
from src.models.sandbox_receipt import SandboxReceipt
from src.models.vos_records import DecisionRecord
from src.utils.pagination import page_args


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _user(name):
    user = User(
        username=name,
        email=f"{name}@example.test",
        password_hash="hashed",
    )
    db.session.add(user)
    db.session.flush()
    token = f"{name}-token"
    db.session.add(UserSession(
        user_id=user.id,
        session_token=token,
        expires_at=_utcnow() + timedelta(hours=1),
    ))
    return user, {"Authorization": f"Bearer {token}"}


def test_page_args_preserve_defaults_and_bound_requested_page_sizes():
    assert page_args({}, default_per_page=50) == (1, 50)
    assert page_args(
        {"page": "invalid", "per_page": "invalid"},
        default_per_page=50,
    ) == (1, 50)
    assert page_args({"page": "-4", "per_page": "0"}, default_per_page=50) == (1, 1)
    assert page_args({"page": "2", "limit": "500"}, default_per_page=50) == (2, 100)


def test_reminder_pages_expose_records_beyond_the_legacy_50_row_cap(app, client):
    tied_due_at = _utcnow() + timedelta(days=1)
    with app.app_context():
        owner, headers = _user("reminder-page-owner")
        other, _other_headers = _user("reminder-page-other")
        rows = [
            NotificationReminder(
                user_id=owner.id,
                title=f"Reminder {index}",
                due_at=tied_due_at,
                status="SCHEDULED",
            )
            for index in range(51)
        ]
        db.session.add_all(rows + [
            NotificationReminder(
                user_id=owner.id,
                title="Inactive owner reminder",
                due_at=tied_due_at,
                status="CANCELLED",
            ),
            NotificationReminder(
                user_id=other.id,
                title="Other owner",
                due_at=tied_due_at,
                status="SCHEDULED",
            ),
        ])
        db.session.commit()
        expected_ids = [row.id for row in rows]

    first = client.get("/api/v1/notifications/reminders", headers=headers)
    assert first.status_code == 200
    assert [row["id"] for row in first.json["reminders"]] == expected_ids[:50]
    assert first.json["pagination"]["limit"] == 50
    next_cursor = first.json["pagination"]["next_cursor"]
    assert isinstance(next_cursor, str)

    second = client.get(
        "/api/v1/notifications/reminders",
        headers=headers,
        query_string={"cursor": next_cursor},
    )
    assert [row["id"] for row in second.json["reminders"]] == expected_ids[50:]
    assert second.json["pagination"] == {"limit": 50, "next_cursor": None}

    with_inactive = client.get(
        "/api/v1/notifications/reminders",
        headers=headers,
        query_string={"include_inactive": "true", "limit": 100},
    )
    assert len(with_inactive.json["reminders"]) == 52
    assert with_inactive.json["pagination"] == {
        "limit": 100,
        "next_cursor": None,
    }


def test_consent_log_pages_expose_records_beyond_the_legacy_50_row_cap(app, client):
    tied_at = datetime(2026, 1, 1)
    with app.app_context():
        owner, headers = _user("consent-page-owner")
        other, _other_headers = _user("consent-page-other")
        rows = [
            DataConsentLog(
                user_id=owner.id,
                data_category="ASSESSMENT_DATA",
                consent_given=index % 2 == 0,
                consented_at=tied_at,
            )
            for index in range(51)
        ]
        db.session.add_all(rows + [
            DataConsentLog(
                user_id=other.id,
                data_category="ASSESSMENT_DATA",
                consent_given=True,
                consented_at=tied_at,
            ),
        ])
        db.session.commit()
        expected_ids = sorted((row.id for row in rows), reverse=True)

    first = client.get("/api/v1/consent/log", headers=headers)
    assert first.status_code == 200
    assert [row["id"] for row in first.json["log"]] == expected_ids[:50]
    assert first.json["pagination"]["total"] == 51
    assert first.json["pagination"]["has_next"] is True

    second = client.get("/api/v1/consent/log?page=2", headers=headers)
    assert [row["id"] for row in second.json["log"]] == expected_ids[50:]


def test_pending_impact_pages_expose_records_beyond_the_legacy_10_row_cap(app, client):
    tied_at = datetime(2026, 1, 1)
    with app.app_context():
        owner, headers = _user("impact-page-owner")
        other, _other_headers = _user("impact-page-other")
        rows = [
            DecisionRecord(
                user_id=owner.id,
                decision_text=f"Impact {index}",
                decision_type="CHANGE_IMPACT",
                status="OPEN",
                created_at=tied_at,
            )
            for index in range(11)
        ]
        db.session.add_all(rows + [
            DecisionRecord(
                user_id=owner.id,
                decision_text="Already acknowledged",
                decision_type="CHANGE_IMPACT",
                status="MADE",
                created_at=tied_at,
            ),
            DecisionRecord(
                user_id=other.id,
                decision_text="Other owner",
                decision_type="CHANGE_IMPACT",
                status="OPEN",
                created_at=tied_at,
            ),
        ])
        db.session.commit()
        expected_ids = sorted((row.id for row in rows), reverse=True)

    first = client.get("/api/v1/venture/pending-impacts", headers=headers)
    assert first.status_code == 200
    assert [row["id"] for row in first.json["impacts"]] == expected_ids[:10]
    assert first.json["count"] == 10
    assert first.json["pagination"]["total"] == 11

    second = client.get("/api/v1/venture/pending-impacts?page=2", headers=headers)
    assert [row["id"] for row in second.json["impacts"]] == expected_ids[10:]
    assert second.json["count"] == 1


def test_sandbox_receipt_pages_expose_records_beyond_the_legacy_50_row_cap(app, client):
    tied_at = datetime(2026, 1, 1)
    with app.app_context():
        owner, headers = _user("receipt-page-owner")
        other, _other_headers = _user("receipt-page-other")
        rows = [
            SandboxReceipt(
                request_id=f"request-{index}",
                receipt_id=f"receipt-{index}",
                user_id=owner.id,
                payload={},
                received_at=tied_at,
            )
            for index in range(51)
        ]
        db.session.add_all(rows + [
            SandboxReceipt(
                request_id="other-request",
                receipt_id="other-receipt",
                user_id=other.id,
                payload={},
                received_at=tied_at,
            ),
        ])
        db.session.commit()
        expected_ids = sorted((row.id for row in rows), reverse=True)

    first = client.get("/api/v1/sandbox/receipts", headers=headers)
    assert first.status_code == 200
    assert [row["id"] for row in first.json["receipts"]] == expected_ids[:50]
    assert first.json["pagination"]["total"] == 51
    assert first.json["pagination"]["has_next"] is True

    second = client.get("/api/v1/sandbox/receipts?page=2", headers=headers)
    assert [row["id"] for row in second.json["receipts"]] == expected_ids[50:]
