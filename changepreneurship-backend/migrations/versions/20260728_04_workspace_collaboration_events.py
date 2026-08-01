"""Persist workspace invitations and collaboration audit history.

Revision ID: workspace_collaboration_events
Revises: notification_reminders
"""
from alembic import op
import sqlalchemy as sa


revision = "workspace_collaboration_events"
down_revision = "notification_reminders"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "workspace_invitation",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("email_digest", sa.String(length=64), nullable=True),
        sa.Column("token_hash", sa.String(length=64), nullable=True),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("invited_by_user_id", sa.Integer(), nullable=True),
        sa.Column("accepted_by_user_id", sa.Integer(), nullable=True),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("role IN ('admin', 'member', 'reviewer')", name="ck_workspace_invitation_role"),
        sa.CheckConstraint(
            "status IN ('PENDING', 'ACCEPTED', 'REVOKED', 'EXPIRED')",
            name="ck_workspace_invitation_status",
        ),
        sa.CheckConstraint(
            "status != 'PENDING' OR (email_digest IS NOT NULL AND token_hash IS NOT NULL)",
            name="ck_workspace_invitation_pending_secrets",
        ),
        sa.ForeignKeyConstraint(["accepted_by_user_id"], ["user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["invited_by_user_id"], ["user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspace.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "workspace_id", "email_digest", name="uq_workspace_invitation_email_digest"
        ),
        sa.UniqueConstraint("token_hash", name="uq_workspace_invitation_token_hash"),
    )
    op.create_index("ix_workspace_invitation_workspace_id", "workspace_invitation", ["workspace_id"], unique=False)
    op.create_index(
        "ix_workspace_invitation_email_digest",
        "workspace_invitation",
        ["email_digest"],
        unique=False,
    )
    op.create_index("ix_workspace_invitation_status", "workspace_invitation", ["status"], unique=False)

    op.create_table(
        "workspace_audit_event",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=80), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), nullable=True),
        sa.Column("subject_user_id", sa.Integer(), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["actor_user_id"], ["user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["subject_user_id"], ["user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspace.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_workspace_audit_event_workspace_id", "workspace_audit_event", ["workspace_id"], unique=False)
    op.create_index("ix_workspace_audit_event_created_at", "workspace_audit_event", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_workspace_audit_event_created_at", table_name="workspace_audit_event")
    op.drop_index("ix_workspace_audit_event_workspace_id", table_name="workspace_audit_event")
    op.drop_table("workspace_audit_event")
    op.drop_index("ix_workspace_invitation_status", table_name="workspace_invitation")
    op.drop_index("ix_workspace_invitation_email_digest", table_name="workspace_invitation")
    op.drop_index("ix_workspace_invitation_workspace_id", table_name="workspace_invitation")
    op.drop_table("workspace_invitation")
