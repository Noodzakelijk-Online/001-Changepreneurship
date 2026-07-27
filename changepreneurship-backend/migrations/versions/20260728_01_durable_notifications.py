"""Add durable owner-scoped notifications.

Revision ID: durable_notifications
Revises: 20260724_01_external_connection
"""
from alembic import op
import sqlalchemy as sa


revision = "durable_notifications"
down_revision = "20260724_01_external_connection"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "notification",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("user.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(length=80), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column("data", sa.JSON(), nullable=True),
        sa.Column("dedupe_key", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("read_at", sa.DateTime(), nullable=True),
        sa.Column("dismissed_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("user_id", "dedupe_key", name="uq_notification_user_dedupe_key"),
    )
    op.create_index("ix_notification_user_created_at", "notification", ["user_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_notification_user_created_at", table_name="notification")
    op.drop_table("notification")
