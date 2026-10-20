from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def migration(connection):
    path = Path(__file__).parents[1] / 'migrations/versions/20260906_01_component_identity.py'
    spec = spec_from_file_location('component_identity_migration', path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    module.op = Operations(MigrationContext.configure(connection))
    return module


def legacy(connection):
    connection.exec_driver_sql('CREATE TABLE venture_component_record '
                              '(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, venture_id INTEGER, '
                              'component_id TEXT NOT NULL, inputs_json TEXT NOT NULL)')
    connection.exec_driver_sql("INSERT INTO venture_component_record VALUES (1, 91, NULL, 'goals_outcomes', 'saved goals')")


@pytest.mark.parametrize('venture_id', [None, 5])
def test_duplicate_preflight_preserves_every_record_and_adds_no_partial_index(venture_id):
    with sa.create_engine('sqlite://').begin() as connection:
        legacy(connection)
        connection.execute(sa.text('UPDATE venture_component_record SET venture_id=:scope'), {'scope': venture_id})
        connection.execute(sa.text("INSERT INTO venture_component_record VALUES (2, 91, :scope, 'goals_outcomes', 'different saved goals')"), {'scope': venture_id})
        before = connection.exec_driver_sql('SELECT * FROM venture_component_record ORDER BY id').all()
        with pytest.raises(RuntimeError, match='Preserve and reconcile'):
            migration(connection).upgrade()
        assert connection.exec_driver_sql('SELECT * FROM venture_component_record ORDER BY id').all() == before
        assert sa.inspect(connection).get_indexes('venture_component_record') == []


def test_clean_migration_preserves_goals_and_protects_both_scopes():
    with sa.create_engine('sqlite://').begin() as connection:
        legacy(connection)
        update = migration(connection)
        update.upgrade()
        assert connection.exec_driver_sql('SELECT inputs_json FROM venture_component_record WHERE id=1').scalar() == 'saved goals'
        with pytest.raises(sa.exc.IntegrityError):
            connection.exec_driver_sql("INSERT INTO venture_component_record VALUES (2, 91, NULL, 'goals_outcomes', 'duplicate')")
        connection.exec_driver_sql("INSERT INTO venture_component_record VALUES (3, 91, 5, 'goals_outcomes', 'another venture')")
        with pytest.raises(sa.exc.IntegrityError):
            connection.exec_driver_sql("INSERT INTO venture_component_record VALUES (4, 91, 5, 'goals_outcomes', 'duplicate')")
        connection.exec_driver_sql("INSERT INTO venture_component_record VALUES (5, 92, NULL, 'goals_outcomes', 'another owner')")
        connection.exec_driver_sql("INSERT INTO venture_component_record VALUES (6, 91, 6, 'goals_outcomes', 'another scope')")
        before = connection.exec_driver_sql('SELECT * FROM venture_component_record ORDER BY id').all()
        update.downgrade()
        assert connection.exec_driver_sql('SELECT * FROM venture_component_record ORDER BY id').all() == before
        update.upgrade()
        assert {item['name'] for item in sa.inspect(connection).get_indexes('venture_component_record')} == {
            'uq_component_default_scope', 'uq_component_venture_scope'}
