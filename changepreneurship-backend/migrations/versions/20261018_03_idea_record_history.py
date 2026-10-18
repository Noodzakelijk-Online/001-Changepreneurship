"""Add append-only versioned idea snapshots.

Revision ID: idea_record_history
Revises: optional_insolvency_followup
"""

from alembic import op
import sqlalchemy as sa


revision = 'idea_record_history'
down_revision = 'optional_insolvency_followup'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'idea_record',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
        sa.Column('venture_id', sa.Integer(), sa.ForeignKey('venture_record.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('snapshot', sa.JSON(), nullable=False),
        sa.Column('source_label', sa.String(32), nullable=False),
        sa.Column('source_version', sa.String(64), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        sa.CheckConstraint('version > 0', name='ck_idea_record_positive_version'),
        sa.CheckConstraint(
            "source_label IN ('PHASE2_ASSESSMENT', 'FOUNDER_EDIT', 'NEW_VENTURE')",
            name='ck_idea_record_source_label',
        ),
        sa.CheckConstraint('length(source_version) = 64', name='ck_idea_record_source_version_sha256'),
        sa.UniqueConstraint('venture_id', 'version', name='uq_idea_record_venture_version'),
    )
    op.create_index(
        'ix_idea_record_owner_venture_created',
        'idea_record',
        ['user_id', 'venture_id', 'created_at'],
    )

    if op.get_bind().dialect.name == 'postgresql':
        op.execute(sa.text("""
            CREATE OR REPLACE FUNCTION enforce_idea_record_append_only()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $$
            BEGIN
                IF TG_OP = 'TRUNCATE' THEN
                    RAISE EXCEPTION 'idea_record is append-only; truncation is forbidden'
                        USING ERRCODE = '55000';
                END IF;
                IF TG_OP = 'UPDATE' THEN
                    RAISE EXCEPTION 'idea_record is append-only; updates are forbidden'
                        USING ERRCODE = '55000';
                END IF;
                IF current_setting('app.idea_record_erasure_user_id', true)
                    IS DISTINCT FROM OLD.user_id::text THEN
                    RAISE EXCEPTION 'idea_record deletion requires matching account erasure context'
                        USING ERRCODE = '55000';
                END IF;
                RETURN OLD;
            END;
            $$;
        """))
        op.execute(sa.text(
            'CREATE TRIGGER idea_record_append_only_guard '
            'BEFORE UPDATE OR DELETE ON idea_record FOR EACH ROW '
            'EXECUTE FUNCTION enforce_idea_record_append_only()'
        ))
        op.execute(sa.text(
            'CREATE TRIGGER idea_record_truncate_guard '
            'BEFORE TRUNCATE ON idea_record FOR EACH STATEMENT '
            'EXECUTE FUNCTION enforce_idea_record_append_only()'
        ))


def downgrade():
    count = op.get_bind().execute(
        sa.text('SELECT COUNT(*) FROM idea_record')
    ).scalar_one()
    if count:
        raise RuntimeError('Cannot remove idea history while snapshots exist.')
    if op.get_bind().dialect.name == 'postgresql':
        op.execute(sa.text('DROP TRIGGER IF EXISTS idea_record_truncate_guard ON idea_record'))
        op.execute(sa.text('DROP TRIGGER IF EXISTS idea_record_append_only_guard ON idea_record'))
        op.execute(sa.text('DROP FUNCTION IF EXISTS enforce_idea_record_append_only()'))
    op.drop_index('ix_idea_record_owner_venture_created', table_name='idea_record')
    op.drop_table('idea_record')
