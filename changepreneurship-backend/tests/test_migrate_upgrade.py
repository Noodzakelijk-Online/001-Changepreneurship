import pytest
import sqlalchemy as sa

import migrate_upgrade
from migrate_upgrade import (
    MINIMUM_SUPPORTED_UPGRADE_REVISION,
    _migration_mode,
    _validate_supported_upgrade_revisions,
    get_head_revision,
)


@pytest.fixture
def connection():
    engine = sa.create_engine('sqlite://')
    with engine.begin() as connection:
        yield connection
    engine.dispose()


def _execute(connection, *statements):
    for statement in statements:
        connection.execute(sa.text(statement))


@pytest.mark.parametrize(
    'statements',
    (
        (),
        (
            'CREATE TABLE alembic_version '
            '(version_num VARCHAR(255) NOT NULL)',
        ),
    ),
    ids=('no-relations', 'empty-version-table'),
)
def test_only_a_truly_empty_application_schema_can_bootstrap(
    connection,
    statements,
):
    _execute(connection, *statements)

    assert _migration_mode(connection) == 'bootstrap'


@pytest.mark.parametrize(
    'statements',
    (
        ('CREATE TABLE user (id INTEGER PRIMARY KEY)',),
        ('CREATE TABLE assessment (id INTEGER PRIMARY KEY)',),
        ('CREATE VIEW founder_summary AS SELECT 1 AS id',),
        (
            'CREATE TABLE alembic_version '
            '(version_num VARCHAR(255) NOT NULL)',
            'CREATE TABLE assessment (id INTEGER PRIMARY KEY)',
        ),
    ),
    ids=(
        'legacy-user-table',
        'partial-schema-without-user',
        'application-view',
        'partial-schema-with-empty-version-table',
    ),
)
def test_non_empty_unversioned_schemas_fail_without_mutation(
    connection,
    statements,
):
    _execute(connection, *statements)
    inspector = sa.inspect(connection)
    tables_before = set(inspector.get_table_names())
    views_before = set(inspector.get_view_names())

    with pytest.raises(
        RuntimeError,
        match='non-empty application schema has no recorded Alembic revision',
    ):
        _migration_mode(connection)

    inspector = sa.inspect(connection)
    assert set(inspector.get_table_names()) == tables_before
    assert set(inspector.get_view_names()) == views_before


def test_versioned_application_schema_uses_alembic_upgrade(connection):
    _execute(
        connection,
        'CREATE TABLE user (id INTEGER PRIMARY KEY)',
        'CREATE TABLE alembic_version (version_num VARCHAR(255) NOT NULL)',
        "INSERT INTO alembic_version VALUES ('branch_a')",
        "INSERT INTO alembic_version VALUES ('branch_b')",
    )

    assert _migration_mode(connection) == 'upgrade'


@pytest.mark.parametrize(
    'revision',
    (
        MINIMUM_SUPPORTED_UPGRADE_REVISION,
        get_head_revision(),
    ),
    ids=('minimum-supported-baseline', 'current-head'),
)
def test_reviewed_upgrade_baseline_and_descendants_are_supported(
    connection,
    revision,
):
    _execute(
        connection,
        'CREATE TABLE user (id INTEGER PRIMARY KEY)',
        'CREATE TABLE alembic_version (version_num VARCHAR(255) NOT NULL)',
        f"INSERT INTO alembic_version VALUES ('{revision}')",
    )

    assert _validate_supported_upgrade_revisions(connection) == (revision,)


@pytest.mark.parametrize(
    'revision',
    (
        'workspace_memberships',
        'add_mvp_infra_logic',
        '20260513_01_sprint13',
        'unknown_revision',
    ),
    ids=(
        'immediate-pre-baseline-revision',
        'legacy-mvp-branch',
        'legacy-sprint13-branch',
        'unknown-revision',
    ),
)
def test_pre_baseline_or_unknown_revisions_fail_before_mutation(
    connection,
    revision,
):
    _execute(
        connection,
        'CREATE TABLE user (id INTEGER PRIMARY KEY)',
        'CREATE TABLE alembic_version (version_num VARCHAR(255) NOT NULL)',
        f"INSERT INTO alembic_version VALUES ('{revision}')",
    )
    tables_before = set(sa.inspect(connection).get_table_names())

    with pytest.raises(
        RuntimeError,
        match='minimum supported in-place upgrade baseline',
    ):
        _validate_supported_upgrade_revisions(connection)

    assert set(sa.inspect(connection).get_table_names()) == tables_before
    assert connection.execute(
        sa.text('SELECT version_num FROM alembic_version')
    ).scalar_one() == revision


@pytest.mark.parametrize(
    'statements, message',
    (
        (
            (
                'CREATE TABLE alembic_version '
                '(version_num VARCHAR(255) NOT NULL)',
                "INSERT INTO alembic_version VALUES ('head')",
            ),
            'revision metadata exists without an application schema',
        ),
        (
            (
                'CREATE TABLE user (id INTEGER PRIMARY KEY)',
                'CREATE TABLE alembic_version '
                '(version_num VARCHAR(255) NOT NULL)',
                "INSERT INTO alembic_version VALUES ('')",
            ),
            'Malformed Alembic revision metadata',
        ),
    ),
    ids=('version-without-schema', 'blank-version'),
)
def test_inconsistent_version_metadata_fails_closed(
    connection,
    statements,
    message,
):
    _execute(connection, *statements)

    with pytest.raises(RuntimeError, match=message):
        _migration_mode(connection)


class _RecordingConnection:
    def __init__(self, events, *, fail_unlock=False):
        self.events = events
        self.fail_unlock = fail_unlock

    def execute(self, statement, parameters=None):
        sql = str(statement)
        if 'pg_advisory_unlock' in sql:
            self.events.append('unlock')
            if self.fail_unlock:
                raise RuntimeError('unlock connection failed')
        elif 'pg_advisory_lock' in sql:
            self.events.append('lock')
        else:
            raise AssertionError(f'Unexpected SQL: {sql}')
        assert parameters == {
            'lock_id': migrate_upgrade.MIGRATION_ADVISORY_LOCK_ID,
        }
        return self

    def commit(self):
        self.events.append('commit')

    def rollback(self):
        self.events.append('rollback')

    def invalidate(self):
        self.events.append('invalidate')

    def close(self):
        self.events.append('close')


class _RecordingEngine:
    class _Dialect:
        name = 'postgresql'

    dialect = _Dialect()

    def __init__(self, events, *, fail_unlock=False):
        self.events = events
        self.connection = _RecordingConnection(
            events,
            fail_unlock=fail_unlock,
        )

    def connect(self):
        self.events.append('connect')
        return self.connection

    def dispose(self):
        self.events.append('dispose')


def _configure_locked_main(monkeypatch, events, *, fail_unlock=False):
    engine = _RecordingEngine(events, fail_unlock=fail_unlock)
    monkeypatch.setenv(
        'DATABASE_URL',
        'postgresql+psycopg://migration-lock.test/db',
    )
    monkeypatch.setenv('FLASK_SKIP_DOTENV', '1')
    monkeypatch.setattr(migrate_upgrade, 'get_head_revision', lambda: 'head')
    monkeypatch.setattr(
        migrate_upgrade,
        'create_engine',
        lambda *args, **kwargs: engine,
    )
    return engine


def test_postgres_lock_spans_complete_migration_and_releases_on_success(
    monkeypatch,
):
    events = []
    engine = _configure_locked_main(monkeypatch, events)

    def run_migration(actual_engine, head_revision):
        assert actual_engine is engine
        assert head_revision == 'head'
        events.append('inspect-bootstrap-or-upgrade')

    monkeypatch.setattr(
        migrate_upgrade,
        '_run_migration_with_lock_held',
        run_migration,
    )

    migrate_upgrade.main()

    assert events == [
        'connect',
        'lock',
        'commit',
        'inspect-bootstrap-or-upgrade',
        'unlock',
        'commit',
        'close',
        'dispose',
    ]


def test_postgres_lock_releases_when_migration_fails(monkeypatch):
    events = []
    _configure_locked_main(monkeypatch, events)

    def fail_migration(*_args):
        events.append('inspect-bootstrap-or-upgrade')
        raise RuntimeError('migration failed')

    monkeypatch.setattr(
        migrate_upgrade,
        '_run_migration_with_lock_held',
        fail_migration,
    )

    with pytest.raises(RuntimeError, match='migration failed'):
        migrate_upgrade.main()

    assert events == [
        'connect',
        'lock',
        'commit',
        'inspect-bootstrap-or-upgrade',
        'unlock',
        'commit',
        'close',
        'dispose',
    ]


def test_postgres_lock_discards_session_when_explicit_unlock_fails(
    monkeypatch,
):
    events = []
    _configure_locked_main(monkeypatch, events, fail_unlock=True)
    monkeypatch.setattr(
        migrate_upgrade,
        '_run_migration_with_lock_held',
        lambda *_args: events.append('inspect-bootstrap-or-upgrade'),
    )

    migrate_upgrade.main()

    assert events == [
        'connect',
        'lock',
        'commit',
        'inspect-bootstrap-or-upgrade',
        'unlock',
        'invalidate',
        'close',
        'dispose',
    ]


def test_sqlite_keeps_existing_skip_path_without_advisory_lock(monkeypatch):
    monkeypatch.setenv('DATABASE_URL', 'sqlite:///:memory:')
    monkeypatch.setenv('FLASK_SKIP_DOTENV', '1')
    monkeypatch.setattr(migrate_upgrade, 'get_head_revision', lambda: 'head')

    def unexpected_engine(*_args, **_kwargs):
        raise AssertionError('SQLite skip path must not create an engine')

    monkeypatch.setattr(migrate_upgrade, 'create_engine', unexpected_engine)

    migrate_upgrade.main()
