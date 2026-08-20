"""Minimal immutable proof that an anonymized account was erased."""
from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import DDL, event, select

from src.models.assessment import db


_RECEIPT_ID = re.compile(r"^del_[0-9a-f]{32}$")
_OPERATION_HASH = re.compile(r"^[0-9a-f]{64}$")
_ANONYMIZED_USERNAME = re.compile(r"^deleted_([0-9a-f]{32})$")
_MAX_COUNT_ENTRIES = 256
_MAX_COUNT_KEY_LENGTH = 64
_MAX_COUNT_VALUE = 9_223_372_036_854_775_807
_SPECIAL_COUNT_KEYS = frozenset({
    "credit_checkout_intents_retained",
    "insights_report_cache_invalidated",
    "user_action_audit_trails_redacted",
    "user_anonymized",
    "workspace_action_links_cleared",
    "workspace_audit_events_redacted",
    "workspace_invitations_redacted",
})


class AccountErasureReceipt(db.Model):
    __tablename__ = "account_erasure_receipt"
    __table_args__ = (
        db.CheckConstraint(
            "length(receipt_id) = 36 AND receipt_id LIKE 'del_%'",
            name="ck_account_erasure_receipt_id_format",
        ),
        db.CheckConstraint(
            "anonymized_user_id > 0",
            name="ck_account_erasure_receipt_user_id_positive",
        ),
        db.CheckConstraint(
            "length(operation_token_hash) = 64",
            name="ck_account_erasure_receipt_operation_hash_length",
        ),
        db.UniqueConstraint(
            "anonymized_user_id",
            name="uq_account_erasure_receipt_anonymized_user",
        ),
        db.UniqueConstraint(
            "operation_token_hash",
            name="uq_account_erasure_receipt_operation_token_hash",
        ),
    )

    receipt_id = db.Column(db.String(36), primary_key=True)
    anonymized_user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id", ondelete="RESTRICT"),
        nullable=False,
    )
    deleted_at = db.Column(db.DateTime(timezone=True), nullable=False)
    operation_token_hash = db.Column(db.String(64), nullable=False)
    counts = db.Column(db.JSON, nullable=False)

    @staticmethod
    def operation_hash(operation_id: str) -> str:
        """Return a lookup hash for one canonical client-generated UUID."""
        if not isinstance(operation_id, str) or len(operation_id) != 36:
            raise ValueError("A canonical deletion operation UUID is required")
        try:
            parsed = UUID(operation_id, version=4)
        except (AttributeError, TypeError, ValueError) as exc:
            raise ValueError(
                "A canonical deletion operation UUID is required"
            ) from exc
        if str(parsed) != operation_id or parsed.version != 4:
            raise ValueError("A canonical deletion operation UUID is required")
        return hashlib.sha256(operation_id.encode("ascii")).hexdigest()

    @staticmethod
    def is_fully_anonymized_identity(identity) -> bool:
        """Accept only the complete account tombstone written by erasure."""
        if identity is None:
            return False
        username = identity.username
        match = _ANONYMIZED_USERNAME.fullmatch(username or "")
        return bool(
            match
            and identity.email
            == f"deleted_{match.group(1)}@anonymized.invalid"
            and identity.password_hash == "DELETED"
            and identity.created_at is None
            and identity.last_login is None
            and identity.user_type is None
            and identity.user_type_detected_at is None
            and identity.user_type_confirmed is False
        )

    @staticmethod
    def bounded_counts(counts: dict) -> dict[str, int]:
        """Return the only receipt payload shape that may be persisted."""
        if not isinstance(counts, dict) or len(counts) > _MAX_COUNT_ENTRIES:
            raise ValueError("Erasure receipt counts are invalid or too large")
        allowed_keys = _SPECIAL_COUNT_KEYS | {
            table.name for table in db.metadata.tables.values()
        }
        bounded = {}
        for key, value in counts.items():
            if (
                not isinstance(key, str)
                or not key
                or len(key) > _MAX_COUNT_KEY_LENGTH
                or key not in allowed_keys
                or type(value) is not int
                or not 0 <= value <= _MAX_COUNT_VALUE
            ):
                raise ValueError("Erasure receipt counts must be bounded integers")
            bounded[key] = value
        return bounded

    def to_dict(self) -> dict:
        deleted_at = self.deleted_at
        if deleted_at.tzinfo is None:
            # SQLite drops timezone metadata; persisted receipt timestamps are
            # UTC by contract, so keep retries byte-for-byte stable.
            deleted_at = deleted_at.replace(tzinfo=timezone.utc)
        return {
            "receipt_id": self.receipt_id,
            "deleted_at": deleted_at.isoformat(),
            "counts": dict(self.counts or {}),
        }


_POSTGRES_IMMUTABLE_DDL = DDL(
    """
    CREATE OR REPLACE FUNCTION enforce_account_erasure_receipt_immutable()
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
            IF NEW.receipt_id !~ '^del_[0-9a-f]{32}$' THEN
                RAISE EXCEPTION
                    'account_erasure_receipt id is invalid'
                    USING ERRCODE = '55000';
            END IF;

            IF NEW.operation_token_hash !~ '^[0-9a-f]{64}$' THEN
                RAISE EXCEPTION
                    'account_erasure_receipt operation hash is invalid'
                    USING ERRCODE = '55000';
            END IF;

            IF NOT EXISTS (
                SELECT 1
                FROM "user"
                WHERE id = NEW.anonymized_user_id
                  AND password_hash = 'DELETED'
                  AND username ~ '^deleted_[0-9a-f]{32}$'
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
                   SELECT count(*) FROM jsonb_object_keys(NEW.counts::jsonb)
               ) > 256 THEN
                RAISE EXCEPTION
                    'account_erasure_receipt counts are invalid'
                    USING ERRCODE = '55000';
            END IF;

            FOR count_key, count_value IN
                SELECT key, value FROM jsonb_each(NEW.counts::jsonb)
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

    DROP TRIGGER IF EXISTS account_erasure_receipt_immutable_guard
        ON account_erasure_receipt;
    CREATE TRIGGER account_erasure_receipt_immutable_guard
        BEFORE INSERT OR UPDATE OR DELETE ON account_erasure_receipt
        FOR EACH ROW
        EXECUTE FUNCTION enforce_account_erasure_receipt_immutable();

    DROP TRIGGER IF EXISTS account_erasure_receipt_truncate_guard
        ON account_erasure_receipt;
    CREATE TRIGGER account_erasure_receipt_truncate_guard
        BEFORE TRUNCATE ON account_erasure_receipt
        FOR EACH STATEMENT
        EXECUTE FUNCTION enforce_account_erasure_receipt_immutable();
    """
).execute_if(dialect="postgresql")

event.listen(
    AccountErasureReceipt.__table__,
    "after_create",
    _POSTGRES_IMMUTABLE_DDL,
)


@event.listens_for(AccountErasureReceipt, "before_insert")
def _require_anonymized_user(_mapper, connection, target):
    from src.models.assessment import User

    if not _RECEIPT_ID.fullmatch(target.receipt_id or ""):
        raise ValueError("Invalid account-erasure receipt id")
    if not _OPERATION_HASH.fullmatch(target.operation_token_hash or ""):
        raise ValueError("Invalid account-erasure operation hash")
    target.counts = AccountErasureReceipt.bounded_counts(target.counts)
    if (
        not isinstance(target.deleted_at, datetime)
        or target.deleted_at.utcoffset() is None
    ):
        raise ValueError("Account-erasure deletion time is required")
    identity = connection.execute(
        select(
            User.username,
            User.email,
            User.password_hash,
            User.created_at,
            User.last_login,
            User.user_type,
            User.user_type_detected_at,
            User.user_type_confirmed,
        ).where(User.id == target.anonymized_user_id)
    ).one_or_none()
    if not AccountErasureReceipt.is_fully_anonymized_identity(identity):
        raise RuntimeError("Account-erasure receipts require an anonymized account")


@event.listens_for(AccountErasureReceipt, "before_update")
def _reject_account_erasure_receipt_update(_mapper, _connection, _target):
    raise RuntimeError("Account-erasure receipts are immutable")


@event.listens_for(AccountErasureReceipt, "before_delete")
def _reject_account_erasure_receipt_delete(_mapper, _connection, _target):
    raise RuntimeError("Account-erasure receipts are immutable")
