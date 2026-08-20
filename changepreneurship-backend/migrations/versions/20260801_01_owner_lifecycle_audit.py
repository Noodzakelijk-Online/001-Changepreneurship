"""Add owner lifecycle audit and durable account-erasure receipts.

Revision ID: owner_lifecycle_audit
Revises: data_consent_append_only
"""
import hashlib
import hmac

import sqlalchemy as sa
from alembic import op

revision = "owner_lifecycle_audit"
down_revision = "data_consent_append_only"
branch_labels = None
depends_on = None


_FUNCTION_NAME = "enforce_owner_audit_event_append_only"
_TRIGGER_NAME = "owner_audit_event_append_only_guard"
_TRUNCATE_TRIGGER_NAME = "owner_audit_event_truncate_guard"
_RECEIPT_FUNCTION_NAME = "enforce_account_erasure_receipt_immutable"
_RECEIPT_TRIGGER_NAME = "account_erasure_receipt_immutable_guard"
_RECEIPT_TRUNCATE_TRIGGER_NAME = "account_erasure_receipt_truncate_guard"
_POSTGRES_DOWNGRADE_LOCK_TIMEOUT = "5s"
# Match account erasure: delete audit events before inserting the receipt.
_EVIDENCE_TABLE_NAMES = (
    "owner_audit_event",
    "account_erasure_receipt",
)


def _legacy_invitation_digest(email, secret_key):
    key = (
        secret_key
        if isinstance(secret_key, bytes)
        else str(secret_key).encode("utf-8")
    )
    return hmac.new(
        key,
        email.strip().casefold().encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _invitation_digest(email, lookup_key):
    key = (
        lookup_key
        if isinstance(lookup_key, bytes)
        else str(lookup_key).encode("utf-8")
    )
    key = hmac.new(
        key,
        b"changepreneurship.workspace-invitation-email.v1",
        hashlib.sha256,
    ).digest()
    return hmac.new(
        key,
        email.strip().casefold().encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _migrate_invitation_digests():
    """Move retained lookups off rotating SECRET_KEY without retaining email."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not (
        inspector.has_table("user")
        and inspector.has_table("workspace_invitation")
    ):
        return
    invitation = sa.table(
        "workspace_invitation",
        sa.column("id", sa.Integer()),
        sa.column("workspace_id", sa.Integer()),
        sa.column("email_digest", sa.String()),
        sa.column("token_hash", sa.String()),
        sa.column("status", sa.String()),
    )
    rows = bind.execute(
        sa.select(
            invitation.c.id,
            invitation.c.workspace_id,
            invitation.c.email_digest,
            invitation.c.status,
        ).where(invitation.c.email_digest.is_not(None))
    ).mappings().all()
    if not rows:
        return

    from flask import current_app

    secret_key = current_app.config.get("SECRET_KEY")
    lookup_key = current_app.config.get("INVITATION_LOOKUP_KEY")
    if not secret_key or not lookup_key:
        raise RuntimeError(
            "Invitation digest migration requires SECRET_KEY and "
            "INVITATION_LOOKUP_KEY"
        )
    user = sa.table("user", sa.column("email", sa.String()))
    digest_map = {}
    for email in bind.execute(
        sa.select(user.c.email).where(user.c.email.is_not(None))
    ).scalars():
        target = _invitation_digest(email, lookup_key)
        digest_map[_legacy_invitation_digest(email, secret_key)] = target
        digest_map[target] = target

    occupied = {
        (row["workspace_id"], row["email_digest"]): row["id"]
        for row in rows
    }
    for row in rows:
        target = digest_map.get(row["email_digest"])
        conflict_id = occupied.get((row["workspace_id"], target))
        if target and (conflict_id in (None, row["id"])):
            if target != row["email_digest"]:
                bind.execute(
                    invitation.update()
                    .where(invitation.c.id == row["id"])
                    .values(email_digest=target)
                )
            continue

        # An unmatched pre-migration recipient cannot be safely re-keyed
        # without retaining plaintext. Make that invitation unusable instead.
        values = {"email_digest": None, "token_hash": None}
        if row["status"] == "PENDING":
            values["status"] = "EXPIRED"
        bind.execute(
            invitation.update()
            .where(invitation.c.id == row["id"])
            .values(**values)
        )


def _refuse_evidence_destroying_downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    table_names = tuple(
        table_name
        for table_name in _EVIDENCE_TABLE_NAMES
        if inspector.has_table(table_name)
    )
    if bind.dialect.name == "postgresql" and table_names:
        bind.execute(
            sa.text(
                "SELECT set_config('lock_timeout', :timeout, true)"
            ),
            {"timeout": _POSTGRES_DOWNGRADE_LOCK_TIMEOUT},
        )
        quoted_names = ", ".join(
            bind.dialect.identifier_preparer.quote(table_name)
            for table_name in table_names
        )
        try:
            bind.execute(sa.text(
                f"LOCK TABLE {quoted_names} IN ACCESS EXCLUSIVE MODE"
            ))
        except sa.exc.DBAPIError as exc:
            sqlstate = getattr(exc.orig, "sqlstate", None) or getattr(
                exc.orig,
                "pgcode",
                None,
            )
            if sqlstate == "55P03":
                raise RuntimeError(
                    "Refusing to downgrade while owner evidence tables are "
                    "busy; retry after active transactions finish"
                ) from exc
            raise
    for table_name in table_names:
        if bind.execute(
            sa.text(f'SELECT 1 FROM "{table_name}" LIMIT 1')
        ).first() is not None:
            raise RuntimeError(
                f"Refusing to downgrade while {table_name} contains retained "
                "evidence"
            )


def upgrade():
    _migrate_invitation_digests()
    op.create_table(
        "owner_audit_event",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("actor_kind", sa.String(length=16), nullable=False),
        sa.Column("event_type", sa.String(length=96), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=128), nullable=True),
        sa.Column("correlation_key", sa.String(length=128), nullable=False),
        sa.Column("event_metadata", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.CheckConstraint(
            "actor_kind IN ('OWNER', 'SYSTEM', 'WORKER')",
            name="ck_owner_audit_event_actor_kind",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["user.id"],
            name="fk_owner_audit_event_user_id_user",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_owner_audit_event_user_id_id",
        "owner_audit_event",
        ["user_id", "id"],
        unique=False,
    )
    op.create_table(
        "account_erasure_receipt",
        sa.Column("receipt_id", sa.String(length=36), nullable=False),
        sa.Column("anonymized_user_id", sa.Integer(), nullable=False),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column("operation_token_hash", sa.String(length=64), nullable=False),
        sa.Column("counts", sa.JSON(), nullable=False),
        sa.CheckConstraint(
            "length(receipt_id) = 36 AND receipt_id LIKE 'del_%'",
            name="ck_account_erasure_receipt_id_format",
        ),
        sa.CheckConstraint(
            "anonymized_user_id > 0",
            name="ck_account_erasure_receipt_user_id_positive",
        ),
        sa.CheckConstraint(
            "length(operation_token_hash) = 64",
            name="ck_account_erasure_receipt_operation_hash_length",
        ),
        sa.ForeignKeyConstraint(
            ["anonymized_user_id"],
            ["user.id"],
            name="fk_account_erasure_receipt_anonymized_user_id_user",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("receipt_id"),
        sa.UniqueConstraint(
            "anonymized_user_id",
            name="uq_account_erasure_receipt_anonymized_user",
        ),
        sa.UniqueConstraint(
            "operation_token_hash",
            name="uq_account_erasure_receipt_operation_token_hash",
        ),
    )
    if op.get_bind().dialect.name == "postgresql":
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
                            'owner_audit_event is append-only; truncation is forbidden'
                            USING ERRCODE = '55000';
                    END IF;

                    IF TG_OP = 'UPDATE' THEN
                        RAISE EXCEPTION
                            'owner_audit_event is append-only; updates are forbidden'
                            USING ERRCODE = '55000';
                    END IF;

                    IF current_setting(
                        'app.owner_audit_erasure_user_id',
                        true
                    ) IS DISTINCT FROM OLD.user_id::text THEN
                        RAISE EXCEPTION
                            'owner_audit_event deletion requires matching account erasure context'
                            USING ERRCODE = '55000';
                    END IF;

                    RETURN OLD;
                END;
                $$;

                DROP TRIGGER IF EXISTS {_TRIGGER_NAME}
                    ON owner_audit_event;
                CREATE TRIGGER {_TRIGGER_NAME}
                    BEFORE UPDATE OR DELETE ON owner_audit_event
                    FOR EACH ROW
                    EXECUTE FUNCTION {_FUNCTION_NAME}();

                DROP TRIGGER IF EXISTS {_TRUNCATE_TRIGGER_NAME}
                    ON owner_audit_event;
                CREATE TRIGGER {_TRUNCATE_TRIGGER_NAME}
                    BEFORE TRUNCATE ON owner_audit_event
                    FOR EACH STATEMENT
                    EXECUTE FUNCTION {_FUNCTION_NAME}();
                """
            )
        )
        op.execute(
            sa.text(
                f"""
                CREATE OR REPLACE FUNCTION {_RECEIPT_FUNCTION_NAME}()
                RETURNS trigger
                LANGUAGE plpgsql
                AS $$
                DECLARE
                    count_key text;
                    count_value jsonb;
                BEGIN
                    IF TG_OP = 'TRUNCATE' THEN
                        RAISE EXCEPTION
                            'account_erasure_receipt is immutable; truncation is forbidden'
                            USING ERRCODE = '55000';
                    END IF;

                    IF TG_OP = 'INSERT' THEN
                        IF NEW.receipt_id !~ '^del_[0-9a-f]{{32}}$' THEN
                            RAISE EXCEPTION
                                'account_erasure_receipt id is invalid'
                                USING ERRCODE = '55000';
                        END IF;

                        IF NEW.operation_token_hash !~ '^[0-9a-f]{{64}}$' THEN
                            RAISE EXCEPTION
                                'account_erasure_receipt operation hash is invalid'
                                USING ERRCODE = '55000';
                        END IF;

                        IF NOT EXISTS (
                            SELECT 1
                            FROM "user"
                            WHERE id = NEW.anonymized_user_id
                              AND password_hash = 'DELETED'
                              AND username ~ '^deleted_[0-9a-f]{{32}}$'
                              AND email = username || '@anonymized.invalid'
                              AND created_at IS NULL
                              AND last_login IS NULL
                              AND user_type IS NULL
                              AND user_type_detected_at IS NULL
                              AND user_type_confirmed IS FALSE
                        ) THEN
                            RAISE EXCEPTION
                                'account_erasure_receipt requires an anonymized account'
                                USING ERRCODE = '55000';
                        END IF;

                        IF jsonb_typeof(NEW.counts::jsonb) IS DISTINCT FROM 'object'
                           OR (
                               SELECT count(*)
                               FROM jsonb_object_keys(NEW.counts::jsonb)
                           ) > 256 THEN
                            RAISE EXCEPTION
                                'account_erasure_receipt counts are invalid'
                                USING ERRCODE = '55000';
                        END IF;

                        FOR count_key, count_value IN
                            SELECT key, value
                            FROM jsonb_each(NEW.counts::jsonb)
                        LOOP
                                IF length(count_key) NOT BETWEEN 1 AND 64
                                   OR (
                                       count_key NOT IN (
                                           'credit_checkout_intents_retained',
                                           'insights_report_cache_invalidated',
                                           'user_action_audit_trails_redacted',
                                           'user_anonymized',
                                           'workspace_action_links_cleared',
                                           'workspace_audit_events_redacted',
                                           'workspace_invitations_redacted'
                                       )
                                       AND NOT EXISTS (
                                           SELECT 1
                                           FROM pg_catalog.pg_class AS relation
                                           JOIN pg_catalog.pg_namespace AS namespace
                                             ON namespace.oid = relation.relnamespace
                                           WHERE namespace.nspname = current_schema()
                                             AND relation.relname = count_key
                                             AND relation.relkind IN ('r', 'p')
                                       )
                                   ) THEN
                                    RAISE EXCEPTION
                                        'account_erasure_receipt count key is invalid'
                                        USING ERRCODE = '55000';
                                END IF;
                                IF jsonb_typeof(count_value) IS DISTINCT FROM 'number'
                                   OR count_value::text !~ '^(0|[1-9][0-9]*)$' THEN
                                    RAISE EXCEPTION
                                        'account_erasure_receipt count value is invalid'
                                        USING ERRCODE = '55000';
                                END IF;
                                IF count_value::text::numeric > 9223372036854775807 THEN
                                    RAISE EXCEPTION
                                        'account_erasure_receipt count value is too large'
                                        USING ERRCODE = '55000';
                                END IF;
                        END LOOP;
                        RETURN NEW;
                    END IF;

                    IF TG_OP = 'UPDATE' THEN
                        RAISE EXCEPTION
                            'account_erasure_receipt is immutable; updates are forbidden'
                            USING ERRCODE = '55000';
                    END IF;

                    RAISE EXCEPTION
                        'account_erasure_receipt is immutable; deletion is forbidden'
                        USING ERRCODE = '55000';
                END;
                $$;

                DROP TRIGGER IF EXISTS {_RECEIPT_TRIGGER_NAME}
                    ON account_erasure_receipt;
                CREATE TRIGGER {_RECEIPT_TRIGGER_NAME}
                    BEFORE INSERT OR UPDATE OR DELETE
                    ON account_erasure_receipt
                    FOR EACH ROW
                    EXECUTE FUNCTION {_RECEIPT_FUNCTION_NAME}();

                DROP TRIGGER IF EXISTS {_RECEIPT_TRUNCATE_TRIGGER_NAME}
                    ON account_erasure_receipt;
                CREATE TRIGGER {_RECEIPT_TRUNCATE_TRIGGER_NAME}
                    BEFORE TRUNCATE ON account_erasure_receipt
                    FOR EACH STATEMENT
                    EXECUTE FUNCTION {_RECEIPT_FUNCTION_NAME}();
                """
            )
        )


def downgrade():
    _refuse_evidence_destroying_downgrade()
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            sa.text(
                f"""
                DROP TRIGGER IF EXISTS {_RECEIPT_TRUNCATE_TRIGGER_NAME}
                    ON account_erasure_receipt;
                DROP TRIGGER IF EXISTS {_RECEIPT_TRIGGER_NAME}
                    ON account_erasure_receipt;
                DROP FUNCTION IF EXISTS {_RECEIPT_FUNCTION_NAME}();
                DROP TRIGGER IF EXISTS {_TRUNCATE_TRIGGER_NAME}
                    ON owner_audit_event;
                DROP TRIGGER IF EXISTS {_TRIGGER_NAME}
                    ON owner_audit_event;
                DROP FUNCTION IF EXISTS {_FUNCTION_NAME}();
                """
            )
        )
    op.drop_table("account_erasure_receipt")
    op.drop_index(
        "ix_owner_audit_event_user_id_id",
        table_name="owner_audit_event",
    )
    op.drop_table("owner_audit_event")
