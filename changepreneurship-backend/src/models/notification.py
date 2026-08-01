"""Durable, owner-scoped in-app notifications."""
from datetime import datetime

from src.models.assessment import db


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
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "read_at": self.read_at.isoformat() if self.read_at else None,
            "dismissed_at": self.dismissed_at.isoformat() if self.dismissed_at else None,
            "is_read": self.read_at is not None,
            "is_dismissed": self.dismissed_at is not None,
        }


class NotificationReminder(db.Model):
    """A durable in-app reminder schedule, delivered by the reminder worker."""

    __tablename__ = "notification_reminder"
    __table_args__ = (
        db.CheckConstraint(
            "status IN ('SCHEDULED', 'PROCESSING', 'DELIVERED', 'FAILED', 'CANCELLED')",
            name="ck_notification_reminder_status",
        ),
        db.CheckConstraint(
            "recurrence_seconds IS NULL OR recurrence_seconds > 0",
            name="ck_notification_reminder_recurrence",
        ),
        db.Index("ix_notification_reminder_due", "status", "due_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(255), nullable=False)
    body = db.Column(db.Text, nullable=True)
    data = db.Column(db.JSON, nullable=True)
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
            "due_at": self.due_at.isoformat() if self.due_at else None,
            "recurrence_seconds": self.recurrence_seconds,
            "status": self.status,
            "attempt_count": self.attempt_count,
            "delivered_at": self.delivered_at.isoformat() if self.delivered_at else None,
            "cancelled_at": self.cancelled_at.isoformat() if self.cancelled_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
