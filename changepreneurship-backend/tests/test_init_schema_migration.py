from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect, text


def _load_migration():
    path = Path(__file__).parents[1] / 'migrations' / 'versions' / '479a67b65e65_init_schema.py'
    spec = spec_from_file_location('init_schema_migration', path)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def test_downgrade_tolerates_a_legacy_database_without_user_action():
    migration = _load_migration()
    engine = create_engine('sqlite:///:memory:')

    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()

        connection.execute(text('DROP TABLE user_action'))

        with Operations.context(context):
            migration.downgrade()

        assert not inspect(connection).has_table('user')
