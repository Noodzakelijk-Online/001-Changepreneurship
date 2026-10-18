"""Enforce append-only financial records with erasure-only deletion.

Revision ID: financial_record_append_only
Revises: macro_dimension_assessments
"""

from alembic import op
import sqlalchemy as sa


revision = 'financial_record_append_only'
down_revision = 'macro_dimension_assessments'
branch_labels = None
depends_on = None


_FUNCTION = """
CREATE OR REPLACE FUNCTION enforce_financial_record_append_only()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'TRUNCATE' THEN
        RAISE EXCEPTION
            'financial_record is append-only; truncation is forbidden'
            USING ERRCODE = '55000';
    END IF;

    IF TG_OP = 'UPDATE' THEN
        RAISE EXCEPTION
            'financial_record is append-only; updates are forbidden'
            USING ERRCODE = '55000';
    END IF;

    IF current_setting(
        'app.financial_record_erasure_user_id',
        true
    ) IS DISTINCT FROM OLD.user_id::text THEN
        RAISE EXCEPTION
            'financial_record deletion requires matching account erasure context'
            USING ERRCODE = '55000';
    END IF;

    RETURN OLD;
END;
$$;
"""


def upgrade():
    if op.get_bind().dialect.name != 'postgresql':
        return

    op.execute(sa.text(_FUNCTION))
    op.execute(sa.text(
        "DROP TRIGGER IF EXISTS financial_record_append_only_guard "
        "ON financial_record"
    ))
    op.execute(sa.text(
        "CREATE TRIGGER financial_record_append_only_guard "
        "BEFORE UPDATE OR DELETE ON financial_record "
        "FOR EACH ROW EXECUTE FUNCTION enforce_financial_record_append_only()"
    ))
    op.execute(sa.text(
        "DROP TRIGGER IF EXISTS financial_record_truncate_guard "
        "ON financial_record"
    ))
    op.execute(sa.text(
        "CREATE TRIGGER financial_record_truncate_guard "
        "BEFORE TRUNCATE ON financial_record "
        "FOR EACH STATEMENT EXECUTE FUNCTION enforce_financial_record_append_only()"
    ))


def downgrade():
    if op.get_bind().dialect.name != 'postgresql':
        return

    op.execute(sa.text(
        'DROP TRIGGER IF EXISTS financial_record_truncate_guard ON financial_record'
    ))
    op.execute(sa.text(
        'DROP TRIGGER IF EXISTS financial_record_append_only_guard ON financial_record'
    ))
    op.execute(sa.text('DROP FUNCTION IF EXISTS enforce_financial_record_append_only()'))
