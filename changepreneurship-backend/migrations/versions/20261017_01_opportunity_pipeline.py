"""Add an owner-scoped venture opportunity pipeline and stage history.

Revision ID: opportunity_pipeline
Revises: phase6_document_content
"""
from alembic import op
import sqlalchemy as sa


revision = 'opportunity_pipeline'
down_revision = 'phase6_document_content'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'opportunity_record',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
        sa.Column('venture_id', sa.Integer(), sa.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True),
        sa.Column('contact_record_id', sa.Integer(), sa.ForeignKey('contact_record.id', ondelete='SET NULL'), nullable=True),
        sa.Column('opportunity_type', sa.String(30), nullable=False),
        sa.Column('title', sa.String(200), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('stage', sa.String(30), nullable=False, server_default='DISCOVERED'),
        sa.Column('estimated_value', sa.Numeric(12, 2), nullable=True),
        sa.Column('currency', sa.String(3), nullable=True),
        sa.Column('expected_decision_at', sa.Date(), nullable=True),
        sa.Column('source_action_id', sa.Integer(), sa.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True),
        sa.Column('source_evidence_id', sa.Integer(), sa.ForeignKey('evidence_ledger_entry.id', ondelete='SET NULL'), nullable=True),
        sa.Column('source_version', sa.String(100), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        sa.CheckConstraint(
            "opportunity_type IN ('CUSTOMER', 'PILOT', 'GRANT', 'MENTOR', 'COFOUNDER', 'FUNDER', 'PARTNER', 'SALE', 'OTHER')",
            name='ck_opportunity_record_type',
        ),
        sa.CheckConstraint(
            "stage IN ('DISCOVERED', 'QUALIFIED', 'ENGAGED', 'COMMITTED', 'WON', 'LOST', 'PAUSED')",
            name='ck_opportunity_record_stage',
        ),
    )
    op.create_index(
        'ix_opportunity_record_owner_venture_updated',
        'opportunity_record',
        ['user_id', 'venture_id', 'updated_at'],
    )

    op.create_table(
        'opportunity_stage_record',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
        sa.Column('opportunity_id', sa.Integer(), sa.ForeignKey('opportunity_record.id', ondelete='CASCADE'), nullable=False),
        sa.Column('from_stage', sa.String(30), nullable=True),
        sa.Column('to_stage', sa.String(30), nullable=False),
        sa.Column('change_reason', sa.String(500), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
    )
    op.create_index(
        'ix_opportunity_stage_record_owner_opportunity_created',
        'opportunity_stage_record',
        ['user_id', 'opportunity_id', 'created_at'],
    )


def downgrade():
    op.drop_index('ix_opportunity_stage_record_owner_opportunity_created', table_name='opportunity_stage_record')
    op.drop_table('opportunity_stage_record')
    op.drop_index('ix_opportunity_record_owner_venture_updated', table_name='opportunity_record')
    op.drop_table('opportunity_record')
