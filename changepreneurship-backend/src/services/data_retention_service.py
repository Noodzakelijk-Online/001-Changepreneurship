"""Dry-run-first retention cleanup for transient owner-scoped records."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from src.models.assessment import db
from src.models.notification import Notification, NotificationReminder
from src.models.workspace import WorkspaceInvitation


class RetentionApplyError(RuntimeError):
    """Report failed or partial cleanup progress without hiding prior commits."""

    def __init__(self, report: dict):
        self.report = report
        if report.get("batches_committed", 0):
            message = (
                "retention cleanup stopped after committed batches; "
                "rerun is safe"
            )
        else:
            message = (
                "retention cleanup failed before any batch committed; "
                "rerun is safe"
            )
        super().__init__(message)


class DataRetentionService:
    NOTIFICATION_DAYS = 365
    REMINDER_DAYS = 90
    _TERMINAL_REMINDER_STATUSES = ("DELIVERED", "FAILED", "CANCELLED")
    _CHUNK_SIZE = 500

    @staticmethod
    def _utc_naive(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value
        return value.astimezone(timezone.utc).replace(tzinfo=None)

    @staticmethod
    def _is_held(record, now: datetime) -> bool:
        data = record.data if isinstance(record.data, dict) else {}
        if "legal_hold" in data:
            legal_hold = data["legal_hold"]
            if legal_hold is True:
                return True
            if legal_hold is not False:
                # Reserved hold metadata must use an explicit JSON boolean.
                # Strings, numbers, null, and empty values fail closed.
                return True

        if "retention_hold_until" not in data:
            return False
        hold_until = data["retention_hold_until"]
        if not isinstance(hold_until, str) or not hold_until.strip():
            return True
        try:
            hold_deadline = datetime.fromisoformat(
                hold_until.strip().replace("Z", "+00:00")
            )
            if hold_deadline.tzinfo is None:
                # A hold without an offset is ambiguous across deployments.
                # Preserve the record until an operator supplies explicit UTC.
                return True
            return DataRetentionService._utc_naive(
                hold_deadline
            ) > DataRetentionService._utc_naive(now)
        except (TypeError, ValueError):
            # Invalid hold metadata fails closed: an operator must correct it.
            return True

    def _partition_candidates(
        self, query, id_column, now: datetime
    ) -> dict[str, int]:
        eligible = 0
        held = 0
        last_id = None
        while True:
            page = query
            if last_id is not None:
                page = page.filter(id_column > last_id)
            records = page.order_by(id_column).limit(self._CHUNK_SIZE).all()
            for record in records:
                if self._is_held(record, now):
                    held += 1
                else:
                    eligible += 1
            if len(records) < self._CHUNK_SIZE:
                return {"eligible": eligible, "held": held, "deleted": 0}
            last_id = records[-1].id

    def _expire_invitations(self, now: datetime) -> dict:
        eligible = 0
        last_id = None
        while True:
            query = WorkspaceInvitation.query.filter(
                WorkspaceInvitation.status == "PENDING",
                WorkspaceInvitation.expires_at <= now,
            )
            if last_id is not None:
                query = query.filter(WorkspaceInvitation.id > last_id)
            records = (
                query.order_by(WorkspaceInvitation.id).limit(self._CHUNK_SIZE).all()
            )
            eligible += len(records)
            if len(records) < self._CHUNK_SIZE:
                return {
                    "eligible": eligible,
                    "held": 0,
                    "deleted": 0,
                    "redacted": 0,
                    "retention_days": 0,
                }
            last_id = records[-1].id

    def _apply_candidates(
        self,
        query,
        id_column,
        now: datetime,
        *,
        result: dict[str, int],
    ) -> None:
        last_id = None
        while True:
            page = query
            if last_id is not None:
                page = page.filter(id_column > last_id)
            records = (
                page.with_for_update(skip_locked=True)
                .order_by(id_column)
                .limit(self._CHUNK_SIZE)
                .all()
            )
            if not records:
                return

            page_last_id = records[-1].id
            eligible_ids = []
            held = 0
            for record in records:
                if self._is_held(record, now):
                    held += 1
                else:
                    eligible_ids.append(record.id)
            deleted = 0
            if eligible_ids:
                deleted = query.filter(
                    id_column.in_(eligible_ids)
                ).delete(synchronize_session=False)

            try:
                db.session.commit()
            except Exception:
                db.session.rollback()
                raise
            result["eligible"] += len(eligible_ids)
            result["held"] += held
            result["deleted"] += deleted
            result["batches_committed"] += 1

            if len(records) < self._CHUNK_SIZE:
                return
            last_id = page_last_id

    def _apply_expired_invitations(
        self,
        now: datetime,
        result: dict[str, int],
    ) -> None:
        last_id = None
        while True:
            query = WorkspaceInvitation.query.filter(
                WorkspaceInvitation.status == "PENDING",
                WorkspaceInvitation.expires_at <= now,
            )
            if last_id is not None:
                query = query.filter(WorkspaceInvitation.id > last_id)
            records = (
                query.with_for_update(skip_locked=True)
                .order_by(WorkspaceInvitation.id)
                .limit(self._CHUNK_SIZE)
                .all()
            )
            if not records:
                return

            page_last_id = records[-1].id
            redacted = WorkspaceInvitation.query.filter(
                WorkspaceInvitation.id.in_([record.id for record in records]),
                WorkspaceInvitation.status == "PENDING",
                WorkspaceInvitation.expires_at <= now,
            ).update(
                {
                    WorkspaceInvitation.status: "EXPIRED",
                    WorkspaceInvitation.email_digest: None,
                    WorkspaceInvitation.token_hash: None,
                    WorkspaceInvitation.updated_at: now,
                },
                synchronize_session=False,
            )
            try:
                db.session.commit()
            except Exception:
                db.session.rollback()
                raise
            result["eligible"] += len(records)
            result["redacted"] += redacted
            result["batches_committed"] += 1

            if len(records) < self._CHUNK_SIZE:
                return
            last_id = page_last_id

    def _build_plan(self, *, now: datetime) -> dict:
        now = now or datetime.utcnow()
        notification_cutoff = now - timedelta(days=self.NOTIFICATION_DAYS)
        reminder_cutoff = now - timedelta(days=self.REMINDER_DAYS)

        notification = self._partition_candidates(
            Notification.query.filter(
                Notification.created_at < notification_cutoff,
                db.or_(
                    Notification.read_at.is_not(None),
                    Notification.dismissed_at.is_not(None),
                ),
            ),
            Notification.id,
            now,
        )
        reminder = self._partition_candidates(
            NotificationReminder.query.filter(
                NotificationReminder.status.in_(self._TERMINAL_REMINDER_STATUSES),
                NotificationReminder.updated_at < reminder_cutoff,
            ),
            NotificationReminder.id,
            now,
        )
        notification["retention_days"] = self.NOTIFICATION_DAYS
        reminder["retention_days"] = self.REMINDER_DAYS
        invitations = self._expire_invitations(now)

        return {
            "notification": notification,
            "notification_reminder": reminder,
            "workspace_invitation": invitations,
        }

    def plan(self, *, now: datetime | None = None) -> dict:
        return self._build_plan(now=now or datetime.utcnow())

    @staticmethod
    def _apply_report(plan: dict, *, status: str) -> dict:
        return {
            "mode": "apply",
            "status": status,
            "rerun_safe": True,
            "scope": "unlocked candidates observed in this pass",
            "verification_required": True,
            "classes": plan,
            "deleted_total": sum(
                values["deleted"] for values in plan.values()
            ),
            "redacted_total": sum(
                values.get("redacted", 0) for values in plan.values()
            ),
            "batches_committed": sum(
                values["batches_committed"] for values in plan.values()
            ),
        }

    def apply(self, *, now: datetime | None = None) -> dict:
        now = now or datetime.utcnow()
        notification = {
            "eligible": 0,
            "held": 0,
            "deleted": 0,
            "batches_committed": 0,
            "retention_days": self.NOTIFICATION_DAYS,
        }
        reminder = {
            "eligible": 0,
            "held": 0,
            "deleted": 0,
            "batches_committed": 0,
            "retention_days": self.REMINDER_DAYS,
        }
        invitations = {
            "eligible": 0,
            "held": 0,
            "deleted": 0,
            "redacted": 0,
            "batches_committed": 0,
            "retention_days": 0,
        }
        plan = {
            "notification": notification,
            "notification_reminder": reminder,
            "workspace_invitation": invitations,
        }
        try:
            self._apply_candidates(
                Notification.query.filter(
                    Notification.created_at
                    < now - timedelta(days=self.NOTIFICATION_DAYS),
                    db.or_(
                        Notification.read_at.is_not(None),
                        Notification.dismissed_at.is_not(None),
                    ),
                ),
                Notification.id,
                now,
                result=notification,
            )
            self._apply_candidates(
                NotificationReminder.query.filter(
                    NotificationReminder.status.in_(
                        self._TERMINAL_REMINDER_STATUSES
                    ),
                    NotificationReminder.updated_at
                    < now - timedelta(days=self.REMINDER_DAYS),
                ),
                NotificationReminder.id,
                now,
                result=reminder,
            )
            self._apply_expired_invitations(now, invitations)
        except Exception as error:
            db.session.rollback()
            batches_committed = sum(
                values["batches_committed"] for values in plan.values()
            )
            report = self._apply_report(
                plan,
                status="partial" if batches_committed else "failed",
            )
            report["failure_type"] = type(error).__name__
            raise RetentionApplyError(report) from error
        db.session.rollback()
        return self._apply_report(plan, status="completed")

    def preview(self, *, now: datetime | None = None) -> dict:
        plan = self.plan(now=now)
        db.session.rollback()
        return {
            "mode": "dry_run",
            "classes": plan,
            "deleted_total": 0,
            "redacted_total": 0,
        }
