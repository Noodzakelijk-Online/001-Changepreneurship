"""Store auditable, source-labelled prevented-harm reports.

Revision ID: prevented_harm_records
Revises: outcome_capture_idempotency
"""
from alembic import op
import sqlalchemy as sa


revision = "prevented_harm_records"
down_revision = "outcome_capture_idempotency"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "mvp_metric_prevented_harm_record",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("user.id", ondelete="CASCADE"), nullable=False),
        sa.Column("warning_id", sa.Integer(), sa.ForeignKey("mvp_metric_hard_blocker_metric.id", ondelete="CASCADE"), nullable=False),
        sa.Column("safer_action_id", sa.Integer(), sa.ForeignKey("mvp_user_action.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_kind", sa.String(length=24), nullable=False, server_default="SELF_REPORTED"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.UniqueConstraint("warning_id", name="uq_prevented_harm_warning"),
        sa.CheckConstraint(
            "source_kind IN ('SELF_REPORTED', 'PLATFORM_OBSERVED')",
            name="ck_prevented_harm_source_kind",
        ),
    )
    op.create_index(
        "ix_prevented_harm_owner_created",
        "mvp_metric_prevented_harm_record",
        ["user_id", "created_at"],
    )


def downgrade():
    op.drop_index("ix_prevented_harm_owner_created", table_name="mvp_metric_prevented_harm_record")
    op.drop_table("mvp_metric_prevented_harm_record")
