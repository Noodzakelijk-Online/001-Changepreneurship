"""Add indexes for bounded owner-scoped collection queries.

Revision ID: collection_query_indexes
Revises: workspace_collaboration_events
"""

from alembic import op


revision = "collection_query_indexes"
down_revision = "workspace_collaboration_events"
branch_labels = None
depends_on = None


_INDEXES = (
    (
        "ix_credit_ledger_entry_user_created_id",
        "credit_ledger_entry",
        ["user_id", "created_at", "id"],
    ),
    (
        "ix_workspace_membership_user_active_created_id",
        "workspace_membership",
        ["user_id", "revoked_at", "created_at", "id"],
    ),
    (
        "ix_workspace_membership_workspace_active_created_id",
        "workspace_membership",
        ["workspace_id", "revoked_at", "created_at", "id"],
    ),
    (
        "ix_workspace_audit_event_workspace_id_id",
        "workspace_audit_event",
        ["workspace_id", "id"],
    ),
    (
        "ix_evidence_ledger_entry_user_venture_created_id",
        "evidence_ledger_entry",
        ["user_id", "venture_id", "created_at", "id"],
    ),
    (
        "ix_competitor_entry_user_venture_created_id",
        "competitor_entry",
        ["user_id", "venture_id", "created_at", "id"],
    ),
    (
        "ix_assessment_user_id_id",
        "assessment",
        ["user_id", "id"],
    ),
    (
        "ix_assessment_response_assessment_updated_id",
        "assessment_response",
        ["assessment_id", "updated_at", "id"],
    ),
)


def upgrade():
    for name, table_name, columns in _INDEXES:
        op.create_index(name, table_name, columns, unique=False)


def downgrade():
    for name, table_name, _columns in reversed(_INDEXES):
        op.drop_index(name, table_name=table_name)
