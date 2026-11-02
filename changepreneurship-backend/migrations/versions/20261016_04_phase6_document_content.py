"""Store generated document bodies separately from document metadata.

Revision ID: phase6_document_content
Revises: commitment_confirmation
"""
from alembic import op
import sqlalchemy as sa


revision = 'phase6_document_content'
down_revision = 'commitment_confirmation'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'document_record',
        sa.Column('document_content', sa.JSON(), nullable=True),
    )


def downgrade():
    op.drop_column('document_record', 'document_content')
