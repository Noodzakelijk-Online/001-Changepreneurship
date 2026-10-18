"""Distinguish user-selected spending caps from retired tier allowances.

Revision ID: credit_user_monthly_cap
Revises: venture_sector_family
"""

from alembic import op
import sqlalchemy as sa


revision = 'credit_user_monthly_cap'
down_revision = 'venture_sector_family'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'credit_account',
        sa.Column(
            'monthly_cap_user_set',
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
def downgrade():
    op.drop_column('credit_account', 'monthly_cap_user_set')
