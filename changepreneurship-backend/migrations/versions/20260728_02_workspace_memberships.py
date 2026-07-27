"""Add workspace memberships for role-based collaboration.

Revision ID: workspace_memberships
Revises: durable_notifications
"""
from alembic import op
import sqlalchemy as sa


revision = "workspace_memberships"
down_revision = "durable_notifications"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "workspace",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("owner_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["user.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_workspace_owner_id", "workspace", ["owner_id"], unique=False)
    op.create_table(
        "workspace_membership",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("role IN ('owner', 'admin', 'member', 'reviewer')", name="ck_workspace_membership_role"),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspace.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workspace_id", "user_id", name="uq_workspace_membership_user"),
    )
    op.create_index("ix_workspace_membership_user_id", "workspace_membership", ["user_id"], unique=False)
    op.create_index("ix_workspace_membership_workspace_id", "workspace_membership", ["workspace_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_workspace_membership_workspace_id", table_name="workspace_membership")
    op.drop_index("ix_workspace_membership_user_id", table_name="workspace_membership")
    op.drop_table("workspace_membership")
    op.drop_index("ix_workspace_owner_id", table_name="workspace")
    op.drop_table("workspace")
