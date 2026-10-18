"""Add separately consented, self-reported 10-year insolvency outcome.

Revision ID: optional_insolvency_followup
Revises: outcome_checkpoint_horizon
"""

from alembic import op
import sqlalchemy as sa


revision = "optional_insolvency_followup"
down_revision = "outcome_checkpoint_horizon"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("venture_outcome_follow_up_response") as batch_op:
        batch_op.add_column(sa.Column("insolvency_status", sa.String(24), nullable=True))
        batch_op.add_column(sa.Column("insolvency_event_date", sa.Date(), nullable=True))
        batch_op.create_check_constraint(
            "ck_outcome_response_insolvency_status",
            "insolvency_status IS NULL OR insolvency_status IN "
            "('BANKRUPTCY', 'INSOLVENCY', 'NO_KNOWN_EVENT', 'UNKNOWN', 'PREFER_NOT_TO_SAY')",
        )
        batch_op.create_check_constraint(
            "ck_outcome_response_insolvency_date_requires_event",
            "insolvency_event_date IS NULL OR insolvency_status IN ('BANKRUPTCY', 'INSOLVENCY')",
        )


def downgrade():
    connection = op.get_bind()
    existing = connection.execute(
        sa.text(
            "SELECT COUNT(*) FROM venture_outcome_follow_up_response "
            "WHERE insolvency_status IS NOT NULL OR insolvency_event_date IS NOT NULL"
        )
    ).scalar_one()
    if existing:
        raise RuntimeError(
            "Cannot remove optional insolvency follow-up fields while responses exist."
        )

    with op.batch_alter_table("venture_outcome_follow_up_response") as batch_op:
        batch_op.drop_constraint(
            "ck_outcome_response_insolvency_date_requires_event", type_="check"
        )
        batch_op.drop_constraint("ck_outcome_response_insolvency_status", type_="check")
        batch_op.drop_column("insolvency_event_date")
        batch_op.drop_column("insolvency_status")
