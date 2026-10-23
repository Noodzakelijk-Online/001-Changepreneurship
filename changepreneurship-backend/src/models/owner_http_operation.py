"""Payload-free outer HTTP lifetime, independent of SDK and credit disposition."""
from sqlalchemy import DDL, event, text

from src.models.ai_execution import utc_now
from src.models.assessment import db


# Alembic carries its own immutable copy. The model DDL also protects explicit
# PostgreSQL create_all fixtures; ORM events alone would miss Core/SQL updates.
TRANSITION_GUARD = """
CREATE FUNCTION cp_owner_http_operation_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP='DELETE' THEN
    IF OLD.exit_confirmed_at IS NULL THEN
      RAISE EXCEPTION 'Unresolved outer operation cannot be deleted' USING ERRCODE='23514';
    END IF;
    RETURN OLD;
  END IF;
  IF ROW(NEW.id,NEW.request_incarnation,NEW.supervisor_incarnation,NEW.worker_incarnation,
         NEW.binding_claim_hash,NEW.exit_capability_hash,NEW.created_at)
     IS DISTINCT FROM
     ROW(OLD.id,OLD.request_incarnation,OLD.supervisor_incarnation,OLD.worker_incarnation,
         OLD.binding_claim_hash,OLD.exit_capability_hash,OLD.created_at) THEN
    RAISE EXCEPTION 'Outer operation identity is immutable' USING ERRCODE='23514';
  END IF;
  IF OLD.user_id IS NOT NULL AND ROW(NEW.user_id,NEW.bound_at)
       IS DISTINCT FROM ROW(OLD.user_id,OLD.bound_at) THEN
    RAISE EXCEPTION 'Outer operation owner is immutable' USING ERRCODE='23514';
  END IF;
  IF OLD.exit_confirmed_at IS NOT NULL AND NEW IS DISTINCT FROM OLD THEN
    RAISE EXCEPTION 'Outer operation completion is immutable' USING ERRCODE='23514';
  END IF;
  IF OLD.local_state='UNKNOWN' AND NEW.local_state NOT IN ('UNKNOWN','EXIT_CONFIRMED') THEN
    RAISE EXCEPTION 'Unknown outer operation cannot restart' USING ERRCODE='23514';
  END IF;
  IF OLD.user_id IS NULL AND NEW.user_id IS NOT NULL
       AND (OLD.local_state!='PREPARED' OR OLD.stop_requested_at IS NOT NULL) THEN
    RAISE EXCEPTION 'Outer operation binding is closed' USING ERRCODE='23514';
  END IF;
  IF OLD.stop_requested_at IS NOT NULL AND NEW.stop_requested_at IS DISTINCT FROM OLD.stop_requested_at THEN
    RAISE EXCEPTION 'Outer operation stop intent is immutable' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END $$
"""
CREATE_GUARD = """CREATE TRIGGER owner_http_operation_transition
BEFORE UPDATE OR DELETE ON owner_http_operation FOR EACH ROW
EXECUTE FUNCTION cp_owner_http_operation_guard()"""


class OwnerHTTPOperation(db.Model):
    __tablename__ = 'owner_http_operation'
    __table_args__ = (
        db.CheckConstraint("local_state IN ('PREPARED','RUNNING','UNKNOWN','EXIT_CONFIRMED')", name='ck_owner_http_state'),
        db.CheckConstraint('(user_id IS NULL) = (bound_at IS NULL)', name='ck_owner_http_binding'),
        db.CheckConstraint("local_state != 'RUNNING' OR user_id IS NOT NULL", name='ck_owner_http_running_bound'),
        db.CheckConstraint("local_state != 'PREPARED' OR user_id IS NULL", name='ck_owner_http_prepared_unbound'),
        db.CheckConstraint("(local_state = 'EXIT_CONFIRMED') = (exit_confirmed_at IS NOT NULL)", name='ck_owner_http_exit'),
        db.CheckConstraint('length(binding_claim_hash)=64 AND length(exit_capability_hash)=64 AND binding_claim_hash!=exit_capability_hash', name='ck_owner_http_hashes'),
        db.CheckConstraint('length(request_incarnation)=32 AND length(supervisor_incarnation)=36 AND length(worker_incarnation)=36', name='ck_owner_http_incarnations'),
        db.UniqueConstraint('id', 'user_id', name='uq_owner_http_id_user'),
        db.UniqueConstraint('worker_incarnation', name='uq_owner_http_worker'),
        db.UniqueConstraint('request_incarnation', name='uq_owner_http_request'),
        db.Index('uq_owner_http_pending_owner', 'user_id', unique=True,
            postgresql_where=text('exit_confirmed_at IS NULL'),
            sqlite_where=text('exit_confirmed_at IS NULL')),
    )
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='RESTRICT'), index=True)
    request_incarnation = db.Column(db.String(32), nullable=False)
    supervisor_incarnation = db.Column(db.String(36), nullable=False)
    worker_incarnation = db.Column(db.String(36), nullable=False)
    binding_claim_hash = db.Column(db.String(64), nullable=False)
    exit_capability_hash = db.Column(db.String(64), nullable=False)
    local_state = db.Column(db.String(20), nullable=False, default='PREPARED')
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    bound_at = db.Column(db.DateTime)
    stop_requested_at = db.Column(db.DateTime)
    exit_confirmed_at = db.Column(db.DateTime)

    def public_status(self):
        return {'local_state': self.local_state,
            'stop_requested': self.stop_requested_at is not None,
            'execution_unresolved': self.exit_confirmed_at is None,
            'local_stop_pending': self.stop_requested_at is not None and self.exit_confirmed_at is None,
            'remote_cancellation_confirmed': False}


for statement in (TRANSITION_GUARD, CREATE_GUARD):
    event.listen(OwnerHTTPOperation.__table__, 'after_create', DDL(statement).execute_if(dialect='postgresql'))
event.listen(OwnerHTTPOperation.__table__, 'after_drop',
    DDL('DROP FUNCTION cp_owner_http_operation_guard()').execute_if(dialect='postgresql'))
