"""Owner-scoped notification persistence and idempotent state changes."""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timezone

from src.models.assessment import User, db
from src.models.notification import Notification, NotificationReminder
from src.utils.pagination import paginate_query

logger = logging.getLogger(__name__)
_RESERVED_RETENTION_DATA_FIELDS = frozenset({
    "legal_hold",
    "retention_hold_until",
})


class NotificationService:
    @staticmethod
    def emit(user_id: int, *, kind: str, title: str, body: str | None = None,
             data: dict | None = None, dedupe_key: str | None = None) -> tuple[Notification, bool]:
        if not user_id or not kind or not title:
            raise ValueError("user_id, kind, and title are required")
        data = data or {}
        dedupe_key = dedupe_key or NotificationService._dedupe_key(kind, title, body, data)
        if len(dedupe_key) > 255:
            raise ValueError("dedupe_key must be at most 255 characters")
        # Serialize emitters for one owner, so concurrent event retries both
        # observe the same durable record instead of racing the unique key.
        User.query.filter_by(id=user_id).with_for_update().first()
        existing = Notification.query.filter_by(user_id=user_id, dedupe_key=dedupe_key).first()
        if existing:
            return existing, False

        notification = Notification(
            user_id=user_id, kind=kind, title=title, body=body, data=data, dedupe_key=dedupe_key,
        )
        db.session.add(notification)
        db.session.commit()
        return notification, True

    @staticmethod
    def emit_safely(user_id: int, **kwargs) -> tuple[Notification | None, bool]:
        """Best-effort emitter for post-commit business events."""
        try:
            return NotificationService.emit(user_id, **kwargs)
        except Exception as exc:
            # The caller has already committed its business state. Reset only
            # this failed notification transaction and keep that operation live.
            db.session.rollback()
            logger.warning(
                "Notification persistence failed for user_id=%s (error_type=%s)",
                user_id,
                type(exc).__name__,
            )
            return None, False

    @staticmethod
    def list_for_user(user_id: int, *, include_dismissed: bool = False, unread_only: bool = False,
                      limit: int = 100) -> list[Notification]:
        query = Notification.query.filter_by(user_id=user_id)
        if not include_dismissed:
            query = query.filter(Notification.dismissed_at.is_(None))
        if unread_only:
            query = query.filter(Notification.read_at.is_(None))
        return query.order_by(Notification.created_at.desc(), Notification.id.desc()).limit(min(max(limit, 1), 100)).all()

    @staticmethod
    def list_page(
        user_id: int,
        *,
        include_dismissed: bool = False,
        unread_only: bool = False,
        limit: int = 25,
        before_id: int | None = None,
    ) -> tuple[list[Notification], int | None]:
        """Return one owner-scoped page and an opaque-enough numeric cursor."""
        query = Notification.query.filter_by(user_id=user_id)
        if not include_dismissed:
            query = query.filter(Notification.dismissed_at.is_(None))
        if unread_only:
            query = query.filter(Notification.read_at.is_(None))
        if before_id:
            query = query.filter(Notification.id < before_id)
        records = query.order_by(Notification.id.desc()).limit(min(max(limit, 1), 100) + 1).all()
        has_more = len(records) > limit
        records = records[:limit]
        return records, (records[-1].id if has_more and records else None)

    @staticmethod
    def schedule_reminder(
        user_id: int,
        *,
        title: str,
        due_at: datetime,
        body: str | None = None,
        data: dict | None = None,
        recurrence_seconds: int | None = None,
    ) -> NotificationReminder:
        if not user_id or not isinstance(title, str) or not title.strip():
            raise ValueError("A reminder title is required")
        if len(title.strip()) > 255 or (body is not None and len(body) > 10000):
            raise ValueError("Reminder text is too long")
        if not isinstance(due_at, datetime):
            raise ValueError("A valid due time is required")
        if due_at.tzinfo is not None:
            due_at = due_at.astimezone(timezone.utc).replace(tzinfo=None)
        if due_at <= datetime.utcnow():
            raise ValueError("Reminder due time must be in the future")
        if recurrence_seconds is not None and (
            not isinstance(recurrence_seconds, int) or isinstance(recurrence_seconds, bool)
            or not 60 <= recurrence_seconds <= 366 * 24 * 60 * 60
        ):
            raise ValueError("Reminder recurrence must be between one minute and one year")
        if data is not None and not isinstance(data, dict):
            raise ValueError("Reminder data must be an object")
        if data is not None and _RESERVED_RETENTION_DATA_FIELDS.intersection(data):
            raise ValueError("Reminder data contains reserved retention fields")
        try:
            json.dumps(data or {})
        except (TypeError, ValueError) as exc:
            raise ValueError("Reminder data must be JSON serializable") from exc
        reminder = NotificationReminder(
            user_id=user_id,
            title=title.strip(),
            body=body,
            data=data or {},
            due_at=due_at,
            recurrence_seconds=recurrence_seconds,
        )
        db.session.add(reminder)
        db.session.commit()
        return reminder

    @staticmethod
    def list_reminders(user_id: int, *, include_inactive: bool = False, limit: int = 50) -> list[NotificationReminder]:
        query = NotificationReminder.query.filter_by(user_id=user_id)
        if not include_inactive:
            query = query.filter(NotificationReminder.status.in_(("SCHEDULED", "PROCESSING")))
        return query.order_by(NotificationReminder.due_at.asc(), NotificationReminder.id.asc()).limit(min(max(limit, 1), 100)).all()

    @staticmethod
    def list_reminders_page(
        user_id: int,
        *,
        include_inactive: bool = False,
        page: int = 1,
        per_page: int = 50,
    ) -> tuple[list[NotificationReminder], dict]:
        query = NotificationReminder.query.filter_by(user_id=user_id)
        if not include_inactive:
            query = query.filter(NotificationReminder.status.in_(("SCHEDULED", "PROCESSING")))
        return paginate_query(
            query.order_by(NotificationReminder.due_at.asc(), NotificationReminder.id.asc()),
            page=page,
            per_page=per_page,
        )

    @staticmethod
    def cancel_reminder(user_id: int, reminder_id: int) -> NotificationReminder | None:
        reminder = NotificationReminder.query.filter_by(id=reminder_id, user_id=user_id).with_for_update().first()
        if not reminder:
            return None
        if reminder.status == "PROCESSING":
            raise ValueError("Reminder is already being delivered")
        if reminder.status != "SCHEDULED":
            return reminder
        reminder.status = "CANCELLED"
        reminder.cancelled_at = datetime.utcnow()
        db.session.commit()
        return reminder

    @staticmethod
    def retry_reminder(user_id: int, reminder_id: int) -> NotificationReminder | None:
        reminder = NotificationReminder.query.filter_by(id=reminder_id, user_id=user_id).with_for_update().first()
        if not reminder:
            return None
        if reminder.status != "FAILED":
            raise ValueError("Only failed reminders can be retried")
        reminder.status = "SCHEDULED"
        reminder.attempt_count = 0
        reminder.last_error = None
        reminder.due_at = datetime.utcnow()
        db.session.commit()
        return reminder

    @staticmethod
    def mark_read(user_id: int, notification_id: int) -> Notification | None:
        notification = Notification.query.filter_by(id=notification_id, user_id=user_id).first()
        if not notification:
            return None
        if notification.read_at is None:
            notification.read_at = datetime.utcnow()
            db.session.commit()
        return notification

    @staticmethod
    def dismiss(user_id: int, notification_id: int) -> Notification | None:
        notification = Notification.query.filter_by(id=notification_id, user_id=user_id).first()
        if not notification:
            return None
        changed = False
        if notification.read_at is None:
            notification.read_at = datetime.utcnow()
            changed = True
        if notification.dismissed_at is None:
            notification.dismissed_at = datetime.utcnow()
            changed = True
        if changed:
            db.session.commit()
        return notification

    @staticmethod
    def _dedupe_key(kind: str, title: str, body: str | None, data: dict) -> str:
        payload = json.dumps({"kind": kind, "title": title, "body": body, "data": data}, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()
