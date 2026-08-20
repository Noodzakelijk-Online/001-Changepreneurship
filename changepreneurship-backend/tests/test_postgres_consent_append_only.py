from uuid import uuid4

import pytest
import sqlalchemy as sa
from flask import Flask
from sqlalchemy import delete, text, update

from src.models.account_erasure_receipt import AccountErasureReceipt
from src.models.assessment import User, db
from src.models.data_consent_log import (
    CATEGORY_ACCOUNT_CONN,
    CATEGORY_OUTREACH,
    DataConsentLog,
    record_consent,
)
from src.services.data_privacy_service import DataPrivacyService
from tests.postgres_runtime import require_disposable_postgres_runtime_url

ERASURE_MARKER = "app.data_consent_erasure_user_id"
TRIGGER_NAME = "data_consent_log_append_only_guard"
TRUNCATE_TRIGGER_NAME = "data_consent_log_truncate_guard"
REQUIRED_TRIGGER_NAMES = {TRIGGER_NAME, TRUNCATE_TRIGGER_NAME}


def _sqlstate(error):
    return (
        getattr(error.orig, "sqlstate", None)
        or getattr(error.orig, "pgcode", None)
    )


def _set_erasure_marker(connection, user_id):
    connection.execute(
        text(
            "SELECT set_config("
            "'app.data_consent_erasure_user_id', :user_id, true)"
        ),
        {"user_id": str(user_id)},
    )


@pytest.fixture
def postgres_consent_app():
    database_url = require_disposable_postgres_runtime_url()

    app = Flask(f"postgres-consent-append-only-{uuid4().hex}")
    app.config.update(
        SECRET_KEY="postgres-consent-test-secret-not-for-production",
        INVITATION_LOOKUP_KEY=(
            "postgres-consent-invitation-key-not-for-production"
        ),
        SQLALCHEMY_DATABASE_URI=database_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        TESTING=True,
    )
    db.init_app(app)
    tracked_user_ids = []
    with app.app_context():
        assert db.engine.dialect.name == "postgresql"
        trigger_names = set(db.session.execute(
            text(
                """
                SELECT trigger.tgname
                FROM pg_catalog.pg_trigger AS trigger
                JOIN pg_catalog.pg_class AS relation
                  ON relation.oid = trigger.tgrelid
                JOIN pg_catalog.pg_namespace AS namespace
                  ON namespace.oid = relation.relnamespace
                WHERE namespace.nspname = current_schema()
                  AND relation.relname = 'data_consent_log'
                  AND trigger.tgname IN (
                      :row_trigger_name,
                      :truncate_trigger_name
                  )
                  AND trigger.tgisinternal = false
                """
            ),
            {
                "row_trigger_name": TRIGGER_NAME,
                "truncate_trigger_name": TRUNCATE_TRIGGER_NAME,
            },
        ).scalars())
        db.session.rollback()
        assert trigger_names == REQUIRED_TRIGGER_NAMES

    yield app, tracked_user_ids

    with app.app_context():
        db.session.remove()
        for user_id in tracked_user_ids:
            with db.engine.begin() as connection:
                if connection.scalar(
                    sa.select(AccountErasureReceipt.receipt_id)
                    .where(
                        AccountErasureReceipt.anonymized_user_id == user_id
                    )
                    .limit(1)
                ) is not None:
                    # Receipt deletion is forbidden; the database itself is
                    # explicitly disposable and is dropped after the suite.
                    continue
                _set_erasure_marker(connection, user_id)
                connection.execute(
                    delete(User.__table__).where(User.id == user_id)
                )
        db.engine.dispose()


def _seed_consents(app, tracked_user_ids, *categories):
    suffix = uuid4().hex
    with app.app_context():
        user = User(
            username=f"consent-pg-{suffix}",
            email=f"consent-pg-{suffix}@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        tracked_user_ids.append(user.id)
        records = [
            record_consent(user.id, category, True)
            for category in categories
        ]
        db.session.commit()
        return user.id, tuple(record.id for record in records)


def test_postgres_create_all_bootstrap_installs_truncate_guard(
    postgres_consent_app,
):
    app, _tracked_user_ids = postgres_consent_app
    schema_name = f"p116_consent_bootstrap_{uuid4().hex}"

    with app.app_context():
        try:
            with db.engine.begin() as connection:
                connection.execute(sa.schema.CreateSchema(schema_name))
                quoted_schema = (
                    connection.dialect.identifier_preparer.quote(schema_name)
                )
                connection.exec_driver_sql(
                    f"SET LOCAL search_path TO {quoted_schema}"
                )
                translated = connection.execution_options(
                    schema_translate_map={None: schema_name},
                )
                User.__table__.create(translated)
                DataConsentLog.__table__.create(translated)

            with db.engine.connect() as connection:
                trigger_names = set(connection.execute(
                    text(
                        """
                        SELECT trigger.tgname
                        FROM pg_catalog.pg_trigger AS trigger
                        JOIN pg_catalog.pg_class AS relation
                          ON relation.oid = trigger.tgrelid
                        JOIN pg_catalog.pg_namespace AS namespace
                          ON namespace.oid = relation.relnamespace
                        WHERE namespace.nspname = :schema_name
                          AND relation.relname = 'data_consent_log'
                          AND trigger.tgisinternal = false
                        """
                    ),
                    {"schema_name": schema_name},
                ).scalars())
                assert trigger_names == REQUIRED_TRIGGER_NAMES

            with pytest.raises(sa.exc.DBAPIError) as raised:
                with db.engine.begin() as connection:
                    quoted_schema = (
                        connection.dialect.identifier_preparer.quote(
                            schema_name
                        )
                    )
                    connection.exec_driver_sql(
                        f"TRUNCATE TABLE {quoted_schema}.data_consent_log"
                    )

            assert _sqlstate(raised.value) == "55000"
            assert "truncation is forbidden" in str(raised.value.orig)
        finally:
            # The target is the unique schema created by this test only.
            with db.engine.begin() as connection:
                connection.execute(sa.schema.DropSchema(
                    schema_name,
                    cascade=True,
                    if_exists=True,
                ))


def test_postgres_refuses_direct_consent_update(postgres_consent_app):
    app, tracked_user_ids = postgres_consent_app
    _user_id, (record_id,) = _seed_consents(
        app,
        tracked_user_ids,
        CATEGORY_ACCOUNT_CONN,
    )

    with app.app_context():
        with pytest.raises(sa.exc.DBAPIError) as raised:
            with db.engine.begin() as connection:
                connection.execute(
                    update(DataConsentLog.__table__)
                    .where(DataConsentLog.id == record_id)
                    .values(consent_given=False)
                )

    assert _sqlstate(raised.value) == "55000"
    assert "append-only" in str(raised.value.orig)


def test_postgres_refuses_direct_consent_delete_without_marker(
    postgres_consent_app,
):
    app, tracked_user_ids = postgres_consent_app
    _user_id, (record_id,) = _seed_consents(
        app,
        tracked_user_ids,
        CATEGORY_ACCOUNT_CONN,
    )

    with app.app_context():
        with pytest.raises(sa.exc.DBAPIError) as raised:
            with db.engine.begin() as connection:
                connection.execute(
                    delete(DataConsentLog.__table__).where(
                        DataConsentLog.id == record_id
                    )
                )

    assert _sqlstate(raised.value) == "55000"
    assert "matching account erasure context" in str(raised.value.orig)


def test_postgres_refuses_consent_truncate_even_with_erasure_marker(
    postgres_consent_app,
):
    app, tracked_user_ids = postgres_consent_app
    user_id, _record_ids = _seed_consents(
        app,
        tracked_user_ids,
        CATEGORY_ACCOUNT_CONN,
    )

    with app.app_context():
        with pytest.raises(sa.exc.DBAPIError) as raised:
            with db.engine.begin() as connection:
                _set_erasure_marker(connection, user_id)
                connection.execute(text("TRUNCATE TABLE data_consent_log"))

    assert _sqlstate(raised.value) == "55000"
    assert "truncation is forbidden" in str(raised.value.orig)


def test_postgres_refuses_mismatched_consent_erasure_marker(
    postgres_consent_app,
):
    app, tracked_user_ids = postgres_consent_app
    user_id, (record_id,) = _seed_consents(
        app,
        tracked_user_ids,
        CATEGORY_ACCOUNT_CONN,
    )

    with app.app_context():
        with pytest.raises(sa.exc.DBAPIError) as raised:
            with db.engine.begin() as connection:
                _set_erasure_marker(connection, user_id + 1)
                connection.execute(
                    delete(DataConsentLog.__table__).where(
                        DataConsentLog.id == record_id
                    )
                )

    assert _sqlstate(raised.value) == "55000"
    assert "matching account erasure context" in str(raised.value.orig)


def test_postgres_matching_erasure_marker_is_transaction_local(
    postgres_consent_app,
):
    app, tracked_user_ids = postgres_consent_app
    user_id, (first_record_id, second_record_id) = _seed_consents(
        app,
        tracked_user_ids,
        CATEGORY_ACCOUNT_CONN,
        CATEGORY_OUTREACH,
    )

    with app.app_context():
        with db.engine.connect() as connection:
            with connection.begin():
                _set_erasure_marker(connection, user_id)
                deleted = connection.execute(
                    delete(DataConsentLog.__table__).where(
                        DataConsentLog.id == first_record_id
                    )
                )
                assert deleted.rowcount == 1

            with connection.begin():
                marker_after_commit = connection.execute(
                    text(
                        "SELECT current_setting("
                        "'app.data_consent_erasure_user_id', true)"
                    )
                ).scalar_one_or_none()
                assert marker_after_commit in (None, "")

            with pytest.raises(sa.exc.DBAPIError) as raised:
                with connection.begin():
                    connection.execute(
                        delete(DataConsentLog.__table__).where(
                            DataConsentLog.id == second_record_id
                        )
                    )

    assert _sqlstate(raised.value) == "55000"


def test_postgres_real_account_erasure_can_delete_consent_history(
    postgres_consent_app,
):
    app, tracked_user_ids = postgres_consent_app
    user_id, _record_ids = _seed_consents(
        app,
        tracked_user_ids,
        CATEGORY_ACCOUNT_CONN,
        CATEGORY_OUTREACH,
    )

    with app.app_context():
        receipt = DataPrivacyService().delete_account(user_id, str(uuid4()))

        assert receipt["is_complete"] is True
        assert receipt["counts"]["data_consent_log"] == 2
        assert DataConsentLog.query.filter_by(user_id=user_id).count() == 0
        assert db.session.get(User, user_id).password_hash == "DELETED"
