"""Persist private knowledge routing separately from founder-visible records.

Revision ID: 20260720_03_private_knowledge_context
Revises: widen_alembic_version_column
"""
from alembic import op
import sqlalchemy as sa


revision = "20260720_03_private_knowledge_context"
down_revision = "widen_alembic_version_column"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "venture_component_record",
        sa.Column("brain_context_json", sa.Text(), nullable=False, server_default="{}"),
    )
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table(
            "venture_component_record",
            reflect_kwargs={"resolve_fks": False},
        ) as batch_op:
            batch_op.alter_column("brain_context_json", existing_type=sa.Text(), server_default=None)
    else:
        op.alter_column("venture_component_record", "brain_context_json", server_default=None)


def downgrade() -> None:
    op.drop_column("venture_component_record", "brain_context_json")
