"""Sprint 3 — Add SMTP fields to external_connection + create email_send_log

Adds smtp_host/smtp_port/smtp_username columns so an EMAIL platform
ExternalConnection can hold "send via my own SMTP account" credentials
(the password itself is stored in the existing encrypted access_token
column) — this is the CEO §11.1 "connects via the user's own account"
model, not a platform-wide relay.

email_send_log is the audit trail for the real (non-sandbox) email executor,
mirroring sandbox_execution_log's fields.

Revision ID: 20260709_02_smtp_email_log
Revises: 20260709_01_credit_ledger
Create Date: 2026-07-09 00:00:00
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers
revision = '20260709_02_smtp_email_log'
down_revision = '20260709_01_credit_ledger'
branch_labels = None
depends_on = None


def _has_column(table_name, column_name):
    columns = sa.inspect(op.get_bind()).get_columns(table_name)
    return any(column['name'] == column_name for column in columns)


def _has_table(table_name):
    return table_name in sa.inspect(op.get_bind()).get_table_names()


def _has_index(table_name, index_name):
    return any(index['name'] == index_name for index in sa.inspect(op.get_bind()).get_indexes(table_name))


def upgrade():
    if not _has_column('external_connection', 'smtp_host'):
        op.add_column('external_connection', sa.Column('smtp_host', sa.String(255), nullable=True))
    if not _has_column('external_connection', 'smtp_port'):
        op.add_column('external_connection', sa.Column('smtp_port', sa.Integer(), nullable=True))
    if not _has_column('external_connection', 'smtp_username'):
        op.add_column('external_connection', sa.Column('smtp_username', sa.String(255), nullable=True))

    if not _has_table('email_send_log'):
        op.create_table(
            'email_send_log',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('venture_id', sa.Integer(), nullable=True),
            sa.Column('action_id', sa.Integer(), sa.ForeignKey('user_action.id', ondelete='CASCADE'), nullable=False),
            sa.Column('connection_id', sa.Integer(), sa.ForeignKey('external_connection.id', ondelete='SET NULL'), nullable=True),
            sa.Column('recipient_email', sa.String(255), nullable=False),
            sa.Column('subject', sa.String(255), nullable=True),
            sa.Column('content_hash', sa.String(64), nullable=False),
            sa.Column('status', sa.String(20), nullable=False, server_default='PENDING'),  # PENDING|SENT|FAILED
            sa.Column('smtp_response', sa.String(500), nullable=True),
            sa.Column('sent_at', sa.DateTime(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('now()')),
            sa.PrimaryKeyConstraint('id'),
        )
    if not _has_index('email_send_log', 'ix_email_send_log_user_id'):
        op.create_index('ix_email_send_log_user_id', 'email_send_log', ['user_id'])
    if not _has_index('email_send_log', 'ix_email_send_log_action_id'):
        op.create_index('ix_email_send_log_action_id', 'email_send_log', ['action_id'])


def downgrade():
    op.drop_index('ix_email_send_log_action_id', table_name='email_send_log')
    op.drop_index('ix_email_send_log_user_id', table_name='email_send_log')
    op.drop_table('email_send_log')
    op.drop_column('external_connection', 'smtp_username')
    op.drop_column('external_connection', 'smtp_port')
    op.drop_column('external_connection', 'smtp_host')
