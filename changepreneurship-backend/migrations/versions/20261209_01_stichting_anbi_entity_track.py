"""Add nullable entity_track and legal_form columns to venture_record for Stichting/ANBI track."""
from alembic import op
import sqlalchemy as sa

revision = 'stichting_anbi_entity_track'
down_revision = 'startup_readiness_foundations'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('venture_record') as table:
        table.add_column(sa.Column('entity_track', sa.String(20), nullable=True))
        table.add_column(sa.Column('legal_form', sa.String(30), nullable=True))


def downgrade():
    with op.batch_alter_table('venture_record') as table:
        table.drop_column('legal_form')
        table.drop_column('entity_track')
