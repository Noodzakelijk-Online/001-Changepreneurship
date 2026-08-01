"""Owner-scoped notification persistence and idempotent state changes."""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import logging
from datetime import datetime, timezone
from uuid import RFC_4122, UUID

from sqlalchemy import and_, func, or_
from sqlalchemy.exc import IntegrityError

from src.models.assessment import User, db, lock_user_rows_for_update
from src.models.notification import Notification, NotificationReminder
from src.models.owner_audit_event import OwnerAuditEvent
from src.services.owner_audit_service import record_owner_event

logger = logging.getLogger(__name__)
MAX_REMINDER_DATA_BYTES = 32 * 1024
MAX_REMINDER_DATA_DEPTH = 8
MAX_REMINDER_DATA_ITEMS = 100
MAX_REMINDER_CURSOR_LENGTH = 256
_MAX_REMINDER_CURSOR_BYTES = 128
_RESERVED_RETENTION_DATA_FIELDS = frozenset({
    "legal_hold",
    "retention_hold_until",
})


class ReminderOperationConflict(ValueError):
    """One owner reused an operation ID for different reminder data."""


class ReminderCursorStale(ValueError):
    """Reminder state changed after a cursor's first page was read."""


def _utcnow() -> datetime:
    return datetime.utcnow()


def _validate_reminder_data(data: dict) -> str:
    item_count = 0
    containers = [(data, 1)]
    while containers:
        value, depth = containers.pop()
        if depth > MAX_REMINDER_DATA_DEPTH:
            raise ValueError("Reminder data is too deeply nested")
        if isinstance(value, dict):
            item_count += len(value)
            children = value.values()
        else:
            item_count += len(value)
            children = value
        if item_count > MAX_REMINDER_DATA_ITEMS:
            raise ValueError("Reminder data contains too many items")
        containers.extend(
            (child, depth + 1)
            for child in children
            if isinstance(child, (dict, list, tuple))
        )

    try:
        serialized = json.dumps(
            data,
            allow_nan=False,
            separators=(",", ":"),
            sort_keys=True,
        )
    except (TypeError, ValueError, RecursionError) as exc:
        raise ValueError("Reminder data must be JSON serializable") from exc
    if len(serialized.encode("utf-8")) > MAX_REMINDER_DATA_BYTES:
        raise ValueError("Reminder data is too large")
    return serialized


def _normalize_operation_id(value) -> str:
    if not isinstance(value, str) or len(value) != 36:
        raise ValueError("operation_id must be a canonical UUID")
    try:
        parsed = UUID(value)
    except (AttributeError, ValueError) as exc:
        raise ValueError("operation_id must be a canonical UUID") from exc
    normalized = str(parsed)
    if (
        value.lower() != normalized
        or parsed.int == 0
        or parsed.variant != RFC_4122
        or parsed.version is None
    ):
        raise ValueError("operation_id must be a canonical UUID")
    return normalized


def _reminder_request_fingerprint(
    *,
    title: str,
    body: str | None,
    serialized_data: str,
    due_at: datetime,
    recurrence_seconds: int | None,
) -> str:
    payload = json.dumps(
        {
            "body": body,
            "data": json.loads(serialized_data),
            "due_at": due_at.isoformat(timespec="microseconds"),
            "recurrence_seconds": recurrence_seconds,
            "title": title,
        },
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _encode_reminder_cursor(
    due_at: datetime,
    reminder_id: int,
    revision: int,
    *,
    include_inactive: bool,
    include_failed: bool,
) -> str:
    payload = json.dumps(
        [
            2,
            due_at.isoformat(timespec="microseconds"),
            reminder_id,
            revision,
            include_inactive,
            include_failed,
        ],
        separators=(",", ":"),
    ).encode("ascii")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def _decode_reminder_cursor(
    cursor: str,
) -> tuple[datetime, int, int, bool, bool]:
    if (
        not isinstance(cursor, str)
        or not cursor
        or len(cursor) > MAX_REMINDER_CURSOR_LENGTH
    ):
        raise ValueError("Reminder cursor is invalid")
    try:
        padding = "=" * (-len(cursor) % 4)
        raw = base64.b64decode(
            cursor + padding,
            altchars=b"-_",
            validate=True,
        )
        if len(raw) > _MAX_REMINDER_CURSOR_BYTES:
            raise ValueError
        decoded = json.loads(raw.decode("ascii"))
        if not isinstance(decoded, list) or len(decoded) != 6:
            raise ValueError
        version, due_value, reminder_id, revision, include_inactive, include_failed = decoded
        due_at = datetime.fromisoformat(due_value)
        if (
            version != 2
            or due_at.tzinfo is not None
            or type(reminder_id) is not int
            or reminder_id <= 0
            or type(revision) is not int
            or revision < 0
            or type(include_inactive) is not bool
            or type(include_failed) is not bool
            or _encode_reminder_cursor(
                due_at,
                reminder_id,
                revision,
                include_inactive=include_inactive,
                include_failed=include_failed,
            ) != cursor
        ):
            raise ValueError
    except (
        binascii.Error,
        json.JSONDecodeError,
        TypeError,
        UnicodeError,
        ValueError,
    ) as exc:
        raise ValueError("Reminder cursor is invalid") from exc
    return due_at, reminder_id, revision, include_inactive, include_failed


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
        db.session.flush()
        record_owner_event(
            user_id=user_id,
            event_type="notification.created",
            resource_type="notification",
            resource_id=notification.id,
            actor_kind="SYSTEM",
            correlation_key=dedupe_key,
            metadata={"status": "ACTIVE"},
        )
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
        operation_id: str,
        title: str,
        due_at: datetime,
        body: str | None = None,
        data: dict | None = None,
        recurrence_seconds: int | None = None,
    ) -> tuple[NotificationReminder, bool]:
        operation_id = _normalize_operation_id(operation_id)
        if not user_id or not isinstance(title, str) or not title.strip():
            raise ValueError("A reminder title is required")
        title = title.strip()
        if body is not None and not isinstance(body, str):
            raise ValueError("Reminder body must be text")
        if (
            len(title) > 255
            or (isinstance(body, str) and len(body) > 10000)
        ):
            raise ValueError("Reminder text is too long")
        if not isinstance(due_at, datetime):
            raise ValueError("A valid due time is required")
        if due_at.tzinfo is not None:
            due_at = due_at.astimezone(timezone.utc).replace(tzinfo=None)
        if recurrence_seconds is not None and (
            not isinstance(recurrence_seconds, int) or isinstance(recurrence_seconds, bool)
            or not 60 <= recurrence_seconds <= 366 * 24 * 60 * 60
        ):
            raise ValueError("Reminder recurrence must be between one minute and one year")
        if data is None:
            data = {}
        elif not isinstance(data, dict):
            raise ValueError("Reminder data must be an object")
        if _RESERVED_RETENTION_DATA_FIELDS.intersection(data):
            raise ValueError("Reminder data contains reserved retention fields")
        serialized_data = _validate_reminder_data(data)
        request_fingerprint = _reminder_request_fingerprint(
            title=title,
            body=body,
            serialized_data=serialized_data,
            due_at=due_at,
            recurrence_seconds=recurrence_seconds,
        )

        if not lock_user_rows_for_update([user_id]):
            raise ValueError("A valid reminder owner is required")
        existing = NotificationReminder.query.filter_by(
            user_id=user_id,
            operation_id=operation_id,
        ).first()
        if existing:
            if hmac.compare_digest(
                existing.request_fingerprint,
                request_fingerprint,
            ):
                return existing, False
            raise ReminderOperationConflict(
                "Reminder operation ID was already used for different reminder data"
            )
        if due_at <= _utcnow():
            raise ValueError("Reminder due time must be in the future")

        reminder = NotificationReminder(
            user_id=user_id,
            operation_id=operation_id,
            request_fingerprint=request_fingerprint,
            title=title,
            body=body,
            data=data,
            due_at=due_at,
            recurrence_seconds=recurrence_seconds,
        )
        try:
            db.session.add(reminder)
            db.session.flush()
            record_owner_event(
                user_id=user_id,
                event_type="reminder.created",
                resource_type="notification_reminder",
                resource_id=reminder.id,
                correlation_key=operation_id,
                metadata={"status": "SCHEDULED"},
            )
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            existing = NotificationReminder.query.filter_by(
                user_id=user_id,
                operation_id=operation_id,
            ).first()
            if not existing:
                raise
            if hmac.compare_digest(
                existing.request_fingerprint,
                request_fingerprint,
            ):
                return existing, False
            raise ReminderOperationConflict(
                "Reminder operation ID was already used for different reminder data"
            )
        return reminder, True

    @staticmethod
    def list_reminders(
        user_id: int,
        *,
        include_inactive: bool = False,
        include_failed: bool = False,
        limit: int = 50,
    ) -> list[NotificationReminder]:
        query = NotificationReminder.query.filter_by(user_id=user_id)
        if not include_inactive:
            statuses = ["SCHEDULED", "PROCESSING"]
            if include_failed:
                statuses.append("FAILED")
            query = query.filter(NotificationReminder.status.in_(statuses))
        return query.order_by(NotificationReminder.due_at.asc(), NotificationReminder.id.asc()).limit(min(max(limit, 1), 100)).all()

    @staticmethod
    def list_reminders_page(
        user_id: int,
        *,
        include_inactive: bool = False,
        include_failed: bool = False,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[NotificationReminder], dict]:
        cursor_due_at = None
        cursor_id = None
        cursor_revision = None
        if cursor is not None:
            (
                cursor_due_at,
                cursor_id,
                cursor_revision,
                cursor_include_inactive,
                cursor_include_failed,
            ) = _decode_reminder_cursor(cursor)
            if (
                cursor_include_inactive != include_inactive
                or cursor_include_failed != include_failed
            ):
                raise ValueError("Reminder cursor does not match its filters")
        if not lock_user_rows_for_update([user_id]):
            raise ValueError("A valid reminder owner is required")
        current_revision = (
            db.session.query(func.max(OwnerAuditEvent.id))
            .filter_by(
                user_id=user_id,
                resource_type="notification_reminder",
            )
            .scalar()
            or 0
        )
        if cursor_revision is not None and cursor_revision != current_revision:
            raise ReminderCursorStale("Reminder state changed during pagination")

        query = NotificationReminder.query.filter_by(user_id=user_id)
        if not include_inactive:
            statuses = ["SCHEDULED", "PROCESSING"]
            if include_failed:
                statuses.append("FAILED")
            query = query.filter(NotificationReminder.status.in_(statuses))
        if cursor is not None:
            query = query.filter(or_(
                NotificationReminder.due_at > cursor_due_at,
                and_(
                    NotificationReminder.due_at == cursor_due_at,
                    NotificationReminder.id > cursor_id,
                ),
            ))
        records = (
            query
            .order_by(
                NotificationReminder.due_at.asc(),
                NotificationReminder.id.asc(),
            )
            .limit(limit + 1)
            .all()
        )
        has_more = len(records) > limit
        records = records[:limit]
        next_cursor = (
            _encode_reminder_cursor(
                records[-1].due_at,
                records[-1].id,
                current_revision,
                include_inactive=include_inactive,
                include_failed=include_failed,
            )
            if has_more and records
            else None
        )
        return records, {"limit": limit, "next_cursor": next_cursor}

    @staticmethod
    def cancel_reminder(user_id: int, reminder_id: int) -> NotificationReminder | None:
        lock_user_rows_for_update([user_id])
        reminder = (
            NotificationReminder.query
            .filter_by(id=reminder_id, user_id=user_id)
            .populate_existing()
            .with_for_update()
            .first()
        )
        if not reminder:
            return None
        if reminder.status == "PROCESSING":
            raise ValueError("Reminder is already being delivered")
        if reminder.status != "SCHEDULED":
            return reminder
        reminder.status = "CANCELLED"
        reminder.cancelled_at = datetime.utcnow()
        record_owner_event(
            user_id=user_id,
            event_type="reminder.cancelled",
            resource_type="notification_reminder",
            resource_id=reminder.id,
            metadata={"status": "CANCELLED"},
        )
        db.session.commit()
        return reminder

    @staticmethod
    def retry_reminder(user_id: int, reminder_id: int) -> NotificationReminder | None:
        lock_user_rows_for_update([user_id])
        reminder = (
            NotificationReminder.query
            .filter_by(id=reminder_id, user_id=user_id)
            .populate_existing()
            .with_for_update()
            .first()
        )
        if not reminder:
            return None
        if reminder.status != "FAILED":
            raise ValueError("Only failed reminders can be retried")
        reminder.status = "SCHEDULED"
        reminder.attempt_count = 0
        reminder.last_error = None
        reminder.due_at = datetime.utcnow()
        record_owner_event(
            user_id=user_id,
            event_type="reminder.retried",
            resource_type="notification_reminder",
            resource_id=reminder.id,
            metadata={"status": "SCHEDULED"},
        )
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
            record_owner_event(
                user_id=user_id,
                event_type="notification.dismissed",
                resource_type="notification",
                resource_id=notification.id,
                metadata={"status": "DISMISSED"},
            )
            db.session.commit()
        return notification

    @staticmethod
    def _dedupe_key(kind: str, title: str, body: str | None, data: dict) -> str:
        payload = json.dumps({"kind": kind, "title": title, "body": body, "data": data}, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()
