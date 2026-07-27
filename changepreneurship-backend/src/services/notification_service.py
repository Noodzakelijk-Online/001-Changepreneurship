"""Owner-scoped notification persistence and idempotent state changes."""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime

from src.models.assessment import User, db
from src.models.notification import Notification

logger = logging.getLogger(__name__)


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
        except Exception:
            # The caller has already committed its business state. Reset only
            # this failed notification transaction and keep that operation live.
            db.session.rollback()
            logger.warning("Notification persistence failed for user_id=%s", user_id, exc_info=True)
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
