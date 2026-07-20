"""Add idempotent payment references to the Venture Credit ledger.

Revision ID: 20260720_06_stripe_credit_replenishment
Revises: 20260720_05_complete_component_record
"""
from alembic import op
import sqlalchemy as sa


revision = "20260720_06_stripe_credit_replenishment"
down_revision = "20260720_05_complete_component_record"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("credit_ledger_entry", sa.Column("payment_provider", sa.String(length=40), nullable=True))
    op.add_column("credit_ledger_entry", sa.Column("provider_reference", sa.String(length=255), nullable=True))
    op.create_index("ix_credit_ledger_entry_provider_reference", "credit_ledger_entry", ["provider_reference"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_credit_ledger_entry_provider_reference", table_name="credit_ledger_entry")
    op.drop_column("credit_ledger_entry", "provider_reference")
    op.drop_column("credit_ledger_entry", "payment_provider")
