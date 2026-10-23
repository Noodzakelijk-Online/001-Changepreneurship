"""Payload-free local AI execution state; not a billing or remote-cancel receipt."""
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import text

from src.models.assessment import db


def utc_now():
    return datetime.now(UTC).replace(tzinfo=None)


class AIExecution(db.Model):
    __tablename__ = 'ai_execution'
    __table_args__ = (
        db.ForeignKeyConstraint(['reservation_id', 'user_id'],
            ['credit_ledger_entry.id', 'credit_ledger_entry.user_id'],
            name='fk_ai_execution_reservation_owner', ondelete='RESTRICT'),
        db.ForeignKeyConstraint(['outer_operation_id', 'user_id'],
            ['owner_http_operation.id', 'owner_http_operation.user_id'],
            name='fk_ai_execution_outer_owner', ondelete='RESTRICT'),
        db.CheckConstraint("admission_state IN ('PREPARED','ADMITTED','DENIED')", name='ck_ai_execution_admission'),
        db.CheckConstraint("local_state IN ('NOT_STARTED','RUNNING','UNKNOWN','EXIT_CONFIRMED')", name='ck_ai_execution_local'),
        db.CheckConstraint("provider_outcome IN ('NOT_DISPATCHED','UNKNOWN','SUCCEEDED','REJECTED')", name='ck_ai_execution_provider'),
        db.CheckConstraint("(admission_state = 'ADMITTED') = (admitted_at IS NOT NULL)", name='ck_ai_execution_admitted_time'),
        db.CheckConstraint("(local_state = 'EXIT_CONFIRMED') = (local_exit_confirmed_at IS NOT NULL)", name='ck_ai_execution_exit_time'),
        db.CheckConstraint("local_state != 'RUNNING' OR admission_state = 'ADMITTED'", name='ck_ai_execution_running_admitted'),
        db.CheckConstraint("provider_outcome != 'NOT_DISPATCHED' OR admission_state != 'ADMITTED' OR local_exit_confirmed_at IS NOT NULL", name='ck_ai_execution_dispatch_outcome'),
        db.CheckConstraint("provider_outcome NOT IN ('SUCCEEDED','REJECTED') OR admission_state = 'ADMITTED'", name='ck_ai_execution_known_outcome'),
        db.CheckConstraint('length(request_fingerprint) = 64 AND length(executor_claim_hash) = 64', name='ck_ai_execution_hash_lengths'),
        db.UniqueConstraint('reservation_id', name='uq_ai_execution_reservation'),
        db.Index('uq_ai_execution_pending_owner', 'user_id', unique=True,
                 postgresql_where=text('local_exit_confirmed_at IS NULL'),
                 sqlite_where=text('local_exit_confirmed_at IS NULL')),
    )

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='RESTRICT'), nullable=False, index=True)
    reservation_id = db.Column(db.Integer, nullable=False)
    outer_operation_id = db.Column(db.String(36), nullable=True)
    request_fingerprint = db.Column(db.String(64), nullable=False)
    executor_incarnation = db.Column(db.String(36), nullable=False)
    executor_claim_hash = db.Column(db.String(64), nullable=False)
    admission_state = db.Column(db.String(16), nullable=False, default='PREPARED')
    local_state = db.Column(db.String(20), nullable=False, default='NOT_STARTED')
    provider_outcome = db.Column(db.String(16), nullable=False, default='NOT_DISPATCHED')
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    admitted_at = db.Column(db.DateTime, nullable=True)
    stop_requested_at = db.Column(db.DateTime, nullable=True)
    local_exit_confirmed_at = db.Column(db.DateTime, nullable=True)

    def public_status(self):
        """A narrow owner-visible status, never executor claims or request IDs."""
        return {
            'admission_state': self.admission_state,
            'local_state': self.local_state,
            'provider_outcome': self.provider_outcome,
            'stop_requested': self.stop_requested_at is not None,
            'execution_unresolved': self.local_exit_confirmed_at is None,
            'local_stop_pending': self.stop_requested_at is not None and self.local_exit_confirmed_at is None,
            'provider_reconciliation_pending': self.provider_outcome == 'UNKNOWN',
            'remote_cancellation_confirmed': False,
        }
