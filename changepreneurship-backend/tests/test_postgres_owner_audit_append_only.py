from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from threading import Event
from time import monotonic, sleep
from types import SimpleNamespace
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from flask import Flask
from sqlalchemy import delete, text, update

from src.models.account_erasure_receipt import AccountErasureReceipt
from src.models.assessment import User, db
from src.models.owner_audit_event import OwnerAuditEvent
from src.models.workspace import (
    Workspace,
    WorkspaceInvitation,
    invitation_email_digest,
)
from src.services.data_privacy_service import DataPrivacyService
from src.services.insights_report_service import InsightsReportService
from src.services.owner_audit_service import record_owner_event
from tests.postgres_runtime import require_disposable_postgres_runtime_url

ERASURE_MARKER = 'app.owner_audit_erasure_user_id'
TRIGGER_NAMES = {
    'owner_audit_event_append_only_guard',
    'owner_audit_event_truncate_guard',
}
RECEIPT_TRIGGER_NAMES = {
    'account_erasure_receipt_immutable_guard',
    'account_erasure_receipt_truncate_guard',
}


def _sqlstate(error):
    return getattr(error.orig, 'sqlstate', None) or getattr(
        error.orig,
        'pgcode',
        None,
    )


def _owner_lifecycle_migration():
    path = (
        Path(__file__).parents[1]
        / 'migrations'
        / 'versions'
        / '20260801_01_owner_lifecycle_audit.py'
    )
    spec = spec_from_file_location(path.stem, path)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def _set_erasure_marker(connection, user_id):
    connection.execute(
        text(
            "SELECT set_config("
            "'app.owner_audit_erasure_user_id', :user_id, true)"
        ),
        {'user_id': str(user_id)},
    )


def _trigger_names(connection, table_name, schema_name=None):
    return set(connection.execute(
        text(
            """
            SELECT trigger.tgname
            FROM pg_catalog.pg_trigger AS trigger
            JOIN pg_catalog.pg_class AS relation
              ON relation.oid = trigger.tgrelid
            JOIN pg_catalog.pg_namespace AS namespace
              ON namespace.oid = relation.relnamespace
            WHERE namespace.nspname = COALESCE(:schema_name, current_schema())
              AND relation.relname = :table_name
              AND trigger.tgisinternal = false
            """
        ),
        {'schema_name': schema_name, 'table_name': table_name},
    ).scalars())


@pytest.fixture
def postgres_owner_audit_app():
    database_url = require_disposable_postgres_runtime_url()
    app = Flask(f'postgres-owner-audit-{uuid4().hex}')
    app.config.update(
        SECRET_KEY='postgres-owner-audit-test-secret-not-for-production',
        INVITATION_LOOKUP_KEY=(
            'postgres-owner-audit-invitation-key-not-for-production'
        ),
        SQLALCHEMY_DATABASE_URI=database_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        TESTING=True,
    )
    db.init_app(app)
    tracked_user_ids = []

    with app.app_context():
        assert db.engine.dialect.name == 'postgresql'
        connection = db.session.connection()
        assert _trigger_names(
            connection,
            'owner_audit_event',
        ) == TRIGGER_NAMES
        assert _trigger_names(
            connection,
            'account_erasure_receipt',
        ) == RECEIPT_TRIGGER_NAMES
        db.session.rollback()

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
                    # Erasure receipts are intentionally undeletable. This
                    # fixture uses a disposable database and leaves their
                    # anonymized parent rows for database teardown.
                    continue
                connection.execute(
                    text(
                        "SELECT set_config("
                        "'app.data_consent_erasure_user_id', :user_id, true)"
                    ),
                    {'user_id': str(user_id)},
                )
                _set_erasure_marker(connection, user_id)
                connection.execute(
                    delete(User.__table__).where(User.id == user_id)
                )
        db.engine.dispose()


def _seed_events(app, tracked_user_ids, count=1):
    suffix = uuid4().hex
    with app.app_context():
        user = User(
            username=f'owner-audit-pg-{suffix}',
            email=f'owner-audit-pg-{suffix}@example.test',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        tracked_user_ids.append(user.id)
        events = [
            record_owner_event(
                user_id=user.id,
                event_type='account.created',
                resource_type='user',
                resource_id=user.id,
                metadata={'status': 'ACTIVE'},
            )
            for _index in range(count)
        ]
        db.session.commit()
        return user.id, tuple(event.id for event in events)


def test_postgres_create_all_bootstrap_installs_owner_audit_guards(
    postgres_owner_audit_app,
):
    app, _tracked_user_ids = postgres_owner_audit_app
    schema_name = f'p116_owner_audit_bootstrap_{uuid4().hex}'

    with app.app_context():
        try:
            with db.engine.begin() as connection:
                connection.execute(sa.schema.CreateSchema(schema_name))
                quoted_schema = connection.dialect.identifier_preparer.quote(
                    schema_name
                )
                connection.exec_driver_sql(
                    f'SET LOCAL search_path TO {quoted_schema}'
                )
                translated = connection.execution_options(
                    schema_translate_map={None: schema_name},
                )
                User.__table__.create(translated)
                OwnerAuditEvent.__table__.create(translated)
                AccountErasureReceipt.__table__.create(translated)

            with db.engine.connect() as connection:
                assert _trigger_names(
                    connection,
                    'owner_audit_event',
                    schema_name,
                ) == TRIGGER_NAMES
                assert _trigger_names(
                    connection,
                    'account_erasure_receipt',
                    schema_name,
                ) == RECEIPT_TRIGGER_NAMES
        finally:
            with db.engine.begin() as connection:
                connection.execute(sa.schema.DropSchema(
                    schema_name,
                    cascade=True,
                    if_exists=True,
                ))


def test_postgres_refuses_direct_owner_audit_update(
    postgres_owner_audit_app,
):
    app, tracked_user_ids = postgres_owner_audit_app
    _user_id, (event_id,) = _seed_events(app, tracked_user_ids)

    with app.app_context():
        with pytest.raises(sa.exc.DBAPIError) as raised:
            with db.engine.begin() as connection:
                connection.execute(
                    update(OwnerAuditEvent.__table__)
                    .where(OwnerAuditEvent.id == event_id)
                    .values(actor_kind='SYSTEM')
                )

    assert _sqlstate(raised.value) == '55000'
    assert 'append-only' in str(raised.value.orig)


def test_postgres_refuses_owner_audit_delete_without_matching_marker(
    postgres_owner_audit_app,
):
    app, tracked_user_ids = postgres_owner_audit_app
    user_id, (event_id,) = _seed_events(app, tracked_user_ids)

    with app.app_context():
        with pytest.raises(sa.exc.DBAPIError) as missing_marker:
            with db.engine.begin() as connection:
                connection.execute(
                    delete(OwnerAuditEvent.__table__).where(
                        OwnerAuditEvent.id == event_id
                    )
                )
        with pytest.raises(sa.exc.DBAPIError) as wrong_marker:
            with db.engine.begin() as connection:
                _set_erasure_marker(connection, user_id + 1)
                connection.execute(
                    delete(OwnerAuditEvent.__table__).where(
                        OwnerAuditEvent.id == event_id
                    )
                )

    assert _sqlstate(missing_marker.value) == '55000'
    assert _sqlstate(wrong_marker.value) == '55000'
    assert 'matching account erasure context' in str(wrong_marker.value.orig)


def test_postgres_refuses_owner_audit_truncate_even_with_marker(
    postgres_owner_audit_app,
):
    app, tracked_user_ids = postgres_owner_audit_app
    user_id, _event_ids = _seed_events(app, tracked_user_ids)

    with app.app_context():
        with pytest.raises(sa.exc.DBAPIError) as raised:
            with db.engine.begin() as connection:
                _set_erasure_marker(connection, user_id)
                connection.execute(text('TRUNCATE TABLE owner_audit_event'))

    assert _sqlstate(raised.value) == '55000'
    assert 'truncation is forbidden' in str(raised.value.orig)


def test_postgres_downgrade_refuses_nonempty_owner_evidence_before_ddl(
    postgres_owner_audit_app,
):
    app, tracked_user_ids = postgres_owner_audit_app
    _seed_events(app, tracked_user_ids)

    with app.app_context():
        migration = _owner_lifecycle_migration()
        connection = db.session.connection()
        migration.op = SimpleNamespace(get_bind=lambda: connection)
        with pytest.raises(RuntimeError, match='retained evidence'):
            migration.downgrade()
        assert _trigger_names(
            connection,
            'owner_audit_event',
        ) == TRIGGER_NAMES
        assert _trigger_names(
            connection,
            'account_erasure_receipt',
        ) == RECEIPT_TRIGGER_NAMES
        db.session.rollback()


def test_postgres_downgrade_refuses_erasure_receipt_before_ddl(
    postgres_owner_audit_app,
    monkeypatch,
):
    app, tracked_user_ids = postgres_owner_audit_app
    user_id, _event_ids = _seed_events(app, tracked_user_ids)
    monkeypatch.setattr(InsightsReportService, 'invalidate_cache', lambda *_: True)

    with app.app_context():
        receipt = DataPrivacyService().delete_account(user_id, str(uuid4()))
        assert receipt['is_complete'] is True

        migration = _owner_lifecycle_migration()
        connection = db.session.connection()
        migration.op = SimpleNamespace(get_bind=lambda: connection)
        with pytest.raises(RuntimeError, match='account_erasure_receipt'):
            migration.downgrade()
        assert _trigger_names(
            connection,
            'owner_audit_event',
        ) == TRIGGER_NAMES
        assert _trigger_names(
            connection,
            'account_erasure_receipt',
        ) == RECEIPT_TRIGGER_NAMES
        db.session.rollback()


def test_postgres_downgrade_lock_timeout_preserves_evidence_ddl(
    postgres_owner_audit_app,
    monkeypatch,
):
    app, _tracked_user_ids = postgres_owner_audit_app
    migration = _owner_lifecycle_migration()
    monkeypatch.setattr(
        migration,
        '_POSTGRES_DOWNGRADE_LOCK_TIMEOUT',
        '100ms',
    )

    with app.app_context():
        with (
            db.engine.connect() as blocker,
            db.engine.connect() as downgrade_connection,
        ):
            migration.op = Operations(
                MigrationContext.configure(downgrade_connection)
            )
            with blocker.begin():
                blocker.exec_driver_sql(
                    'LOCK TABLE owner_audit_event IN ROW EXCLUSIVE MODE'
                )
                with pytest.raises(RuntimeError, match='tables are busy'):
                    with downgrade_connection.begin():
                        migration.downgrade()

        with db.engine.connect() as connection:
            inspector = sa.inspect(connection)
            assert inspector.has_table('owner_audit_event')
            assert inspector.has_table('account_erasure_receipt')
            assert _trigger_names(
                connection,
                'owner_audit_event',
            ) == TRIGGER_NAMES
            assert _trigger_names(
                connection,
                'account_erasure_receipt',
            ) == RECEIPT_TRIGGER_NAMES


def test_postgres_downgrade_waits_for_erasure_then_refuses_receipt():
    database_url = require_disposable_postgres_runtime_url()
    engine = sa.create_engine(database_url)
    schema_name = f'owner_audit_lock_{uuid4().hex}'
    quoted_schema = engine.dialect.identifier_preparer.quote(schema_name)
    downgrade_pid_ready = Event()
    downgrade_pid = {}

    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(f'CREATE SCHEMA {quoted_schema}')
            connection.exec_driver_sql(
                f'SET LOCAL search_path TO {quoted_schema}'
            )
            connection.exec_driver_sql('''
                CREATE TABLE "user" (
                    id INTEGER PRIMARY KEY,
                    username VARCHAR(80) NOT NULL,
                    email VARCHAR(120) NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    created_at TIMESTAMP WITHOUT TIME ZONE,
                    last_login TIMESTAMP WITHOUT TIME ZONE,
                    user_type VARCHAR(50),
                    user_type_detected_at TIMESTAMP WITHOUT TIME ZONE,
                    user_type_confirmed BOOLEAN NOT NULL DEFAULT FALSE
                )
            ''')
            connection.exec_driver_sql('''
                INSERT INTO "user" (
                    id,
                    username,
                    email,
                    password_hash,
                    user_type_confirmed
                ) VALUES (
                    1,
                    'deleted_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
                    'deleted_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa@anonymized.invalid',
                    'DELETED',
                    FALSE
                )
            ''')

        migration = _owner_lifecycle_migration()
        with engine.connect() as connection:
            connection.exec_driver_sql(
                f'SET search_path TO {quoted_schema}'
            )
            connection.commit()
            migration.op = Operations(MigrationContext.configure(connection))
            with connection.begin():
                migration.upgrade()
                connection.exec_driver_sql('''
                    INSERT INTO owner_audit_event (
                        user_id,
                        actor_kind,
                        event_type,
                        resource_type,
                        correlation_key,
                        event_metadata
                    ) VALUES (
                        1,
                        'SYSTEM',
                        'test.erasure',
                        'user',
                        'erasure-owner-event',
                        '{}'::json
                    )
                ''')

        def downgrade():
            with engine.connect() as connection:
                connection.exec_driver_sql(
                    f'SET search_path TO {quoted_schema}'
                )
                connection.commit()
                with connection.begin():
                    connection.exec_driver_sql(
                        "SET LOCAL statement_timeout = '15s'"
                    )
                    downgrade_pid['value'] = connection.scalar(
                        sa.text('SELECT pg_backend_pid()')
                    )
                    downgrade_pid_ready.set()
                    migration.op = Operations(
                        MigrationContext.configure(connection)
                    )
                    migration.downgrade()

        with engine.connect() as erasure:
            erasure.exec_driver_sql(f'SET search_path TO {quoted_schema}')
            erasure.commit()
            erasure_transaction = erasure.begin()
            _set_erasure_marker(erasure, 1)
            deleted = erasure.exec_driver_sql(
                'DELETE FROM owner_audit_event WHERE user_id = 1'
            )
            assert deleted.rowcount == 1

            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(downgrade)
                try:
                    assert downgrade_pid_ready.wait(timeout=10)
                    with engine.connect() as observer:
                        deadline = monotonic() + 10
                        lock_state = set()
                        while monotonic() < deadline:
                            lock_state = {
                                tuple(row)
                                for row in observer.execute(sa.text('''
                                SELECT
                                    relation.relname,
                                    lock.mode,
                                    lock.granted
                                FROM pg_catalog.pg_locks AS lock
                                JOIN pg_catalog.pg_class AS relation
                                  ON relation.oid = lock.relation
                                JOIN pg_catalog.pg_namespace AS namespace
                                  ON namespace.oid = relation.relnamespace
                                WHERE lock.pid = :pid
                                  AND namespace.nspname = :schema_name
                                  AND relation.relname IN (
                                      'account_erasure_receipt',
                                      'owner_audit_event'
                                  )
                            '''), {
                                'pid': downgrade_pid['value'],
                                'schema_name': schema_name,
                            })
                            }
                            if (
                                'owner_audit_event',
                                'AccessExclusiveLock',
                                False,
                            ) in lock_state:
                                break
                            if future.done():
                                future.result()
                                raise AssertionError(
                                    'Downgrade completed before waiting for '
                                    'the erasure transaction'
                                )
                            sleep(0.01)
                        else:
                            raise AssertionError(
                                'Downgrade did not wait on owner_audit_event; '
                                f'observed locks: {sorted(lock_state)}'
                            )

                    assert (
                        'account_erasure_receipt',
                        'AccessExclusiveLock',
                        True,
                    ) not in lock_state
                    erasure.exec_driver_sql('''
                        INSERT INTO account_erasure_receipt (
                            receipt_id,
                            anonymized_user_id,
                            deleted_at,
                            operation_token_hash,
                            counts
                        ) VALUES (
                            'del_bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb',
                            1,
                            CURRENT_TIMESTAMP,
                            'cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc',
                            '{"user_anonymized": 1}'::json
                        )
                    ''')
                    erasure_transaction.commit()

                    with pytest.raises(
                        RuntimeError,
                        match='account_erasure_receipt',
                    ):
                        future.result(timeout=10)
                finally:
                    if erasure_transaction.is_active:
                        erasure_transaction.rollback()
                    if (
                        not future.done()
                        and downgrade_pid_ready.is_set()
                    ):
                        with engine.begin() as canceller:
                            canceller.execute(
                                sa.text(
                                    'SELECT pg_cancel_backend(:pid)'
                                ),
                                {'pid': downgrade_pid['value']},
                            )

        with engine.connect() as connection:
            inspector = sa.inspect(connection)
            assert inspector.has_table(
                'owner_audit_event',
                schema=schema_name,
            )
            assert inspector.has_table(
                'account_erasure_receipt',
                schema=schema_name,
            )
            assert connection.scalar(sa.text(
                f'SELECT count(*) FROM {quoted_schema}.owner_audit_event'
            )) == 0
            assert connection.scalar(sa.text(
                f'SELECT count(*) FROM '
                f'{quoted_schema}.account_erasure_receipt'
            )) == 1
    finally:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                f'DROP SCHEMA IF EXISTS {quoted_schema} CASCADE'
            )
        engine.dispose()


def test_postgres_invitation_digest_migration_survives_secret_key_rotation(
    postgres_owner_audit_app,
):
    app, tracked_user_ids = postgres_owner_audit_app
    suffix = uuid4().hex

    with app.app_context():
        owner = User(
            username=f'invite-migration-owner-{suffix}',
            email=f'invite-migration-owner-{suffix}@example.test',
            password_hash='hashed',
        )
        target = User(
            username=f'invite-migration-target-{suffix}',
            email=f'invite-migration-target-{suffix}@example.test',
            password_hash='hashed',
        )
        db.session.add_all((owner, target))
        db.session.flush()
        tracked_user_ids.extend((owner.id, target.id))
        workspace = Workspace(
            name='Invitation digest migration',
            owner_id=owner.id,
        )
        db.session.add(workspace)
        db.session.flush()

        migration = _owner_lifecycle_migration()
        legacy_key = app.config['SECRET_KEY']
        target_invitation = WorkspaceInvitation(
            workspace_id=workspace.id,
            email_digest=migration._legacy_invitation_digest(
                target.email,
                legacy_key,
            ),
            token_hash='a' * 64,
            role='member',
            status='PENDING',
            invited_by_user_id=owner.id,
            expires_at=datetime.utcnow() + timedelta(days=1),
        )
        unmatched_invitation = WorkspaceInvitation(
            workspace_id=workspace.id,
            email_digest=migration._legacy_invitation_digest(
                f'unmatched-{suffix}@example.test',
                legacy_key,
            ),
            token_hash='b' * 64,
            role='member',
            status='PENDING',
            invited_by_user_id=owner.id,
            expires_at=datetime.utcnow() + timedelta(days=1),
        )
        db.session.add_all((target_invitation, unmatched_invitation))
        db.session.commit()

        connection = db.session.connection()
        migration.op = SimpleNamespace(get_bind=lambda: connection)
        migration._migrate_invitation_digests()
        db.session.commit()

        stable_digest = migration._invitation_digest(
            target.email,
            app.config['INVITATION_LOOKUP_KEY'],
        )
        assert db.session.get(
            WorkspaceInvitation,
            target_invitation.id,
        ).email_digest == stable_digest
        unmatched = db.session.get(
            WorkspaceInvitation,
            unmatched_invitation.id,
        )
        assert unmatched.status == 'EXPIRED'
        assert unmatched.email_digest is None
        assert unmatched.token_hash is None

        app.config['SECRET_KEY'] = 'rotated-session-key-not-for-production'
        assert invitation_email_digest(target.email) == stable_digest

        # Keep the shared disposable runtime tidy for later PostgreSQL tests.
        db.session.delete(workspace)
        db.session.commit()


def test_postgres_matching_erasure_marker_is_transaction_local(
    postgres_owner_audit_app,
):
    app, tracked_user_ids = postgres_owner_audit_app
    user_id, (first_event_id, second_event_id) = _seed_events(
        app,
        tracked_user_ids,
        count=2,
    )

    with app.app_context():
        with db.engine.begin() as connection:
            _set_erasure_marker(connection, user_id)
            connection.execute(
                delete(OwnerAuditEvent.__table__).where(
                    OwnerAuditEvent.id == first_event_id
                )
            )

        with pytest.raises(sa.exc.DBAPIError) as raised:
            with db.engine.begin() as connection:
                connection.execute(
                    delete(OwnerAuditEvent.__table__).where(
                        OwnerAuditEvent.id == second_event_id
                    )
                )

    assert _sqlstate(raised.value) == '55000'


def test_postgres_account_erasure_removes_owner_audit_events(
    postgres_owner_audit_app,
    monkeypatch,
):
    app, tracked_user_ids = postgres_owner_audit_app
    user_id, _event_ids = _seed_events(app, tracked_user_ids, count=2)
    monkeypatch.setattr(InsightsReportService, 'invalidate_cache', lambda *_: True)

    with app.app_context():
        operation_id = str(uuid4())
        receipt = DataPrivacyService().delete_account(user_id, operation_id)

        assert receipt['is_complete'] is True
        assert receipt['counts']['owner_audit_event'] == 2
        assert OwnerAuditEvent.query.filter_by(user_id=user_id).count() == 0
        assert db.session.get(User, user_id).password_hash == 'DELETED'
        persisted = AccountErasureReceipt.query.filter_by(
            anonymized_user_id=user_id,
        ).one()
        assert persisted.to_dict() == {
            key: receipt[key]
            for key in ('receipt_id', 'deleted_at', 'counts')
        }

        # Simulate a successful commit whose HTTP response was lost.
        retry = DataPrivacyService().delete_account(user_id, operation_id)
        assert retry == receipt


def test_postgres_refuses_receipt_update_delete_and_truncate(
    postgres_owner_audit_app,
    monkeypatch,
):
    app, tracked_user_ids = postgres_owner_audit_app
    user_id, _event_ids = _seed_events(app, tracked_user_ids)
    monkeypatch.setattr(InsightsReportService, 'invalidate_cache', lambda *_: True)

    with app.app_context():
        receipt = DataPrivacyService().delete_account(user_id, str(uuid4()))
        receipt_id = receipt['receipt_id']

        operations = (
            update(AccountErasureReceipt.__table__)
            .where(AccountErasureReceipt.receipt_id == receipt_id)
            .values(counts={'user_anonymized': 0}),
            delete(AccountErasureReceipt.__table__).where(
                AccountErasureReceipt.receipt_id == receipt_id
            ),
            text('TRUNCATE TABLE account_erasure_receipt'),
        )
        for statement in operations:
            with pytest.raises(sa.exc.DBAPIError) as raised:
                with db.engine.begin() as connection:
                    connection.execute(statement)
            assert _sqlstate(raised.value) == '55000'
            assert 'immutable' in str(raised.value.orig)


def test_postgres_refuses_receipt_for_a_sentinel_only_account(
    postgres_owner_audit_app,
):
    app, tracked_user_ids = postgres_owner_audit_app
    user_id, _event_ids = _seed_events(app, tracked_user_ids)

    with app.app_context():
        with db.engine.begin() as connection:
            connection.execute(
                update(User.__table__)
                .where(User.id == user_id)
                .values(password_hash='DELETED')
            )
        with pytest.raises(sa.exc.DBAPIError) as raised:
            with db.engine.begin() as connection:
                connection.execute(
                    AccountErasureReceipt.__table__.insert().values(
                        receipt_id=f'del_{uuid4().hex}',
                        anonymized_user_id=user_id,
                        deleted_at=sa.func.now(),
                        operation_token_hash=(
                            AccountErasureReceipt.operation_hash(str(uuid4()))
                        ),
                        counts={'user_anonymized': 1},
                    )
                )

    assert _sqlstate(raised.value) == '55000'
    assert 'requires an anonymized account' in str(raised.value.orig)


@pytest.mark.parametrize('counts', (
    {'user': 'private founder data'},
    {'private_founder_email': 1},
))
def test_postgres_refuses_non_count_receipt_payloads(
    postgres_owner_audit_app,
    counts,
):
    app, tracked_user_ids = postgres_owner_audit_app
    suffix = uuid4().hex

    with app.app_context():
        user = User(
            username=f'erasure-invalid-pg-{suffix}',
            email=f'erasure-invalid-pg-{suffix}@example.test',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.commit()
        tracked_user_ids.append(user.id)
        user.username = f'deleted_{suffix}'
        user.email = f'deleted_{suffix}@anonymized.invalid'
        user.password_hash = 'DELETED'
        user.created_at = None
        user.last_login = None
        user.user_type = None
        user.user_type_detected_at = None
        user.user_type_confirmed = False
        db.session.commit()

        with pytest.raises(sa.exc.DBAPIError) as raised:
            with db.engine.begin() as connection:
                connection.execute(
                    AccountErasureReceipt.__table__.insert().values(
                        receipt_id=f'del_{uuid4().hex}',
                        anonymized_user_id=user.id,
                        deleted_at=sa.func.now(),
                        operation_token_hash=(
                            AccountErasureReceipt.operation_hash(str(uuid4()))
                        ),
                        counts=counts,
                    )
                )

    assert _sqlstate(raised.value) == '55000'
    assert 'count' in str(raised.value.orig)
