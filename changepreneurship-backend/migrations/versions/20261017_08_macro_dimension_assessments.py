"""Persist source-labelled macro-dimension assessment snapshots.

Revision ID: macro_dimension_assessments
Revises: prevented_harm_records
"""
from alembic import op
import sqlalchemy as sa


revision = "macro_dimension_assessments"
down_revision = "prevented_harm_records"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "founder_readiness_profile",
        sa.Column("macro_dimension_assessments", sa.JSON(), nullable=False, server_default="{}"),
    )


def downgrade():
    op.drop_column("founder_readiness_profile", "macro_dimension_assessments")
