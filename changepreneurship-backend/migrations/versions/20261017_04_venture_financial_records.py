"""Add append-only, source-labelled venture financial records.

Revision ID: venture_financial_records
Revises: legacy_action_migration_map
"""

from alembic import op
import sqlalchemy as sa


revision = 'venture_financial_records'
down_revision = 'legacy_action_migration_map'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'financial_record',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
        sa.Column('venture_id', sa.Integer(), sa.ForeignKey('venture_record.id', ondelete='RESTRICT'), nullable=True),
        sa.Column('record_kind', sa.String(30), nullable=False),
        sa.Column('record_basis', sa.String(20), nullable=False),
        sa.Column('amount', sa.Numeric(14, 2), nullable=False),
        sa.Column('currency', sa.String(3), nullable=True),
        sa.Column('unit', sa.String(20), nullable=True),
        sa.Column('period_start', sa.Date(), nullable=False),
        sa.Column('period_end', sa.Date(), nullable=True),
        sa.Column('source_label', sa.String(120), nullable=False),
        sa.Column('source_note', sa.String(1000), nullable=True),
        sa.Column('source_evidence_id', sa.Integer(), sa.ForeignKey('evidence_ledger_entry.id', ondelete='RESTRICT'), nullable=True),
        sa.Column('source_version', sa.String(100), nullable=True),
        sa.Column(
            'supersedes_record_id',
            sa.Integer(),
            sa.ForeignKey(
                'financial_record.id',
                ondelete='CASCADE',
            ),
            nullable=True,
        ),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        sa.CheckConstraint(
            "record_kind IN ('COST', 'REVENUE', 'RUNWAY', 'BUDGET', 'FUNDING_NEED', 'SPENDING_LIMIT', 'CASH_OBSERVATION')",
            name='ck_financial_record_kind',
        ),
        sa.CheckConstraint(
            "record_basis IN ('ACTUAL', 'OBSERVED', 'FORECAST', 'BUDGET', 'TARGET')",
            name='ck_financial_record_basis',
        ),
        sa.CheckConstraint(
            "(record_kind = 'RUNWAY' AND unit = 'MONTHS' AND currency IS NULL) OR "
            "(record_kind <> 'RUNWAY' AND unit IS NULL AND currency IS NOT NULL)",
            name='ck_financial_record_measure',
        ),
        sa.CheckConstraint(
            "currency IS NULL OR (length(currency) = 3 AND currency = upper(currency))",
            name='ck_financial_record_currency_code',
        ),
        sa.CheckConstraint('amount >= 0', name='ck_financial_record_nonnegative_amount'),
        sa.CheckConstraint(
            'period_start IS NULL OR period_end IS NULL OR period_start <= period_end',
            name='ck_financial_record_period_order',
        ),
    )
    op.create_index(
        'ix_financial_record_owner_venture_created',
        'financial_record',
        ['user_id', 'venture_id', 'created_at'],
    )
    op.create_index(
        'uq_financial_record_single_successor',
        'financial_record',
        ['supersedes_record_id'],
        unique=True,
        postgresql_where=sa.text('supersedes_record_id IS NOT NULL'),
        sqlite_where=sa.text('supersedes_record_id IS NOT NULL'),
    )


def downgrade():
    op.drop_index('uq_financial_record_single_successor', table_name='financial_record')
    op.drop_index('ix_financial_record_owner_venture_created', table_name='financial_record')
    op.drop_table('financial_record')
