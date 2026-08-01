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
    with op.batch_alter_table("user_action") as batch_op:
        batch_op.add_column(sa.Column("workspace_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_user_action_workspace_id",
            "workspace",
            ["workspace_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index(
            "ix_user_action_workspace_id", ["workspace_id"], unique=False
        )


def downgrade() -> None:
    with op.batch_alter_table("user_action") as batch_op:
        batch_op.drop_index("ix_user_action_workspace_id")
        batch_op.drop_constraint(
            "fk_user_action_workspace_id", type_="foreignkey"
        )
        batch_op.drop_column("workspace_id")
