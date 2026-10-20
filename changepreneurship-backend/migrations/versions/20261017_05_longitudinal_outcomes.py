"""Add owner-scoped longitudinal venture outcome records.

Revision ID: longitudinal_outcomes
Revises: venture_financial_records
"""
from alembic import op
import sqlalchemy as sa


revision = "longitudinal_outcomes"
down_revision = "venture_financial_records"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "exit_snapshot_record",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("user.id", ondelete="CASCADE"), nullable=False),
        sa.Column("venture_id", sa.Integer(), sa.ForeignKey("venture_record.id", ondelete="SET NULL"), nullable=True),
        sa.Column("last_active_phase", sa.Integer(), nullable=True),
        sa.Column("outcome_status", sa.String(20), nullable=False, server_default="UNKNOWN"),
        sa.Column("activation_level", sa.Integer(), nullable=True),
        sa.Column("eligible_for_activation", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("source_kind", sa.String(20), nullable=False, server_default="SELF_REPORTED"),
        sa.Column("survey_version", sa.String(40), nullable=False),
        sa.Column("recorded_at", sa.DateTime(), nullable=False, server_default=sa.text("NOW()")),
        sa.CheckConstraint(
            "last_active_phase IS NULL OR last_active_phase BETWEEN 1 AND 7",
            name="ck_exit_snapshot_phase",
        ),
        sa.CheckConstraint(
            "activation_level IS NULL OR activation_level BETWEEN 0 AND 8",
            name="ck_exit_snapshot_activation_level",
        ),
        sa.CheckConstraint(
            "outcome_status IN ('ACTIVE', 'PAUSED', 'PIVOTED', 'STOPPED', 'NOT_STARTED', 'UNKNOWN')",
            name="ck_exit_snapshot_status",
        ),
        sa.CheckConstraint(
            "source_kind IN ('SELF_REPORTED', 'PLATFORM_EVENT')",
            name="ck_exit_snapshot_source_kind",
        ),
    )
    op.create_index(
        "ix_exit_snapshot_owner_venture_recorded",
        "exit_snapshot_record",
        ["user_id", "venture_id", "recorded_at"],
    )

    op.create_table(
        "venture_outcome_follow_up",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("user.id", ondelete="CASCADE"), nullable=False),
        sa.Column("exit_snapshot_id", sa.Integer(), sa.ForeignKey("exit_snapshot_record.id", ondelete="CASCADE"), nullable=False),
        sa.Column("checkpoint", sa.String(5), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(), nullable=False),
        sa.Column("status", sa.String(12), nullable=False, server_default="SCHEDULED"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error_code", sa.String(64), nullable=True),
        sa.Column("sent_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("NOW()")),
        sa.UniqueConstraint("exit_snapshot_id", "checkpoint", name="uq_outcome_follow_up_snapshot_checkpoint"),
        sa.CheckConstraint(
            "checkpoint IN ('30D', '90D', '6M', '1Y', '3Y', '5Y', '10Y')",
            name="ck_outcome_follow_up_checkpoint",
        ),
        sa.CheckConstraint(
            "status IN ('SCHEDULED', 'DUE', 'COMPLETED', 'CANCELLED', 'MISSED')",
            name="ck_outcome_follow_up_status",
        ),
        sa.CheckConstraint("attempt_count >= 0", name="ck_outcome_follow_up_attempt_count"),
    )
    op.create_index(
        "ix_outcome_follow_up_due",
        "venture_outcome_follow_up",
        ["status", "scheduled_for"],
    )
    op.create_index(
        "ix_outcome_follow_up_owner_status",
        "venture_outcome_follow_up",
        ["user_id", "status"],
    )

    op.create_table(
        "venture_outcome_follow_up_response",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("user.id", ondelete="CASCADE"), nullable=False),
        sa.Column("follow_up_id", sa.Integer(), sa.ForeignKey("venture_outcome_follow_up.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_kind", sa.String(20), nullable=False, server_default="SELF_REPORTED"),
        sa.Column("venture_status", sa.String(24), nullable=True),
        sa.Column("activation_level", sa.Integer(), nullable=True),
        sa.Column("first_external_commitment", sa.Boolean(), nullable=True),
        sa.Column("formal_launch", sa.Boolean(), nullable=True),
        sa.Column("revenue_or_funding", sa.Boolean(), nullable=True),
        sa.Column("responsible_stop", sa.Boolean(), nullable=True),
        sa.Column("debt_increased", sa.Boolean(), nullable=True),
        sa.Column("founder_reported_harm", sa.Boolean(), nullable=True),
        sa.Column("survey_version", sa.String(40), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("NOW()")),
        sa.UniqueConstraint("follow_up_id", name="uq_outcome_follow_up_response_follow_up"),
        sa.CheckConstraint(
            "source_kind IN ('SELF_REPORTED', 'PLATFORM_EVENT')",
            name="ck_outcome_response_source_kind",
        ),
        sa.CheckConstraint(
            "activation_level IS NULL OR activation_level BETWEEN 0 AND 8",
            name="ck_outcome_response_activation_level",
        ),
        sa.CheckConstraint(
            "venture_status IS NULL OR venture_status IN ('ACTIVE', 'PAUSED', 'PIVOTED', 'CLOSED_RESPONSIBLY', 'CLOSED_WITH_LOSS', 'SOLD_MERGED', 'UNKNOWN')",
            name="ck_outcome_response_venture_status",
        ),
    )
    op.create_index(
        "ix_outcome_response_owner_created",
        "venture_outcome_follow_up_response",
        ["user_id", "created_at"],
    )

    op.create_table(
        "bankruptcy_insolvency_record",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("user.id", ondelete="CASCADE"), nullable=False),
        sa.Column("venture_id", sa.Integer(), sa.ForeignKey("venture_record.id", ondelete="SET NULL"), nullable=True),
        sa.Column("event_kind", sa.String(20), nullable=False),
        sa.Column("event_date", sa.Date(), nullable=True),
        sa.Column("source_kind", sa.String(24), nullable=False, server_default="SELF_REPORTED"),
        sa.Column("verification_state", sa.String(24), nullable=False, server_default="UNVERIFIED"),
        sa.Column("source_evidence_id", sa.Integer(), sa.ForeignKey("evidence_ledger_entry.id", ondelete="CASCADE"), nullable=True),
        sa.Column("source_version", sa.String(40), nullable=False),
        sa.Column("supersedes_record_id", sa.Integer(), sa.ForeignKey("bankruptcy_insolvency_record.id", ondelete="SET NULL"), nullable=True),
        sa.Column("recorded_at", sa.DateTime(), nullable=False, server_default=sa.text("NOW()")),
        sa.CheckConstraint("event_kind IN ('BANKRUPTCY', 'INSOLVENCY')", name="ck_bankruptcy_insolvency_event_kind"),
        sa.CheckConstraint(
            "source_kind IN ('SELF_REPORTED', 'DOCUMENT_REVIEWED')",
            name="ck_bankruptcy_insolvency_source_kind",
        ),
        sa.CheckConstraint(
            "verification_state IN ('UNVERIFIED', 'EVIDENCE_REVIEWED')",
            name="ck_bankruptcy_insolvency_verification_state",
        ),
        sa.CheckConstraint(
            "(verification_state = 'UNVERIFIED' AND source_kind = 'SELF_REPORTED') OR "
            "(verification_state = 'EVIDENCE_REVIEWED' AND source_kind = 'DOCUMENT_REVIEWED' AND source_evidence_id IS NOT NULL)",
            name="ck_bankruptcy_insolvency_verification_source",
        ),
    )
    op.create_index(
        "ix_bankruptcy_insolvency_owner_venture_event",
        "bankruptcy_insolvency_record",
        ["user_id", "venture_id", "event_date"],
    )
    op.create_index(
        "uq_bankruptcy_insolvency_single_successor",
        "bankruptcy_insolvency_record",
        ["supersedes_record_id"],
        unique=True,
        postgresql_where=sa.text("supersedes_record_id IS NOT NULL"),
        sqlite_where=sa.text("supersedes_record_id IS NOT NULL"),
    )


def downgrade():
    op.drop_index("uq_bankruptcy_insolvency_single_successor", table_name="bankruptcy_insolvency_record")
    op.drop_index("ix_bankruptcy_insolvency_owner_venture_event", table_name="bankruptcy_insolvency_record")
    op.drop_table("bankruptcy_insolvency_record")
    op.drop_index("ix_outcome_response_owner_created", table_name="venture_outcome_follow_up_response")
    op.drop_table("venture_outcome_follow_up_response")
    op.drop_index("ix_outcome_follow_up_owner_status", table_name="venture_outcome_follow_up")
    op.drop_index("ix_outcome_follow_up_due", table_name="venture_outcome_follow_up")
    op.drop_table("venture_outcome_follow_up")
    op.drop_index("ix_exit_snapshot_owner_venture_recorded", table_name="exit_snapshot_record")
    op.drop_table("exit_snapshot_record")
