from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def _migration(connection):
    path = Path(__file__).parents[1] / 'migrations/versions/20260905_02_exact_credit_reversals.py'
    spec = spec_from_file_location('exact_reversal_migration', path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    module.op = Operations(MigrationContext.configure(connection))
    return module


def _legacy(connection):
    connection.exec_driver_sql('''CREATE TABLE credit_checkout_intent (
        id INTEGER PRIMARY KEY, credits INTEGER NOT NULL, amount_cents INTEGER NOT NULL,
        reversed_credits INTEGER NOT NULL DEFAULT 0, reversed_amount_cents INTEGER NOT NULL DEFAULT 0,
        CONSTRAINT ck_credit_checkout_intent_reversed_credits CHECK (reversed_credits >= 0 AND reversed_credits <= credits))''')
    connection.exec_driver_sql('''CREATE TABLE credit_ledger_entry (
        id INTEGER PRIMARY KEY, reversed_credits INTEGER NOT NULL DEFAULT 0,
        reversed_amount_cents INTEGER NOT NULL DEFAULT 0, billed_credits TEXT NOT NULL,
        calculation_version VARCHAR(32) NOT NULL,
        CONSTRAINT ck_credit_ledger_entry_reversed_credits CHECK (reversed_credits >= 0))''')
    connection.exec_driver_sql('''CREATE TABLE credit_purchase_adjustment (
        id INTEGER PRIMARY KEY, checkout_intent_id INTEGER NOT NULL REFERENCES credit_checkout_intent(id))''')
    connection.exec_driver_sql('INSERT INTO credit_checkout_intent VALUES (1, 100, 1000, 1, 19)')
    connection.exec_driver_sql("INSERT INTO credit_ledger_entry VALUES (1, 1, 19, '-100', 'legacy_whole_credit')")
    connection.exec_driver_sql('INSERT INTO credit_purchase_adjustment VALUES (1, 1)')


def test_upgrade_and_legacy_downgrade_preserve_rounding_history_and_foreign_keys():
    with sa.create_engine('sqlite://').begin() as connection:
        _legacy(connection)
        migration = _migration(connection)
        migration.upgrade()
        for table in ['credit_checkout_intent', 'credit_ledger_entry']:
            assert tuple(connection.exec_driver_sql(
                f'SELECT reversed_credits, reversed_amount_cents, reversal_calculation_version FROM {table}'
            ).one()) == ('1', 19, 'legacy_whole_credit')
        assert connection.exec_driver_sql('PRAGMA foreign_key_check').all() == []
        migration.downgrade()
        assert connection.exec_driver_sql('SELECT reversed_credits FROM credit_checkout_intent').scalar() == 1
        assert connection.exec_driver_sql('SELECT reversed_credits FROM credit_ledger_entry').scalar() == 1
        assert connection.exec_driver_sql('PRAGMA foreign_key_check').all() == []
        migration.upgrade()
        connection.exec_driver_sql("UPDATE credit_checkout_intent SET reversed_credits='0.1', reversal_calculation_version='cent_exact_v2'")
        connection.exec_driver_sql("UPDATE credit_ledger_entry SET reversed_credits='0.1', reversal_calculation_version='cent_exact_v2'")
        assert connection.exec_driver_sql('SELECT reversed_credits FROM credit_checkout_intent').scalar() == '0.1'
        assert connection.exec_driver_sql('SELECT billed_credits, calculation_version FROM credit_ledger_entry').one() == ('-100', 'legacy_whole_credit')


@pytest.mark.parametrize('change', [
    "UPDATE credit_checkout_intent SET reversal_calculation_version='cent_exact_v2', reversed_credits='0'",
    "UPDATE credit_ledger_entry SET reversal_calculation_version='cent_exact_v2'",
    "UPDATE credit_checkout_intent SET reversed_credits='1.1'",
    "UPDATE credit_ledger_entry SET reversed_credits='1.1'",
])
def test_downgrade_refuses_new_purchase_policy_or_fraction_before_any_ddl(change):
    with sa.create_engine('sqlite://').begin() as connection:
        _legacy(connection)
        migration = _migration(connection)
        migration.upgrade()
        connection.exec_driver_sql(change)
        schema_before = connection.exec_driver_sql("SELECT name, sql FROM sqlite_master ORDER BY name").all()
        with pytest.raises(RuntimeError, match='Cannot downgrade exact reversals'):
            migration.downgrade()
        assert connection.exec_driver_sql("SELECT name, sql FROM sqlite_master ORDER BY name").all() == schema_before


@pytest.mark.parametrize('table', ['credit_checkout_intent', 'credit_ledger_entry'])
def test_upgrade_rejects_fractional_legacy_reversals_without_ddl(table):
    with sa.create_engine('sqlite://').begin() as connection:
        _legacy(connection)
        connection.exec_driver_sql(f'UPDATE {table} SET reversed_credits=1.1')
        migration = _migration(connection)
        with pytest.raises(RuntimeError, match='Cannot migrate malformed legacy reversal amounts'):
            migration.upgrade()
        assert 'reversal_calculation_version' not in {
            column['name'] for column in sa.inspect(connection).get_columns('credit_checkout_intent')
        }


def test_fk_enabled_sqlite_must_be_taken_offline_before_table_recreation():
    with sa.create_engine('sqlite://').begin() as connection:
        connection.exec_driver_sql('PRAGMA foreign_keys=ON')
        _legacy(connection)
        with pytest.raises(RuntimeError, match='offline SQLite'):
            _migration(connection).upgrade()
        assert connection.exec_driver_sql('PRAGMA foreign_key_check').all() == []
        assert connection.exec_driver_sql('SELECT reversed_credits FROM credit_checkout_intent').scalar() == 1


@pytest.mark.parametrize(('table', 'value'), [
    ('credit_checkout_intent', '-0.1'), ('credit_checkout_intent', '100.1'),
    ('credit_ledger_entry', '-0.1'),
])
def test_migrated_checks_reject_negative_and_over_purchase_reversals(table, value):
    with sa.create_engine('sqlite://').begin() as connection:
        _legacy(connection)
        _migration(connection).upgrade()
        with pytest.raises(sa.exc.IntegrityError):
            connection.execute(sa.text(f'UPDATE {table} SET reversed_credits=:value'), {'value': value})
