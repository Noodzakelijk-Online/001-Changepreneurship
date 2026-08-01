"""Recoverable worker for scheduled in-app notification reminders.

Run ``python -m src.services.notification_reminder_worker --once`` from the
same deployment that runs the backend.  Claims are durable and expire, so a
process loss cannot leave a reminder permanently stuck.
"""
from __future__ import annotations

import argparse
import logging
import time
from datetime import datetime, timedelta
from secrets import token_hex

from sqlalchemy import and_, or_

from src.models.assessment import db
from src.models.notification import NotificationReminder
from src.services.notification_service import NotificationService

logger = logging.getLogger(__name__)

CLAIM_LEASE = timedelta(minutes=5)
MAX_DELIVERY_ATTEMPTS = 3
RETRY_DELAYS = (timedelta(minutes=1), timedelta(minutes=5), timedelta(minutes=15))


class NotificationReminderWorker:
    """Deliver one due reminder at a time with a lease and bounded retry."""

    def run_once(self, *, now: datetime | None = None) -> str:
        now = now or datetime.utcnow()
        reminder, token = self._claim_due(now)
        if reminder is None:
            return "idle"

        try:
            NotificationService.emit(
                reminder.user_id,
                kind="REMINDER",
                title=reminder.title,
                body=reminder.body,
                data={**(reminder.data or {}), "reminder_id": reminder.id},
                dedupe_key=f"reminder:{reminder.id}:{reminder.due_at.isoformat()}",
            )
        except Exception as exc:
            db.session.rollback()
            return self._record_failure(reminder.id, token, now, exc)
        return self._record_delivery(reminder.id, token, now)

    @staticmethod
    def _claim_due(now: datetime) -> tuple[NotificationReminder | None, str | None]:
        stale_before = now - CLAIM_LEASE
        reminder = (
            NotificationReminder.query.filter(
                or_(
                    and_(NotificationReminder.status == "SCHEDULED", NotificationReminder.due_at <= now),
                    and_(NotificationReminder.status == "PROCESSING", NotificationReminder.claimed_at < stale_before),
                )
            )
            .order_by(NotificationReminder.due_at.asc(), NotificationReminder.id.asc())
            .with_for_update()
            .first()
        )
        if reminder is None:
            return None, None
        token = token_hex(16)
        reminder.status = "PROCESSING"
        reminder.claim_token = token
        reminder.claimed_at = now
        db.session.commit()
        return reminder, token

    @staticmethod
    def _record_delivery(reminder_id: int, token: str, now: datetime) -> str:
        reminder = NotificationReminder.query.filter_by(
            id=reminder_id, status="PROCESSING", claim_token=token,
        ).with_for_update().first()
        if reminder is None:
            return "cancelled"
        reminder.delivered_at = now
        reminder.attempt_count = 0
        reminder.last_error = None
        reminder.claim_token = None
        reminder.claimed_at = None
        if reminder.recurrence_seconds:
            elapsed = max(0, int((now - reminder.due_at).total_seconds()))
            steps = elapsed // reminder.recurrence_seconds + 1
            reminder.due_at = reminder.due_at + timedelta(seconds=steps * reminder.recurrence_seconds)
            reminder.status = "SCHEDULED"
            result = "rescheduled"
        else:
            reminder.status = "DELIVERED"
            result = "delivered"
        db.session.commit()
        return result

    @staticmethod
    def _record_failure(reminder_id: int, token: str, now: datetime, exc: Exception) -> str:
        reminder = NotificationReminder.query.filter_by(
            id=reminder_id, status="PROCESSING", claim_token=token,
        ).with_for_update().first()
        if reminder is None:
            return "cancelled"
        reminder.attempt_count += 1
        reminder.last_error = type(exc).__name__
        reminder.claim_token = None
        reminder.claimed_at = None
        if reminder.attempt_count >= MAX_DELIVERY_ATTEMPTS:
            reminder.status = "FAILED"
            result = "failed"
        else:
            reminder.status = "SCHEDULED"
            reminder.due_at = now + RETRY_DELAYS[reminder.attempt_count - 1]
            result = "retried"
        db.session.commit()
        logger.warning(
            "Notification reminder %s delivery %s (error_type=%s)",
            reminder_id,
            result,
            type(exc).__name__,
        )
        return result

    def run_forever(self, *, poll_seconds: float = 5.0) -> None:
        while True:
            if self.run_once() == "idle":
                time.sleep(poll_seconds)


def main() -> None:
    parser = argparse.ArgumentParser(description="Deliver scheduled in-app reminders")
    parser.add_argument("--once", action="store_true", help="Process at most one due reminder")
    parser.add_argument("--poll-seconds", type=float, default=5.0)
    args = parser.parse_args()
    from src.main import app

    with app.app_context():
        worker = NotificationReminderWorker()
        if args.once:
            print(worker.run_once())
        else:
            worker.run_forever(poll_seconds=max(args.poll_seconds, 0.1))


if __name__ == "__main__":
    main()
