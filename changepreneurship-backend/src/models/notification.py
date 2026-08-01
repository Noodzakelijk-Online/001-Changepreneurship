"""Durable, owner-scoped in-app notifications."""
import hashlib
from datetime import datetime, timezone
from uuid import uuid4

from src.models.assessment import db


def _utc_isoformat(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    else:
        value = value.astimezone(timezone.utc)
    return value.isoformat().replace("+00:00", "Z")


class Notification(db.Model):
    __tablename__ = "notification"
    __table_args__ = (
        db.UniqueConstraint("user_id", "dedupe_key", name="uq_notification_user_dedupe_key"),
        db.Index("ix_notification_user_created_at", "user_id", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False)
    kind = db.Column(db.String(80), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    body = db.Column(db.Text, nullable=True)
    data = db.Column(db.JSON, nullable=True)
    dedupe_key = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    read_at = db.Column(db.DateTime, nullable=True)
    dismissed_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "kind": self.kind,
            "title": self.title,
            "body": self.body,
            "data": self.data or {},
            "created_at": _utc_isoformat(self.created_at),
            "read_at": _utc_isoformat(self.read_at),
            "dismissed_at": _utc_isoformat(self.dismissed_at),
            "is_read": self.read_at is not None,
            "is_dismissed": self.dismissed_at is not None,
        }


class NotificationReminder(db.Model):
    """A durable in-app reminder schedule, delivered by the reminder worker."""

    __tablename__ = "notification_reminder"
    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "operation_id",
            name="uq_notification_reminder_user_operation",
        ),
        db.CheckConstraint(
            "status IN ('SCHEDULED', 'PROCESSING', 'DELIVERED', 'FAILED', 'CANCELLED')",
            name="ck_notification_reminder_status",
        ),
        db.CheckConstraint(
            "recurrence_seconds IS NULL OR recurrence_seconds > 0",
            name="ck_notification_reminder_recurrence",
        ),
        db.Index("ix_notification_reminder_due", "status", "due_at"),
        db.Index(
            "ix_notification_reminder_user_due_id_status",
            "user_id",
            "due_at",
            "id",
            "status",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(255), nullable=False)
    body = db.Column(db.Text, nullable=True)
    data = db.Column(db.JSON, nullable=True)
    operation_id = db.Column(
        db.String(36),
        nullable=False,
        default=lambda: str(uuid4()),
    )
    request_fingerprint = db.Column(
        db.String(64),
        nullable=False,
        default=lambda: hashlib.sha256(uuid4().bytes).hexdigest(),
    )
    due_at = db.Column(db.DateTime, nullable=False)
    recurrence_seconds = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="SCHEDULED")
    attempt_count = db.Column(db.Integer, nullable=False, default=0)
    last_error = db.Column(db.String(300), nullable=True)
    claim_token = db.Column(db.String(64), nullable=True)
    claimed_at = db.Column(db.DateTime, nullable=True)
    delivered_at = db.Column(db.DateTime, nullable=True)
    cancelled_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "body": self.body,
            "data": self.data or {},
            "operation_id": self.operation_id,
            "due_at": _utc_isoformat(self.due_at),
            "recurrence_seconds": self.recurrence_seconds,
            "status": self.status,
            "attempt_count": self.attempt_count,
            "delivered_at": _utc_isoformat(self.delivered_at),
            "cancelled_at": _utc_isoformat(self.cancelled_at),
            "created_at": _utc_isoformat(self.created_at),
        }
