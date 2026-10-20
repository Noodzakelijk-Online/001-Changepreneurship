"""Track assessment provenance and preserve owner-maintained readiness snapshots.

Revision ID: readiness_snapshot_provenance
Revises: component_identity
"""

from alembic import op
import sqlalchemy as sa


revision = "readiness_snapshot_provenance"
down_revision = "component_identity"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "mvp_founder_readiness_profile",
        sa.Column("source_assessment_fingerprint", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "mvp_founder_readiness_profile",
        sa.Column("observed_assessment_fingerprint", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "mvp_founder_readiness_profile",
        sa.Column("owner_modified_at", sa.DateTime(), nullable=True),
    )
    # Existing snapshots have unknown provenance. Protect them as
    # owner-maintained rather than letting the first post-upgrade bootstrap
    # silently replace their values with heuristic assessment output.
    op.execute(sa.text(
        "UPDATE mvp_founder_readiness_profile "
        "SET owner_modified_at = COALESCE(updated_at, created_at, CURRENT_TIMESTAMP) "
        "WHERE owner_modified_at IS NULL"
    ))


def downgrade():
    op.drop_column("mvp_founder_readiness_profile", "owner_modified_at")
    op.drop_column("mvp_founder_readiness_profile", "observed_assessment_fingerprint")
    op.drop_column("mvp_founder_readiness_profile", "source_assessment_fingerprint")
