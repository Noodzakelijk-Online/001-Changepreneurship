"""Add durable, recoverable scheduled in-app reminders.

Revision ID: notification_reminders
Revises: workspace_action_review_queue
"""
from alembic import op
import sqlalchemy as sa


revision = "notification_reminders"
down_revision = "workspace_action_review_queue"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "notification_reminder",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("user.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column("data", sa.JSON(), nullable=True),
        sa.Column("due_at", sa.DateTime(), nullable=False),
        sa.Column("recurrence_seconds", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("last_error", sa.String(length=300), nullable=True),
        sa.Column("claim_token", sa.String(length=64), nullable=True),
        sa.Column("claimed_at", sa.DateTime(), nullable=True),
        sa.Column("delivered_at", sa.DateTime(), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "status IN ('SCHEDULED', 'PROCESSING', 'DELIVERED', 'FAILED', 'CANCELLED')",
            name="ck_notification_reminder_status",
        ),
        sa.CheckConstraint(
            "recurrence_seconds IS NULL OR recurrence_seconds > 0",
            name="ck_notification_reminder_recurrence",
        ),
    )
    op.create_index("ix_notification_reminder_user_id", "notification_reminder", ["user_id"])
    op.create_index("ix_notification_reminder_due", "notification_reminder", ["status", "due_at"])


def downgrade() -> None:
    op.drop_index("ix_notification_reminder_due", table_name="notification_reminder")
    op.drop_index("ix_notification_reminder_user_id", table_name="notification_reminder")
    op.drop_table("notification_reminder")
