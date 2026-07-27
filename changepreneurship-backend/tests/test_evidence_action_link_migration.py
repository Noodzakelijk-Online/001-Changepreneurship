from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect, text


def _load_migration():
    path = Path(__file__).parents[1] / 'migrations' / 'versions' / '20260512_01_evidence_action_link.py'
    spec = spec_from_file_location('evidence_action_link_migration', path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_repaired_user_action_table_is_marked_and_removed_on_downgrade():
    migration = _load_migration()
    engine = create_engine('sqlite:///:memory:')

    with engine.begin() as connection:
        connection.execute(text('CREATE TABLE user (id INTEGER PRIMARY KEY)'))
        connection.execute(text(
            'CREATE TABLE evidence_ledger_entry '
            '(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, created_at DATETIME)'
        ))
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()

        assert inspect(connection).has_table('user_action')
        assert inspect(connection).has_table(migration._OWNERSHIP_TABLE)

        with Operations.context(context):
            migration.downgrade()

        assert not inspect(connection).has_table('user_action')
        assert not inspect(connection).has_table(migration._OWNERSHIP_TABLE)


def test_preexisting_user_action_table_is_preserved_on_downgrade():
    migration = _load_migration()
    engine = create_engine('sqlite:///:memory:')

    with engine.begin() as connection:
        connection.execute(text('CREATE TABLE user (id INTEGER PRIMARY KEY)'))
        connection.execute(text('CREATE TABLE user_action (id INTEGER PRIMARY KEY)'))
        connection.execute(text(
            'CREATE TABLE evidence_ledger_entry '
            '(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, created_at DATETIME)'
        ))
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()
            migration.downgrade()

        assert inspect(connection).has_table('user_action')
        assert not inspect(connection).has_table(migration._OWNERSHIP_TABLE)
