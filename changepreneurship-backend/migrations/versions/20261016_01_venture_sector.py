"""Add optional sector-family classification to venture records.

Revision ID: venture_sector_family
Revises: credit_purchase_reversals
"""

from alembic import op
import sqlalchemy as sa


revision = 'venture_sector_family'
down_revision = 'credit_purchase_reversals'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('venture_record', sa.Column('sector', sa.String(length=80), nullable=True))


def downgrade():
    op.drop_column('venture_record', 'sector')
