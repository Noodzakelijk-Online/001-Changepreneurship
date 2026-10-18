"""Add human-reviewed institutional pricing requests and ledger rate snapshots.

Revision ID: institutional_pricing
Revises: opportunity_pipeline
"""

from alembic import op
import sqlalchemy as sa


revision = 'institutional_pricing'
down_revision = 'opportunity_pipeline'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'credit_ledger_entry',
        sa.Column(
            'markup_multiplier',
            sa.Numeric(4, 2),
            nullable=False,
            server_default=sa.text('2.5'),
        ),
    )
    op.create_table(
        'institutional_verification_request',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column(
            'user_id', sa.Integer(),
            sa.ForeignKey('user.id', ondelete='CASCADE'),
            nullable=False,
        ),
        sa.Column('institution_type', sa.String(20), nullable=False),
        sa.Column('organization_name', sa.String(200), nullable=False),
        sa.Column('official_website', sa.String(500), nullable=False),
        sa.Column('status', sa.String(20), nullable=False, server_default='PENDING'),
        sa.Column('submitted_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('reviewed_at', sa.DateTime(), nullable=True),
        sa.Column(
            'reviewer_user_id', sa.Integer(),
            sa.ForeignKey('user.id', ondelete='SET NULL'),
            nullable=True,
        ),
        sa.Column('review_note', sa.String(500), nullable=True),
        sa.CheckConstraint(
            "institution_type IN ('UNIVERSITY', 'INCUBATOR', 'NONPROFIT')",
            name='ck_institutional_verification_type',
        ),
        sa.CheckConstraint(
            "status IN ('PENDING', 'VERIFIED', 'REJECTED', 'REVOKED')",
            name='ck_institutional_verification_status',
        ),
    )
    op.create_index(
        'ix_institutional_verification_request_user_id',
        'institutional_verification_request', ['user_id'],
    )
    op.create_index(
        'ix_institutional_verification_status_submitted',
        'institutional_verification_request', ['status', 'submitted_at'],
    )
    op.create_index(
        'ix_institutional_verification_user_submitted',
        'institutional_verification_request', ['user_id', 'submitted_at', 'id'],
    )


def downgrade():
    op.drop_index(
        'ix_institutional_verification_user_submitted',
        table_name='institutional_verification_request',
    )
    op.drop_index(
        'ix_institutional_verification_status_submitted',
        table_name='institutional_verification_request',
    )
    op.drop_index(
        'ix_institutional_verification_request_user_id',
        table_name='institutional_verification_request',
    )
    op.drop_table('institutional_verification_request')
    op.drop_column('credit_ledger_entry', 'markup_multiplier')
