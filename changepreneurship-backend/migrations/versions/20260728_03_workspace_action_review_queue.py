"""Scope opted-in user actions to one workspace review queue.

Revision ID: workspace_action_review_queue
Revises: workspace_memberships
"""
from alembic import op
import sqlalchemy as sa


revision = "workspace_action_review_queue"
down_revision = "workspace_memberships"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("user_action", sa.Column("workspace_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_user_action_workspace_id", "user_action", "workspace", ["workspace_id"], ["id"], ondelete="SET NULL"
    )
    op.create_index("ix_user_action_workspace_id", "user_action", ["workspace_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_user_action_workspace_id", table_name="user_action")
    op.drop_constraint("fk_user_action_workspace_id", "user_action", type_="foreignkey")
    op.drop_column("user_action", "workspace_id")
