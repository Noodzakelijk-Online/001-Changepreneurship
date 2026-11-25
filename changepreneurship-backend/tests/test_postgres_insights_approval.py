"""Actual disposable PostgreSQL consumption/guard/migration; no paid provider."""
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
import importlib.util
from pathlib import Path
from threading import Barrier
from types import SimpleNamespace
from uuid import uuid4

from alembic.migration import MigrationContext
from alembic.operations import Operations
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from src.models.assessment import db
from src.models.credits import APPROVAL_GUARD, INTRODUCTORY_CREDITS, CreditLedgerEntry
from src.routes import ai_routes
from src.services import credit_service
from tests.test_postgres_ai_boundaries import _seed_user
from tests.test_postgres_ai_execution_registry import registry


def _binding(registry):
    app, _ = registry
    owner = _seed_user(app, [])
    with app.app_context():
        attempt = 'ai-insights-attempt:v1:' + uuid4().hex * 2
        service = SimpleNamespace(groq_model='synthetic-approval-pg')
        usage = {'actual_cost_eur': Fraction('0.4'), 'input_tokens': 100, 'output_tokens': 100}
        quote = ai_routes._insights_cost_quote(owner, attempt, True, service, usage)
        binding = ai_routes._insights_approval_binding(quote['approval_token'], user_id=owner,
            attempt_key=attempt, force_refresh=True, service=service, usage_quote=usage, cost_quote=quote)
        assert binding is not None
        db.session.rollback()
    return app, binding, dict(user_id=owner, action_type='ai_insights_report', category='AI_REASONING',
        actual_cost_eur=Fraction('0.4'), input_tokens=100, output_tokens=100,
        provider='groq', model=service.groq_model, attempt_key=attempt, insights_approval=binding)


def test_postgres_concurrent_same_approval_creates_one_durable_reservation(registry):
    app, binding, kwargs = _binding(registry)
    barrier = Barrier(2)
    def submit():
        with app.app_context():
            try:
                db.session.execute(text("SET LOCAL statement_timeout='2500ms'"))
                db.session.execute(text("SET LOCAL lock_timeout='1500ms'"))
                pid = db.session.execute(text('SELECT pg_backend_pid()')).scalar_one()
                barrier.wait(timeout=5)
                allowed, receipt = credit_service.charge(**kwargs)
                return pid, allowed, receipt.get('error')
            finally:
                db.session.remove()
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(submit) for _ in range(2)]
        try:
            results = [future.result(timeout=10) for future in futures]
        finally:
            barrier.abort()
    assert len({result[0] for result in results}) == 2
    assert sorted(result[1] for result in results) == [False, True]
    assert [result[2] for result in results if not result[1]] == ['AI_APPROVAL_ALREADY_USED']
    with app.app_context():
        db.engine.dispose()
        row = CreditLedgerEntry.query.filter_by(user_id=binding.user_id).one()
        assert row.approval_fingerprint == binding.fingerprint
        assert row.billed_credits == binding.billed_credits
        account = credit_service.get_or_create_account(binding.user_id)
        assert account.balance == INTRODUCTORY_CREDITS - binding.billed_credits


@pytest.mark.parametrize('value', [None, 'f' * 64])
def test_postgres_native_sql_cannot_clear_or_replace_consumed_identity(registry, value):
    app, binding, kwargs = _binding(registry)
    with app.app_context():
        assert credit_service.charge(**kwargs)[0]
        with pytest.raises(IntegrityError) as error:
            db.session.execute(text('UPDATE credit_ledger_entry SET approval_fingerprint=:value '
                'WHERE user_id=:owner'), {'value': value, 'owner': binding.user_id})
            db.session.commit()
        assert error.value.orig.sqlstate == '23514'
        db.session.rollback()
        assert CreditLedgerEntry.query.filter_by(user_id=binding.user_id).one().approval_fingerprint == binding.fingerprint


def test_postgres_unique_identity_is_not_only_an_application_precheck(registry):
    app, binding, kwargs = _binding(registry)
    with app.app_context():
        assert credit_service.charge(**kwargs)[0]
        row = CreditLedgerEntry.query.filter_by(user_id=binding.user_id).one()
        duplicate = CreditLedgerEntry(user_id=row.user_id, account_id=row.account_id,
            action_type=row.action_type, category=row.category, actual_cost_eur=0.4,
            billed_credits=10, balance_after=30, approval_fingerprint=binding.fingerprint)
        db.session.add(duplicate)
        with pytest.raises(IntegrityError) as error: db.session.commit()
        assert error.value.orig.sqlstate == '23505'
        db.session.rollback()


@pytest.mark.parametrize('consumed', [False, True])
def test_postgres_migration_downgrade_never_discards_consumed_identity(registry, consumed):
    app, _ = registry
    path = Path(__file__).parents[1] / 'migrations/versions/20261023_04_insights_approval_consumption.py'
    spec = importlib.util.spec_from_file_location('isolated_approval_migration', path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    assert migration.GUARD == APPROVAL_GUARD
    with app.app_context(), db.engine.connect() as connection:
        transaction = connection.begin()
        try:
            schema = 'approval_' + uuid4().hex
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
            connection.execute(text(f'SET LOCAL search_path TO "{schema}"'))
            connection.execute(text('CREATE TABLE credit_ledger_entry '
                '(id INTEGER PRIMARY KEY, action_type VARCHAR(80) NOT NULL)'))
            with Operations.context(MigrationContext.configure(connection)):
                migration.upgrade()
                if consumed:
                    connection.execute(text('INSERT INTO credit_ledger_entry '
                        '(id,action_type,approval_fingerprint) VALUES (1,:action,:fingerprint)'),
                        {'action': 'ai_insights_report', 'fingerprint': 'a' * 64})
                    with pytest.raises(RuntimeError, match='Cannot discard'): migration.downgrade()
                    assert connection.execute(text('SELECT approval_fingerprint FROM credit_ledger_entry')).scalar_one() == 'a' * 64
                else:
                    migration.downgrade()
                    columns = connection.execute(text('SELECT column_name FROM information_schema.columns '
                        'WHERE table_schema=:schema AND table_name=:table'),
                        {'schema': schema, 'table': 'credit_ledger_entry'}).scalars().all()
                    assert 'approval_fingerprint' not in columns
        finally:
            transaction.rollback()  # only isolated test schema, never retained data
