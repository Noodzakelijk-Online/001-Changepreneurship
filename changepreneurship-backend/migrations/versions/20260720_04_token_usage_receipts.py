"""Add provider token fields to usage receipts.

Revision ID: 20260720_04_token_usage_receipts
Revises: 20260720_03_private_knowledge_context
"""
from alembic import op
import sqlalchemy as sa


revision = "20260720_04_token_usage_receipts"
down_revision = "20260720_03_private_knowledge_context"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("credit_ledger_entry", sa.Column("input_tokens", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("credit_ledger_entry", sa.Column("output_tokens", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("credit_ledger_entry", sa.Column("provider", sa.String(length=80), nullable=True))
    op.add_column("credit_ledger_entry", sa.Column("model", sa.String(length=160), nullable=True))
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("credit_ledger_entry") as batch_op:
            batch_op.alter_column("input_tokens", existing_type=sa.Integer(), server_default=None)
            batch_op.alter_column("output_tokens", existing_type=sa.Integer(), server_default=None)
    else:
        op.alter_column("credit_ledger_entry", "input_tokens", server_default=None)
        op.alter_column("credit_ledger_entry", "output_tokens", server_default=None)


def downgrade() -> None:
    op.drop_column("credit_ledger_entry", "model")
    op.drop_column("credit_ledger_entry", "provider")
    op.drop_column("credit_ledger_entry", "output_tokens")
    op.drop_column("credit_ledger_entry", "input_tokens")
