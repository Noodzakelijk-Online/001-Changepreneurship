"""Sprint 2 — Add credit_account and credit_ledger_entry tables

Venture Credits metering layer (CEO §8.1). See src/models/credits.py.

Revision ID: 20260709_01_credit_ledger
Revises: 20260515_01_user_subscription
Create Date: 2026-07-09 00:00:00
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers
revision = '20260709_01_credit_ledger'
down_revision = '20260515_01_user_subscription'
branch_labels = None
depends_on = None


def _has_table(table_name):
    return table_name in sa.inspect(op.get_bind()).get_table_names()


def _has_index(table_name, index_name):
    return any(index['name'] == index_name for index in sa.inspect(op.get_bind()).get_indexes(table_name))


def upgrade():
    if not _has_table('credit_account'):
        op.create_table(
            'credit_account',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('balance', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('monthly_cap', sa.Integer(), nullable=True),
            sa.Column('monthly_spend', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('cycle_started_at', sa.DateTime(), nullable=False, server_default=sa.text('now()')),
            sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('now()')),
            sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('now()')),
            sa.PrimaryKeyConstraint('id'),
            sa.UniqueConstraint('user_id', name='uq_credit_account_user_id'),
        )
    if not _has_index('credit_account', 'ix_credit_account_user_id'):
        op.create_index('ix_credit_account_user_id', 'credit_account', ['user_id'], unique=True)

    if not _has_table('credit_ledger_entry'):
        op.create_table(
            'credit_ledger_entry',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('account_id', sa.Integer(), sa.ForeignKey('credit_account.id', ondelete='CASCADE'), nullable=False),
            sa.Column('action_type', sa.String(80), nullable=False),
            sa.Column('category', sa.String(40), nullable=False),
            sa.Column('description', sa.String(255), nullable=True),
            sa.Column('actual_cost_eur', sa.Float(), nullable=False, server_default='0'),
            sa.Column('billed_credits', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('balance_after', sa.Integer(), nullable=False),
            sa.Column('status', sa.String(20), nullable=False, server_default='CHARGED'),
            sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('now()')),
            sa.Column('refunded_at', sa.DateTime(), nullable=True),
            sa.PrimaryKeyConstraint('id'),
        )
    if not _has_index('credit_ledger_entry', 'ix_credit_ledger_entry_user_id'):
        op.create_index('ix_credit_ledger_entry_user_id', 'credit_ledger_entry', ['user_id'])
    if not _has_index('credit_ledger_entry', 'ix_credit_ledger_entry_created_at'):
        op.create_index('ix_credit_ledger_entry_created_at', 'credit_ledger_entry', ['created_at'])


def downgrade():
    op.drop_index('ix_credit_ledger_entry_created_at', table_name='credit_ledger_entry')
    op.drop_index('ix_credit_ledger_entry_user_id', table_name='credit_ledger_entry')
    op.drop_table('credit_ledger_entry')
    op.drop_index('ix_credit_account_user_id', table_name='credit_account')
    op.drop_table('credit_account')
