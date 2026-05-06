"""sprint13 schema additions (stub — already applied to DB)

This migration was generated and applied inside a running container
but the file was not persisted to source control. The schema changes
are already present in the database. This stub exists only to satisfy
Alembic's revision chain so that `flask db upgrade` does not fail
with "Can't locate revision identified by '20260513_01_sprint13'".

Revision ID: 20260513_01_sprint13
Revises: add_resume_enrichment_fields
Create Date: 2026-05-13 01:00:00
"""
from alembic import op
import sqlalchemy as sa

revision = '20260513_01_sprint13'
down_revision = 'add_resume_enrichment_fields'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Schema already applied in database — no-op
    pass


def downgrade() -> None:
    # No-op stub
    pass
