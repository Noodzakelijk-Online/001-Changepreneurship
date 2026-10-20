"""Add owner-scoped idempotency for longitudinal outcome snapshots.

Revision ID: outcome_capture_idempotency
Revises: longitudinal_outcomes
"""
from alembic import op
import sqlalchemy as sa


revision = "outcome_capture_idempotency"
down_revision = "longitudinal_outcomes"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("exit_snapshot_record") as batch_op:
        batch_op.add_column(
            sa.Column("request_key_hash", sa.String(length=64), nullable=True)
        )
        batch_op.add_column(
            sa.Column("request_fingerprint", sa.String(length=64), nullable=True)
        )
        batch_op.create_unique_constraint(
            "uq_exit_snapshot_owner_request_key",
            ["user_id", "request_key_hash"],
        )


def downgrade():
    with op.batch_alter_table("exit_snapshot_record") as batch_op:
        batch_op.drop_constraint(
            "uq_exit_snapshot_owner_request_key", type_="unique"
        )
        batch_op.drop_column("request_fingerprint")
        batch_op.drop_column("request_key_hash")
