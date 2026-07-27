from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect, text


def _load_migration():
    path = Path(__file__).parents[1] / 'migrations' / 'versions' / '20260709_01a_external_connection.py'
    spec = spec_from_file_location('external_connection_migration', path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_downgrade_preserves_a_preexisting_ownership_table():
    migration = _load_migration()
    engine = create_engine('sqlite:///:memory:')

    with engine.begin() as connection:
        connection.execute(text(
            'CREATE TABLE migration_external_connection_owner '
            '(id INTEGER PRIMARY KEY)'
        ))
        connection.execute(text(
            'INSERT INTO migration_external_connection_owner (id) VALUES (1)'
        ))

        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.downgrade()

        assert inspect(connection).has_table('migration_external_connection_owner')
        assert connection.execute(text(
            'SELECT count(*) FROM migration_external_connection_owner'
        )).scalar_one() == 1


def test_upgrade_records_owned_objects_in_legacy_id_only_ownership_table():
    migration = _load_migration()
    engine = create_engine('sqlite:///:memory:')

    with engine.begin() as connection:
        connection.execute(text('CREATE TABLE user (id INTEGER PRIMARY KEY)'))
        connection.execute(text('CREATE TABLE user_action (id INTEGER PRIMARY KEY)'))
        connection.execute(text(
            'CREATE TABLE migration_external_connection_owner '
            '(id INTEGER PRIMARY KEY)'
        ))
        connection.execute(text(
            'INSERT INTO migration_external_connection_owner (id) VALUES (7)'
        ))

        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()

        owned_names = {
            row[0]
            for row in connection.execute(text(
                'SELECT object_name FROM migration_external_connection_owner '
                'WHERE object_name IS NOT NULL'
            ))
        }
        assert 'external_connection.table' in owned_names
        assert 'email_send_log.table' in owned_names
        ids = [
            row[0]
            for row in connection.execute(text(
                'SELECT id FROM migration_external_connection_owner '
                'WHERE object_name IS NOT NULL ORDER BY id'
            ))
        ]
        assert ids[0] == 8
        assert ids == list(range(8, 8 + len(ids)))


def test_legacy_ownership_table_gets_a_safe_explicit_next_id():
    migration = _load_migration()
    engine = create_engine('sqlite:///:memory:')

    with engine.begin() as connection:
        connection.execute(text(
            'CREATE TABLE migration_external_connection_owner '
            '(id INTEGER NOT NULL PRIMARY KEY)'
        ))
        connection.execute(text(
            'INSERT INTO migration_external_connection_owner (id) VALUES (11)'
        ))

        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration._ensure_ownership_table()
            migration._record_owned('external_connection.table')

        assert connection.execute(text(
            'SELECT id, object_name FROM migration_external_connection_owner '
            'WHERE object_name = :object_name'
        ), {'object_name': 'external_connection.table'}).one() == (12, 'external_connection.table')


def test_legacy_ownership_table_downgrade_removes_only_migration_owned_column():
    migration = _load_migration()
    engine = create_engine('sqlite:///:memory:')

    with engine.begin() as connection:
        connection.execute(text('CREATE TABLE user (id INTEGER PRIMARY KEY)'))
        connection.execute(text('CREATE TABLE user_action (id INTEGER PRIMARY KEY)'))
        connection.execute(text(
            'CREATE TABLE migration_external_connection_owner '
            '(id INTEGER PRIMARY KEY)'
        ))
        connection.execute(text(
            'INSERT INTO migration_external_connection_owner (id) VALUES (7)'
        ))

        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()
            migration.downgrade()

        columns = [column['name'] for column in inspect(connection).get_columns(
            'migration_external_connection_owner'
        )]
        assert columns == ['id']
        assert connection.execute(text(
            'SELECT count(*) FROM migration_external_connection_owner'
        )).scalar_one() == 1
