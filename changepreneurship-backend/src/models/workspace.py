"""Workspace collaboration records."""
import hashlib
import hmac
from datetime import datetime

from flask import current_app
from sqlalchemy import event

from src.models.assessment import db


WORKSPACE_ROLES = frozenset({"owner", "admin", "member", "reviewer"})
INVITATION_STATUSES = frozenset({"PENDING", "ACCEPTED", "REVOKED", "EXPIRED"})


def invitation_email_digest(email, lookup_key=None):
    """Return a rotation-independent keyed lookup for an invite recipient."""
    if lookup_key is None:
        lookup_key = current_app.config.get("INVITATION_LOOKUP_KEY")
    if not lookup_key:
        raise RuntimeError("INVITATION_LOOKUP_KEY is required")
    key = (
        lookup_key
        if isinstance(lookup_key, bytes)
        else str(lookup_key).encode("utf-8")
    )
    key = hmac.new(
        key,
        b"changepreneurship.workspace-invitation-email.v1",
        hashlib.sha256,
    ).digest()
    normalized = email.strip().casefold().encode("utf-8")
    return hmac.new(key, normalized, hashlib.sha256).hexdigest()


class Workspace(db.Model):
    __tablename__ = "workspace"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    owner_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    owner = db.relationship("User", foreign_keys=[owner_id])
    memberships = db.relationship(
        "WorkspaceMembership", back_populates="workspace", cascade="all, delete-orphan"
    )
    invitations = db.relationship(
        "WorkspaceInvitation", back_populates="workspace", cascade="all, delete-orphan"
    )
    audit_events = db.relationship(
        "WorkspaceAuditEvent", back_populates="workspace", cascade="all, delete-orphan"
    )

    def to_dict(self, membership=None):
        result = {
            "id": self.id,
            "name": self.name,
            "owner_id": self.owner_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if membership is not None:
            result["role"] = membership.role
        return result


class WorkspaceMembership(db.Model):
    __tablename__ = "workspace_membership"
    __table_args__ = (
        db.UniqueConstraint("workspace_id", "user_id", name="uq_workspace_membership_user"),
        db.CheckConstraint(
            "role IN ('owner', 'admin', 'member', 'reviewer')",
            name="ck_workspace_membership_role",
        ),
        db.Index(
            "ix_workspace_membership_user_active_created_id",
            "user_id",
            "revoked_at",
            "created_at",
            "id",
        ),
        db.Index(
            "ix_workspace_membership_workspace_active_created_id",
            "workspace_id",
            "revoked_at",
            "created_at",
            "id",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspace.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    role = db.Column(db.String(20), nullable=False, default="member")
    revoked_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    workspace = db.relationship("Workspace", back_populates="memberships")
    user = db.relationship("User", foreign_keys=[user_id])

    @property
    def is_active(self):
        return self.revoked_at is None

    def to_dict(self):
        return {
            "id": self.id,
            "workspace_id": self.workspace_id,
            "user_id": self.user_id,
            "username": self.user.username if self.user else None,
            "email": self.user.email if self.user else None,
            "role": self.role,
            "revoked_at": self.revoked_at.isoformat() if self.revoked_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class WorkspaceInvitation(db.Model):
    """A durable invitation accepted only by its secret token and intended account."""

    __tablename__ = "workspace_invitation"
    __table_args__ = (
        db.UniqueConstraint(
            "workspace_id", "email_digest", name="uq_workspace_invitation_email_digest"
        ),
        db.UniqueConstraint("token_hash", name="uq_workspace_invitation_token_hash"),
        db.CheckConstraint(
            "role IN ('admin', 'member', 'reviewer')", name="ck_workspace_invitation_role"
        ),
        db.CheckConstraint(
            "status IN ('PENDING', 'ACCEPTED', 'REVOKED', 'EXPIRED')",
            name="ck_workspace_invitation_status",
        ),
        db.CheckConstraint(
            "status != 'PENDING' OR (email_digest IS NOT NULL AND token_hash IS NOT NULL)",
            name="ck_workspace_invitation_pending_secrets",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(
        db.Integer, db.ForeignKey("workspace.id", ondelete="CASCADE"), nullable=False, index=True
    )
    email_digest = db.Column(db.String(64), nullable=True, index=True)
    token_hash = db.Column(db.String(64), nullable=True)
    role = db.Column(db.String(20), nullable=False, default="member")
    status = db.Column(db.String(20), nullable=False, default="PENDING", index=True)
    invited_by_user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"), nullable=True)
    accepted_by_user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"), nullable=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    workspace = db.relationship("Workspace", back_populates="invitations")
    invited_by = db.relationship("User", foreign_keys=[invited_by_user_id])
    accepted_by = db.relationship("User", foreign_keys=[accepted_by_user_id])

    def is_pending(self, now=None):
        now = now or datetime.utcnow()
        return self.status == "PENDING" and self.expires_at > now

    def to_dict(self):
        return {
            "id": self.id,
            "role": self.role,
            "status": self.status,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class WorkspaceAuditEvent(db.Model):
    """Append-only workspace events; only workspace managers can read them."""

    __tablename__ = "workspace_audit_event"
    __table_args__ = (
        db.Index(
            "ix_workspace_audit_event_workspace_id_id",
            "workspace_id",
            "id",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(
        db.Integer, db.ForeignKey("workspace.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type = db.Column(db.String(80), nullable=False)
    actor_user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"), nullable=True)
    subject_user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"), nullable=True)
    payload = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)

    workspace = db.relationship("Workspace", back_populates="audit_events")
    actor = db.relationship("User", foreign_keys=[actor_user_id])
    subject = db.relationship("User", foreign_keys=[subject_user_id])

    def to_dict(self):
        return {
            "id": self.id,
            "event_type": self.event_type,
            "actor_user_id": self.actor_user_id,
            "subject_user_id": self.subject_user_id,
            "payload": self.payload or {},
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


@event.listens_for(WorkspaceAuditEvent, "before_update")
def _reject_workspace_audit_event_update(_mapper, _connection, _target):
    raise RuntimeError("Workspace audit events are append-only")
