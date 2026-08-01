"""Enforce the canonical consent ledger as append-only on PostgreSQL.

Revision ID: data_consent_append_only
Revises: credit_checkout_lifecycle
"""

import sqlalchemy as sa
from alembic import op

revision = "data_consent_append_only"
down_revision = "credit_checkout_lifecycle"
branch_labels = None
depends_on = None


_FUNCTION_NAME = "enforce_data_consent_log_append_only"
_TRIGGER_NAME = "data_consent_log_append_only_guard"
_TRUNCATE_TRIGGER_NAME = "data_consent_log_truncate_guard"


def upgrade():
    if op.get_bind().dialect.name != "postgresql":
        return

    op.execute(
        sa.text(
            f"""
            CREATE OR REPLACE FUNCTION {_FUNCTION_NAME}()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $$
            BEGIN
                IF TG_OP = 'TRUNCATE' THEN
                    RAISE EXCEPTION
                        'data_consent_log is append-only; truncation is forbidden'
                        USING ERRCODE = '55000';
                END IF;

                IF TG_OP = 'UPDATE' THEN
                    RAISE EXCEPTION
                        'data_consent_log is append-only; updates are forbidden'
                        USING ERRCODE = '55000';
                END IF;

                IF current_setting(
                    'app.data_consent_erasure_user_id',
                    true
                ) IS DISTINCT FROM OLD.user_id::text THEN
                    RAISE EXCEPTION
                        'data_consent_log deletion requires matching account erasure context'
                        USING ERRCODE = '55000';
                END IF;

                RETURN OLD;
            END;
            $$;

            DROP TRIGGER IF EXISTS {_TRIGGER_NAME}
                ON data_consent_log;
            CREATE TRIGGER {_TRIGGER_NAME}
                BEFORE UPDATE OR DELETE ON data_consent_log
                FOR EACH ROW
                EXECUTE FUNCTION {_FUNCTION_NAME}();

            DROP TRIGGER IF EXISTS {_TRUNCATE_TRIGGER_NAME}
                ON data_consent_log;
            CREATE TRIGGER {_TRUNCATE_TRIGGER_NAME}
                BEFORE TRUNCATE ON data_consent_log
                FOR EACH STATEMENT
                EXECUTE FUNCTION {_FUNCTION_NAME}();
            """
        )
    )


def downgrade():
    if op.get_bind().dialect.name != "postgresql":
        return

    op.execute(
        sa.text(
            f"""
            DROP TRIGGER IF EXISTS {_TRUNCATE_TRIGGER_NAME}
                ON data_consent_log;
            DROP TRIGGER IF EXISTS {_TRIGGER_NAME}
                ON data_consent_log;
            DROP FUNCTION IF EXISTS {_FUNCTION_NAME}();
            """
        )
    )
