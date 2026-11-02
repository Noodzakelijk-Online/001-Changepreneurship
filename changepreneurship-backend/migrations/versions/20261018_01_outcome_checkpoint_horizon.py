"""Add the missing 2-year and 7-year outcome follow-up checkpoints.

Revision ID: outcome_checkpoint_horizon
Revises: financial_record_append_only
"""

from alembic import op
import sqlalchemy as sa


revision = "outcome_checkpoint_horizon"
down_revision = "financial_record_append_only"
branch_labels = None
depends_on = None


_CHECKPOINT_CONSTRAINT = "ck_outcome_follow_up_checkpoint"
_CHECKPOINT_VALUES = "'30D', '90D', '6M', '1Y', '2Y', '3Y', '5Y', '7Y', '10Y'"


def upgrade():
    with op.batch_alter_table("venture_outcome_follow_up") as batch_op:
        batch_op.drop_constraint(_CHECKPOINT_CONSTRAINT, type_="check")
        batch_op.create_check_constraint(
            _CHECKPOINT_CONSTRAINT,
            f"checkpoint IN ({_CHECKPOINT_VALUES})",
        )


def downgrade():
    connection = op.get_bind()
    new_checkpoint_count = connection.execute(
        sa.text(
            "SELECT COUNT(*) FROM venture_outcome_follow_up "
            "WHERE checkpoint IN ('2Y', '7Y')"
        )
    ).scalar_one()
    if new_checkpoint_count:
        raise RuntimeError(
            "Cannot remove 2Y/7Y checkpoint support while such follow-ups exist."
        )

    with op.batch_alter_table("venture_outcome_follow_up") as batch_op:
        batch_op.drop_constraint(_CHECKPOINT_CONSTRAINT, type_="check")
        batch_op.create_check_constraint(
            _CHECKPOINT_CONSTRAINT,
            "checkpoint IN ('30D', '90D', '6M', '1Y', '3Y', '5Y', '10Y')",
        )
