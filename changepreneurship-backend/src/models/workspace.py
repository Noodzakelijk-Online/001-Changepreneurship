"""Workspace membership records for the optional team experience."""
from datetime import datetime

from src.models.assessment import db


WORKSPACE_ROLES = frozenset({"owner", "admin", "member", "reviewer"})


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
