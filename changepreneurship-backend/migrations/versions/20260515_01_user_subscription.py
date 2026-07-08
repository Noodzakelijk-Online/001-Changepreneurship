"""TASK-17 — Add user_subscription table

Tracks per-user subscription tier and status for the pricing tier model.

Tiers: FREE, EXPLORER, BUILDER, PRO
Status: ACTIVE, CANCELLED, EXPIRED, TRIALING

Revision ID: 20260515_01_user_subscription
Revises: p22_sandbox_executor
Create Date: 2026-05-15 00:00:00
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers
revision = '20260515_01_user_subscription'
down_revision = 'p22_sandbox_executor'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'user_subscription',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
        sa.Column('tier', sa.String(20), nullable=False, server_default='FREE'),
        sa.Column('status', sa.String(20), nullable=False, server_default='ACTIVE'),
        sa.Column('period_start', sa.DateTime(), nullable=True),
        sa.Column('period_end', sa.DateTime(), nullable=True),
        sa.Column('stripe_customer_id', sa.String(120), nullable=True),
        sa.Column('stripe_subscription_id', sa.String(120), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', name='uq_user_subscription_user_id'),
    )
    op.create_index('ix_user_subscription_user_id', 'user_subscription', ['user_id'], unique=True)


def downgrade():
    op.drop_index('ix_user_subscription_user_id', table_name='user_subscription')
    op.drop_table('user_subscription')
