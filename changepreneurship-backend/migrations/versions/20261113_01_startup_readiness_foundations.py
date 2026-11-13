"""Add email verification, auth recovery, viral validation loops, share links, and aggregate funnel metrics."""
from alembic import op
import sqlalchemy as sa

revision = 'startup_readiness_foundations'
down_revision = 'insights_approval_consumption'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('user') as table:
        table.add_column(
            sa.Column(
                'email_verified',
                sa.Boolean(),
                nullable=False,
                server_default=sa.true(),
            )
        )
        table.add_column(sa.Column('email_verified_at', sa.DateTime(), nullable=True))
        table.add_column(sa.Column('terms_accepted_at', sa.DateTime(), nullable=True))

    with op.batch_alter_table('credit_account') as table:
        table.add_column(
            sa.Column(
                'starter_credits_granted',
                sa.Boolean(),
                nullable=False,
                server_default=sa.true(),
            )
        )

    op.create_table(
        'user_auth_token',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column(
            'user_id',
            sa.Integer(),
            sa.ForeignKey('user.id', ondelete='CASCADE'),
            nullable=False,
        ),
        sa.Column('purpose', sa.String(32), nullable=False),
        sa.Column('token_hash', sa.String(64), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('consumed_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "purpose IN ('email_verification', 'password_reset')",
            name='ck_user_auth_token_purpose',
        ),
        sa.UniqueConstraint('token_hash', name='uq_user_auth_token_hash'),
    )
    op.create_index('ix_user_auth_token_user_id', 'user_auth_token', ['user_id'])
    op.create_index(
        'ix_user_auth_token_user_purpose',
        'user_auth_token',
        ['user_id', 'purpose'],
    )

    op.create_table(
        'validation_survey_link',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column(
            'user_id',
            sa.Integer(),
            sa.ForeignKey('user.id', ondelete='CASCADE'),
            nullable=False,
        ),
        sa.Column(
            'venture_id',
            sa.Integer(),
            sa.ForeignKey('venture_record.id', ondelete='SET NULL'),
            nullable=True,
        ),
        sa.Column(
            'assumption_id',
            sa.Integer(),
            sa.ForeignKey('assumption_record.id', ondelete='SET NULL'),
            nullable=True,
        ),
        sa.Column('slug', sa.String(48), nullable=False),
        sa.Column('title', sa.String(200), nullable=False),
        sa.Column('problem_prompt', sa.Text(), nullable=False),
        sa.Column('target_segment', sa.String(160), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('response_count', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.UniqueConstraint('slug', name='uq_validation_survey_link_slug'),
    )
    op.create_index(
        'ix_validation_survey_link_user_id',
        'validation_survey_link',
        ['user_id'],
    )

    op.create_table(
        'validation_survey_response',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column(
            'survey_link_id',
            sa.Integer(),
            sa.ForeignKey('validation_survey_link.id', ondelete='CASCADE'),
            nullable=False,
        ),
        sa.Column(
            'user_id',
            sa.Integer(),
            sa.ForeignKey('user.id', ondelete='CASCADE'),
            nullable=False,
        ),
        sa.Column('pain_severity', sa.Integer(), nullable=False),
        sa.Column('problem_frequency', sa.String(40), nullable=False),
        sa.Column('current_workaround', sa.String(500), nullable=True),
        sa.Column('open_feedback', sa.Text(), nullable=False),
        sa.Column('would_try_solution', sa.Boolean(), nullable=False),
        sa.Column(
            'evidence_entry_id',
            sa.Integer(),
            sa.ForeignKey('evidence_ledger_entry.id', ondelete='SET NULL'),
            nullable=True,
        ),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            'pain_severity >= 1 AND pain_severity <= 5',
            name='ck_validation_survey_pain_severity',
        ),
    )
    op.create_index(
        'ix_validation_survey_response_survey_link_id',
        'validation_survey_response',
        ['survey_link_id'],
    )
    op.create_index(
        'ix_validation_survey_response_user_id',
        'validation_survey_response',
        ['user_id'],
    )

    op.create_table(
        'deliverable_share_link',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column(
            'user_id',
            sa.Integer(),
            sa.ForeignKey('user.id', ondelete='CASCADE'),
            nullable=False,
        ),
        sa.Column(
            'venture_id',
            sa.Integer(),
            sa.ForeignKey('venture_record.id', ondelete='SET NULL'),
            nullable=True,
        ),
        sa.Column('phase_key', sa.String(32), nullable=False),
        sa.Column('token_hash', sa.String(64), nullable=False),
        sa.Column('title', sa.String(200), nullable=False),
        sa.Column('snapshot_json', sa.Text(), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=True),
        sa.Column('revoked_at', sa.DateTime(), nullable=True),
        sa.Column('view_count', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.UniqueConstraint('token_hash', name='uq_deliverable_share_link_token_hash'),
    )
    op.create_index(
        'ix_deliverable_share_link_user_id',
        'deliverable_share_link',
        ['user_id'],
    )

    op.create_table(
        'funnel_daily_metric',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('metric_date', sa.Date(), nullable=False),
        sa.Column('event_name', sa.String(64), nullable=False),
        sa.Column('locale', sa.String(8), nullable=False),
        sa.Column('event_count', sa.Integer(), nullable=False),
        sa.UniqueConstraint(
            'metric_date',
            'event_name',
            'locale',
            name='uq_funnel_daily_metric_date_event_locale',
        ),
    )
    op.create_index(
        'ix_funnel_daily_metric_date',
        'funnel_daily_metric',
        ['metric_date'],
    )


def downgrade():
    op.drop_index('ix_funnel_daily_metric_date', table_name='funnel_daily_metric')
    op.drop_table('funnel_daily_metric')

    op.drop_index('ix_deliverable_share_link_user_id', table_name='deliverable_share_link')
    op.drop_table('deliverable_share_link')

    op.drop_index(
        'ix_validation_survey_response_user_id',
        table_name='validation_survey_response',
    )
    op.drop_index(
        'ix_validation_survey_response_survey_link_id',
        table_name='validation_survey_response',
    )
    op.drop_table('validation_survey_response')

    op.drop_index(
        'ix_validation_survey_link_user_id',
        table_name='validation_survey_link',
    )
    op.drop_table('validation_survey_link')

    op.drop_index('ix_user_auth_token_user_purpose', table_name='user_auth_token')
    op.drop_index('ix_user_auth_token_user_id', table_name='user_auth_token')
    op.drop_table('user_auth_token')

    with op.batch_alter_table('credit_account') as table:
        table.drop_column('starter_credits_granted')

    with op.batch_alter_table('user') as table:
        table.drop_column('terms_accepted_at')
        table.drop_column('email_verified_at')
        table.drop_column('email_verified')
