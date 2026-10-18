from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def _migration():
    path = Path(__file__).parents[1] / 'migrations/versions/20260905_01_exact_usage_amounts.py'
    spec = spec_from_file_location('exact_usage_migration', path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _legacy(connection):
    connection.exec_driver_sql('CREATE TABLE credit_account (id INTEGER PRIMARY KEY, balance INTEGER NOT NULL, monthly_cap INTEGER, monthly_spend INTEGER NOT NULL)')
    connection.exec_driver_sql('CREATE TABLE credit_ledger_entry (id INTEGER PRIMARY KEY, actual_cost_eur FLOAT NOT NULL, billed_credits INTEGER NOT NULL, balance_after INTEGER NOT NULL, account_id INTEGER NOT NULL REFERENCES credit_account(id))')
    connection.exec_driver_sql('INSERT INTO credit_account VALUES (1, -7, NULL, 57)')
    connection.exec_driver_sql('INSERT INTO credit_ledger_entry VALUES (1, 0.001, 1, -7, 1)')


def test_upgrade_preserves_historical_amounts_and_legacy_only_downgrade():
    engine = sa.create_engine('sqlite://')
    migration = _migration()
    with engine.begin() as connection:
        _legacy(connection)
        migration.op = Operations(MigrationContext.configure(connection))
        migration.upgrade()
        row = connection.exec_driver_sql('SELECT billed_credits, balance_after, actual_cost_eur_exact, calculation_version FROM credit_ledger_entry').one()
        assert tuple(row) == ('1', '-7', None, 'legacy_whole_credit')
        assert connection.exec_driver_sql('SELECT balance, monthly_cap, monthly_spend FROM credit_account').one() == ('-7', None, '57')
        migration.downgrade()
        assert connection.exec_driver_sql('SELECT billed_credits, balance_after, actual_cost_eur FROM credit_ledger_entry').one() == (1, -7, 0.001)
        assert connection.exec_driver_sql('PRAGMA foreign_key_check').all() == []


@pytest.mark.parametrize('new_data', [
    "UPDATE credit_ledger_entry SET calculation_version='attributable_v2', actual_cost_eur_exact='0.001'",
    "UPDATE credit_account SET balance='-7.000000000000000001'",
])
def test_downgrade_refuses_loss_before_any_schema_change(new_data):
    engine = sa.create_engine('sqlite://')
    migration = _migration()
    with engine.begin() as connection:
        _legacy(connection)
        migration.op = Operations(MigrationContext.configure(connection))
        migration.upgrade()
        connection.exec_driver_sql(new_data)
        with pytest.raises(RuntimeError, match='Cannot downgrade exact usage'):
            migration.downgrade()
        assert 'actual_cost_eur_exact' in {column['name'] for column in sa.inspect(connection).get_columns('credit_ledger_entry')}


def test_fk_enabled_sqlite_fails_before_mutating_the_referenced_account():
    engine = sa.create_engine('sqlite://')
    migration = _migration()
    with engine.begin() as connection:
        connection.exec_driver_sql('PRAGMA foreign_keys=ON')
        _legacy(connection)
        migration.op = Operations(MigrationContext.configure(connection))
        with pytest.raises(RuntimeError, match='offline SQLite'):
            migration.upgrade()
        assert connection.exec_driver_sql('SELECT balance FROM credit_account').scalar() == -7
        assert 'actual_cost_eur_exact' not in {column['name'] for column in sa.inspect(connection).get_columns('credit_ledger_entry')}
        assert connection.exec_driver_sql('PRAGMA foreign_key_check').all() == []
