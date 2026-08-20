"""Append-only, privacy-safe lifecycle events for user-owned resources."""
from datetime import datetime

from sqlalchemy import DDL, event

from src.models.assessment import db


class OwnerAuditEvent(db.Model):
    __tablename__ = "owner_audit_event"
    __table_args__ = (
        db.CheckConstraint(
            "actor_kind IN ('OWNER', 'SYSTEM', 'WORKER')",
            name="ck_owner_audit_event_actor_kind",
        ),
        db.Index("ix_owner_audit_event_user_id_id", "user_id", "id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id", ondelete="CASCADE"),
        nullable=False,
    )
    actor_kind = db.Column(db.String(16), nullable=False)
    event_type = db.Column(db.String(96), nullable=False)
    resource_type = db.Column(db.String(64), nullable=False)
    resource_id = db.Column(db.String(128), nullable=True)
    correlation_key = db.Column(db.String(128), nullable=False)
    event_metadata = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "actor_kind": self.actor_kind,
            "event_type": self.event_type,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "correlation_key": self.correlation_key,
            "event_metadata": self.event_metadata or {},
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# Migrations install the same PostgreSQL invariant for upgraded databases.
# ``create_all`` is also a supported bootstrap path, so fresh schemas receive
# the database guard before they are stamped at the current head.
_POSTGRES_APPEND_ONLY_DDL = DDL(
    """
    CREATE OR REPLACE FUNCTION enforce_owner_audit_event_append_only()
    RETURNS trigger
    LANGUAGE plpgsql
    AS $$
    BEGIN
        IF TG_OP = 'TRUNCATE' THEN
            RAISE EXCEPTION
                'owner_audit_event is append-only; truncation is forbidden'
                USING ERRCODE = '55000';
        END IF;

        IF TG_OP = 'UPDATE' THEN
            RAISE EXCEPTION
                'owner_audit_event is append-only; updates are forbidden'
                USING ERRCODE = '55000';
        END IF;

        IF current_setting(
            'app.owner_audit_erasure_user_id',
            true
        ) IS DISTINCT FROM OLD.user_id::text THEN
            RAISE EXCEPTION
                'owner_audit_event deletion requires matching account erasure context'
                USING ERRCODE = '55000';
        END IF;

        RETURN OLD;
    END;
    $$;

    DROP TRIGGER IF EXISTS owner_audit_event_append_only_guard
        ON owner_audit_event;
    CREATE TRIGGER owner_audit_event_append_only_guard
        BEFORE UPDATE OR DELETE ON owner_audit_event
        FOR EACH ROW
        EXECUTE FUNCTION enforce_owner_audit_event_append_only();

    DROP TRIGGER IF EXISTS owner_audit_event_truncate_guard
        ON owner_audit_event;
    CREATE TRIGGER owner_audit_event_truncate_guard
        BEFORE TRUNCATE ON owner_audit_event
        FOR EACH STATEMENT
        EXECUTE FUNCTION enforce_owner_audit_event_append_only();
    """
).execute_if(dialect="postgresql")

event.listen(
    OwnerAuditEvent.__table__,
    "after_create",
    _POSTGRES_APPEND_ONLY_DDL,
)


@event.listens_for(OwnerAuditEvent, "before_update")
def _reject_owner_audit_event_update(_mapper, _connection, _target):
    raise RuntimeError("Owner audit events are append-only")


@event.listens_for(OwnerAuditEvent, "before_delete")
def _reject_owner_audit_event_delete(_mapper, _connection, _target):
    raise RuntimeError(
        "Owner audit events are append-only; deletion requires account erasure"
    )
