"""Add persistent venture architecture component records.

Revision ID: 20260720_02_venture_components
Revises: 20260720_01_merge_heads
"""
from alembic import op
import sqlalchemy as sa


revision = "20260720_02_venture_components"
down_revision = "20260720_01_merge_heads"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "venture_component_record",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("venture_id", sa.Integer(), nullable=True),
        sa.Column("component_id", sa.String(length=100), nullable=False),
        sa.Column("component_name", sa.String(length=160), nullable=False),
        sa.Column("domain", sa.String(length=100), nullable=False),
        sa.Column("applicability", sa.String(length=40), nullable=False),
        sa.Column("lifecycle_status", sa.String(length=40), nullable=False),
        sa.Column("current_state", sa.Text(), nullable=True),
        sa.Column("desired_state", sa.Text(), nullable=True),
        sa.Column("maturity_level", sa.String(length=40), nullable=False),
        sa.Column("accountable_owner", sa.String(length=160), nullable=True),
        sa.Column("confidence_level", sa.String(length=40), nullable=False),
        *[sa.Column(f"{name}_json", sa.Text(), nullable=False) for name in (
            "contributors", "assumptions", "evidence", "inputs", "outputs", "dependencies", "stakeholders",
            "capabilities_resources", "processes", "resources", "policies", "data_systems", "financial_effects", "metrics", "risks_controls",
            "obligations", "decisions", "actions", "version_history",
        )],
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("target_date", sa.DateTime(), nullable=True),
        sa.Column("review_date", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"]),
        sa.ForeignKeyConstraint(["venture_id"], ["venture.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_venture_component_record_user_id", "venture_component_record", ["user_id"], unique=False)
    op.create_index("ix_venture_component_record_venture_id", "venture_component_record", ["venture_id"], unique=False)
    op.create_index("ix_venture_component_record_component_id", "venture_component_record", ["component_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_venture_component_record_component_id", table_name="venture_component_record")
    op.drop_index("ix_venture_component_record_venture_id", table_name="venture_component_record")
    op.drop_index("ix_venture_component_record_user_id", table_name="venture_component_record")
    op.drop_table("venture_component_record")
