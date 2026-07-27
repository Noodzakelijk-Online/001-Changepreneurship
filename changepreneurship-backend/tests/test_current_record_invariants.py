from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest
from sqlalchemy.exc import IntegrityError
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError

from src.models.assessment import db, User
from src.models.founder_profile import FounderReadinessProfile
from src.models.venture_record import VentureRecord


def _load_migration():
    path = Path(__file__).parents[1] / 'migrations' / 'versions' / '20260723_02_current_record_invariants.py'
    spec = spec_from_file_location('current_record_invariants_migration', path)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


@pytest.mark.parametrize('model, flag', [
    (VentureRecord, 'is_active'),
    (FounderReadinessProfile, 'is_latest'),
])
def test_only_one_current_canonical_record_is_allowed_per_user(app, model, flag):
    with app.app_context():
        user = User(username=f'{model.__tablename__}-user', email=f'{model.__tablename__}@example.com', password_hash='hashed')
        db.session.add(user)
        db.session.flush()
        db.session.add_all([
            model(user_id=user.id, **{flag: True}),
            model(user_id=user.id, **{flag: True}),
        ])

        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_upgrade_skips_missing_historical_canonical_tables():
    migration = _load_migration()
    engine = create_engine('sqlite:///:memory:')

    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()

        assert inspect(connection).has_table(migration._OWNERSHIP_TABLE)

        with Operations.context(context):
            migration.downgrade()

        assert not inspect(connection).has_table(migration._OWNERSHIP_TABLE)
