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

from src.models.assessment import db, lock_user_rows_for_update
from src.models.data_consent_log import CATEGORY_OUTCOME_FOLLOWUP, get_user_consent_status
from src.models.notification import NotificationReminder
from src.models.venture_outcomes import FollowUpRecord
from src.services.owner_audit_service import record_owner_event
from src.services.notification_service import NotificationService
from src.utils.redis_client import get_redis_client

logger = logging.getLogger(__name__)

CLAIM_LEASE = timedelta(minutes=5)
MAX_DELIVERY_ATTEMPTS = 3
MAX_CLAIM_CONTENTION_RETRIES = 8
RETRY_DELAYS = (timedelta(minutes=1), timedelta(minutes=5), timedelta(minutes=15))
REMINDER_WORKER_HEARTBEAT_KEY = (
    "changepreneurship:notification_reminder_worker_heartbeat"
)
REMINDER_WORKER_HEARTBEAT_TTL_SECONDS = 30


def _rollback_after_error() -> None:
    try:
        db.session.rollback()
    except Exception as exc:
        logger.warning(
            "Notification reminder rollback failed (error_type=%s)",
            type(exc).__name__,
        )


class NotificationReminderWorker:
    """Deliver one due reminder at a time with a lease and bounded retry."""

    def __init__(self, redis_client=None):
        self._redis = redis_client

    def _publish_heartbeat(self) -> bool:
        """Publish an expiring liveness marker without exposing connection data."""
        try:
            if self._redis is None:
                self._redis = get_redis_client()
            if self._redis is None:
                return False
            return bool(
                self._redis.set(
                    REMINDER_WORKER_HEARTBEAT_KEY,
                    str(int(time.time())),
                    ex=REMINDER_WORKER_HEARTBEAT_TTL_SECONDS,
                )
            )
        except Exception as exc:
            logger.warning(
                "Notification reminder heartbeat failed (error_type=%s)",
                type(exc).__name__,
            )
            return False

    def run_once(self, *, now: datetime | None = None) -> str:
        now = now or datetime.utcnow()
        try:
            reminder, token = self._claim_due(now)
        except Exception as exc:
            _rollback_after_error()
            logger.warning(
                "Notification reminder claim failed (error_type=%s)",
                type(exc).__name__,
            )
            return "claim_failed"
        if reminder is None:
            return "idle"

        try:
            reminder = self._authorize_claimed_delivery(reminder, token)
            if reminder is None:
                return "cancelled"
            NotificationService.emit(
                reminder.user_id,
                kind="REMINDER",
                title=reminder.title,
                body=reminder.body,
                data={**(reminder.data or {}), "reminder_id": reminder.id},
                dedupe_key=f"reminder:{reminder.id}:{reminder.due_at.isoformat()}",
            )
        except Exception as exc:
            _rollback_after_error()
            try:
                return self._record_failure(reminder.id, token, now, exc)
            except Exception as persistence_exc:
                _rollback_after_error()
                logger.warning(
                    "Notification reminder failure persistence failed "
                    "(error_type=%s)",
                    type(persistence_exc).__name__,
                )
                return "persistence_failed"
        try:
            return self._record_delivery(reminder.id, token, now)
        except Exception as exc:
            _rollback_after_error()
            logger.warning(
                "Notification reminder delivery persistence failed "
                "(error_type=%s)",
                type(exc).__name__,
            )
            return "persistence_failed"

    @staticmethod
    def _authorize_claimed_delivery(
        claimed_reminder: NotificationReminder,
        token: str,
    ) -> NotificationReminder | None:
        """Hold the owner lock through outcome-consent recheck and notification emit."""
        if (claimed_reminder.data or {}).get("purpose") != "OUTCOME_FOLLOWUP":
            return claimed_reminder
        reminder = NotificationReminderWorker._lock_claimed_reminder(
            claimed_reminder.id, token
        )
        if reminder is None:
            db.session.rollback()
            return None
        reminder_data = reminder.data or {}
        if reminder_data.get("purpose") != "OUTCOME_FOLLOWUP":
            # The owner lock acquired above remains held for the caller's emit.
            return reminder

        follow_up_id = reminder_data.get("follow_up_id")
        follow_up = None
        if isinstance(follow_up_id, int) and not isinstance(follow_up_id, bool):
            follow_up = FollowUpRecord.query.filter_by(
                id=follow_up_id,
                user_id=reminder.user_id,
            ).with_for_update().first()
        consent = get_user_consent_status(reminder.user_id, for_update=True)
        if (
            follow_up is None
            or follow_up.status not in {"SCHEDULED", "DUE"}
            or not consent.get(CATEGORY_OUTCOME_FOLLOWUP, False)
        ):
            reminder.status = "CANCELLED"
            reminder.claim_token = None
            reminder.claimed_at = None
            reminder.cancelled_at = datetime.utcnow()
            reminder.updated_at = datetime.utcnow()
            if follow_up and follow_up.status in {"SCHEDULED", "DUE"}:
                follow_up.status = "CANCELLED"
            record_owner_event(
                user_id=reminder.user_id,
                event_type="reminder.cancelled",
                resource_type="notification_reminder",
                resource_id=reminder.id,
                actor_kind="WORKER",
                metadata={"status": "CANCELLED"},
            )
            db.session.commit()
            return None
        # Keep this transaction open: NotificationService.emit commits the
        # notification while holding this same user-row lock, serializing it
        # against any concurrent consent revocation.
        return reminder

    @staticmethod
    def _claim_due(now: datetime) -> tuple[NotificationReminder | None, str | None]:
        stale_before = now - CLAIM_LEASE
        due_filter = or_(
            and_(
                NotificationReminder.status == "SCHEDULED",
                NotificationReminder.due_at <= now,
            ),
            and_(
                NotificationReminder.status == "PROCESSING",
                NotificationReminder.claimed_at < stale_before,
            ),
        )
        for _attempt in range(MAX_CLAIM_CONTENTION_RETRIES):
            candidate = (
                db.session.query(
                    NotificationReminder.id,
                    NotificationReminder.user_id,
                )
                .filter(due_filter)
                .order_by(
                    NotificationReminder.due_at.asc(),
                    NotificationReminder.id.asc(),
                )
                .first()
            )
            if candidate is None:
                return None, None

            # Account erasure always locks User before dependent records. Do
            # the same here so a claim cannot form Reminder -> User / User ->
            # Reminder while the flush-time deleted-owner fence runs.
            if not lock_user_rows_for_update([candidate.user_id]):
                db.session.rollback()
                continue
            reminder = (
                NotificationReminder.query.filter(
                    NotificationReminder.id == candidate.id,
                    due_filter,
                )
                .populate_existing()
                .with_for_update()
                .first()
            )
            if reminder is None:
                db.session.rollback()
                continue

            token = token_hex(16)
            reminder.status = "PROCESSING"
            reminder.claim_token = token
            reminder.claimed_at = now
            db.session.commit()
            return reminder, token
        return None, None

    @staticmethod
    def _lock_claimed_reminder(
        reminder_id: int,
        token: str,
    ) -> NotificationReminder | None:
        owner_id = (
            db.session.query(NotificationReminder.user_id)
            .filter_by(id=reminder_id)
            .scalar()
        )
        if owner_id is None or not lock_user_rows_for_update([owner_id]):
            db.session.rollback()
            return None
        return (
            NotificationReminder.query.filter_by(
                id=reminder_id,
                status="PROCESSING",
                claim_token=token,
            )
            .populate_existing()
            .with_for_update()
            .first()
        )

    @staticmethod
    def _record_delivery(reminder_id: int, token: str, now: datetime) -> str:
        reminder = NotificationReminderWorker._lock_claimed_reminder(
            reminder_id,
            token,
        )
        if reminder is None:
            db.session.rollback()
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
        reminder_data = reminder.data or {}
        if reminder_data.get("purpose") == "OUTCOME_FOLLOWUP":
            follow_up_id = reminder_data.get("follow_up_id")
            if isinstance(follow_up_id, int) and not isinstance(follow_up_id, bool):
                follow_up = FollowUpRecord.query.filter_by(
                    id=follow_up_id,
                    user_id=reminder.user_id,
                    status="SCHEDULED",
                ).with_for_update().first()
                if follow_up is not None:
                    follow_up.status = "DUE"
                    follow_up.sent_at = now
                    follow_up.attempt_count += 1
        record_owner_event(
            user_id=reminder.user_id,
            event_type="reminder.delivery_recorded",
            resource_type="notification_reminder",
            resource_id=reminder.id,
            actor_kind="WORKER",
            metadata={
                "delivery_result": result.upper(),
                "status": reminder.status,
            },
        )
        db.session.commit()
        return result

    @staticmethod
    def _record_failure(reminder_id: int, token: str, now: datetime, exc: Exception) -> str:
        reminder = NotificationReminderWorker._lock_claimed_reminder(
            reminder_id,
            token,
        )
        if reminder is None:
            db.session.rollback()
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
        record_owner_event(
            user_id=reminder.user_id,
            event_type="reminder.delivery_recorded",
            resource_type="notification_reminder",
            resource_id=reminder.id,
            actor_kind="WORKER",
            metadata={
                "delivery_result": result.upper(),
                "status": reminder.status,
            },
        )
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
            self._publish_heartbeat()
            if self.run_once() in {"idle", "claim_failed", "persistence_failed"}:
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
