"""Complete the standard record for each venture component.

Revision ID: 20260720_05_complete_component_record
Revises: 20260720_04_token_usage_receipts
"""
from alembic import op
import sqlalchemy as sa


revision = "20260720_05_complete_component_record"
down_revision = "20260720_04_token_usage_receipts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("venture_component_record", sa.Column("definition", sa.Text(), nullable=True))
    for name in ("boundaries", "activities", "business_rules", "metric_thresholds"):
        op.add_column(
            "venture_component_record",
            sa.Column(f"{name}_json", sa.Text(), nullable=False, server_default="[]"),
        )
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table(
            "venture_component_record",
            reflect_kwargs={"resolve_fks": False},
        ) as batch_op:
            for name in ("boundaries", "activities", "business_rules", "metric_thresholds"):
                batch_op.alter_column(f"{name}_json", existing_type=sa.Text(), server_default=None)
    else:
        for name in ("boundaries", "activities", "business_rules", "metric_thresholds"):
            op.alter_column("venture_component_record", f"{name}_json", server_default=None)


def downgrade() -> None:
    for name in ("metric_thresholds", "business_rules", "activities", "boundaries"):
        op.drop_column("venture_component_record", f"{name}_json")
    op.drop_column("venture_component_record", "definition")
