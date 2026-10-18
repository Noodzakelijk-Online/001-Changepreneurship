"""Add durable one-to-one provenance for legacy MVP action migration.

Revision ID: legacy_action_migration_map
Revises: institutional_pricing
"""

from alembic import op
import sqlalchemy as sa


revision = 'legacy_action_migration_map'
down_revision = 'institutional_pricing'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'legacy_action_migration_map',
        sa.Column('legacy_action_id', sa.Integer(), primary_key=True),
        sa.Column(
            'canonical_action_id',
            sa.Integer(),
            sa.ForeignKey('user_action.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column(
            'user_id',
            sa.Integer(),
            sa.ForeignKey('user.id', ondelete='CASCADE'),
            nullable=False,
        ),
        sa.Column('legacy_fingerprint', sa.String(64), nullable=False),
        sa.Column(
            'migrated_at',
            sa.DateTime(),
            nullable=False,
            server_default=sa.text('CURRENT_TIMESTAMP'),
        ),
        sa.UniqueConstraint(
            'canonical_action_id',
            name='uq_legacy_action_migration_map_canonical_action_id',
        ),
    )
    op.create_index(
        'ix_legacy_action_migration_map_user_id',
        'legacy_action_migration_map',
        ['user_id'],
    )


def downgrade():
    op.drop_index(
        'ix_legacy_action_migration_map_user_id',
        table_name='legacy_action_migration_map',
    )
    op.drop_table('legacy_action_migration_map')
