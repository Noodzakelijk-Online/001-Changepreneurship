"""P2-2: Add sandbox_execution_log table

Revision ID: p22_sandbox_executor
Revises: p11_vos_extended_records
Create Date: 2026-05-13
"""
from alembic import op
import sqlalchemy as sa


revision = 'p22_sandbox_executor'
down_revision = 'p11_vos_extended_records'
branch_labels = None
depends_on = None


def _table_exists(name: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(name)


def upgrade():
    if not _table_exists('sandbox_execution_log'):
        op.create_table(
            'sandbox_execution_log',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('venture_id', sa.Integer(), sa.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True),
            sa.Column('action_id', sa.Integer(), sa.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True),
            sa.Column('connection_id', sa.Integer(), nullable=True),
            sa.Column('executor_type', sa.String(50), nullable=False, server_default='SANDBOX_WEBHOOK'),
            sa.Column('execution_mode', sa.String(40), nullable=False, server_default='LIVE_EXTERNAL_SEND'),
            sa.Column('content_hash', sa.String(64), nullable=False),
            sa.Column('outbound_payload', sa.JSON(), nullable=False),
            sa.Column('external_request_id', sa.String(64), nullable=False),
            sa.Column('external_receipt_id', sa.String(64), nullable=True),
            sa.Column('execution_started_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
            sa.Column('execution_finished_at', sa.DateTime(), nullable=True),
            sa.Column('approval_id', sa.Integer(), nullable=True),
            sa.Column('approval_status', sa.String(30), nullable=True),
            sa.Column('result_summary', sa.Text(), nullable=True),
            sa.Column('status', sa.String(20), nullable=False, server_default='PENDING'),
            sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        )
        op.create_index('ix_sandbox_execution_log_user_id', 'sandbox_execution_log', ['user_id'])
        op.create_index('ix_sandbox_execution_log_action_id', 'sandbox_execution_log', ['action_id'])

    if not _table_exists('sandbox_receipt'):
        op.create_table(
            'sandbox_receipt',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('request_id', sa.String(64), nullable=False),
            sa.Column('receipt_id', sa.String(64), nullable=False, unique=True),
            sa.Column('action_id', sa.Integer(), nullable=True),
            sa.Column('user_id', sa.Integer(), nullable=True),
            sa.Column('action_type', sa.String(80), nullable=True),
            sa.Column('payload', sa.JSON(), nullable=False),
            sa.Column('received_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        )
        op.create_index('ix_sandbox_receipt_request_id', 'sandbox_receipt', ['request_id'])
        op.create_index('ix_sandbox_receipt_action_id', 'sandbox_receipt', ['action_id'])
        op.create_index('ix_sandbox_receipt_user_id', 'sandbox_receipt', ['user_id'])


def downgrade():
    op.drop_table('sandbox_receipt')
    op.drop_table('sandbox_execution_log')
