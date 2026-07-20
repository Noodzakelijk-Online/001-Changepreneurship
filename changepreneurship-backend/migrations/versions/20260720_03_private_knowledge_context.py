"""Persist private knowledge routing separately from founder-visible records.

Revision ID: 20260720_03_private_knowledge_context
Revises: 20260720_02_venture_components
"""
from alembic import op
import sqlalchemy as sa


revision = "20260720_03_private_knowledge_context"
down_revision = "20260720_02_venture_components"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "venture_component_record",
        sa.Column("brain_context_json", sa.Text(), nullable=False, server_default="{}"),
    )
    op.alter_column("venture_component_record", "brain_context_json", server_default=None)


def downgrade() -> None:
    op.drop_column("venture_component_record", "brain_context_json")
