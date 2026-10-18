"""Add durable confirmation records for high-consequence actions.

Revision ID: commitment_confirmation
Revises: credit_user_monthly_cap
"""
from alembic import op
import sqlalchemy as sa


revision = 'commitment_confirmation'
down_revision = 'credit_user_monthly_cap'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'commitment_confirmation',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column(
            'user_id',
            sa.Integer(),
            sa.ForeignKey('user.id', ondelete='CASCADE'),
            nullable=False,
        ),
        sa.Column(
            'action_id',
            sa.Integer(),
            sa.ForeignKey('user_action.id', ondelete='CASCADE'),
            nullable=False,
        ),
        sa.Column('commitment_type', sa.String(length=40), nullable=False),
        sa.Column('action_fingerprint', sa.String(length=64), nullable=False),
        sa.Column('disclosure_version', sa.String(length=80), nullable=False),
        sa.Column('confirmed_at', sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            'user_id', 'action_id', 'commitment_type', 'action_fingerprint',
            'disclosure_version',
            name='uq_commitment_confirmation_action_fingerprint',
        ),
    )
    op.create_index(
        'ix_commitment_confirmation_user_id',
        'commitment_confirmation',
        ['user_id'],
    )
    op.create_index(
        'ix_commitment_confirmation_action_id',
        'commitment_confirmation',
        ['action_id'],
    )


def downgrade():
    op.drop_index('ix_commitment_confirmation_action_id', table_name='commitment_confirmation')
    op.drop_index('ix_commitment_confirmation_user_id', table_name='commitment_confirmation')
    op.drop_table('commitment_confirmation')
