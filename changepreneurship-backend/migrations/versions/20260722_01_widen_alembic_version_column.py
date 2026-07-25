"""widen alembic_version.version_num column

Several revision ids introduced on 2026-07-20 (e.g.
20260720_03_private_knowledge_context, 20260720_06_stripe_credit_replenishment)
are longer than 32 characters. Alembic's own bootstrap SQL, and this project's
migrate_upgrade.py fresh/legacy stamping, both created that column as
VARCHAR(32), so any DB that reaches this point crashes with
StringDataRightTruncation the moment alembic tries to record one of those
longer ids. Widen the column before any migration needs to write one.

Revision ID: widen_alembic_version_column
Revises: 20260720_02_venture_components
Create Date: 2026-07-22

This revision is the direct predecessor of 20260720_03_private_knowledge_context;
it therefore runs before every later revision whose id exceeds VARCHAR(32).
"""
from alembic import op
import sqlalchemy as sa


revision = 'widen_alembic_version_column'
down_revision = '20260720_02_venture_components'
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_bind().dialect.name == 'sqlite':
        return
    op.alter_column(
        'alembic_version',
        'version_num',
        existing_type=sa.String(length=32),
        type_=sa.String(length=255),
    )


def downgrade() -> None:
    if op.get_bind().dialect.name == 'sqlite':
        return
    op.alter_column(
        'alembic_version',
        'version_num',
        existing_type=sa.String(length=255),
        type_=sa.String(length=32),
    )
