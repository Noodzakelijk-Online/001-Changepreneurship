from concurrent.futures import ThreadPoolExecutor
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from threading import Event, local
from uuid import uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, delete, event, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.models.assessment import db, User
from src.models.founder_profile import FounderReadinessProfile
from src.models.venture_record import VentureRecord
from tests.postgres_runtime import require_disposable_postgres_runtime_url


def _load_migration():
    path = Path(__file__).parents[1] / 'migrations' / 'versions' / '20260723_02_current_record_invariants.py'
    spec = spec_from_file_location('current_record_invariants_migration', path)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def _load_profile_version_migration():
    path = (
        Path(__file__).parents[1]
        / 'migrations'
        / 'versions'
        / '20260729_01_founder_profile_version_integrity.py'
    )
    spec = spec_from_file_location('founder_profile_version_migration', path)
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


def test_get_or_create_active_recovers_the_concurrent_winner(app, monkeypatch):
    with app.app_context():
        user = User(
            username='venture-race-user',
            email='venture-race@example.com',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        winner = VentureRecord(user_id=user.id, version=1, is_active=True)
        db.session.add(winner)
        db.session.commit()

        query_type = type(VentureRecord.query)
        real_first = query_type.first
        calls = 0

        def miss_once(query):
            nonlocal calls
            calls += 1
            if calls == 1:
                return None
            return real_first(query)

        monkeypatch.setattr(query_type, 'first', miss_once)

        record, created = VentureRecord.get_or_create_active(
            user.id,
            version=1,
        )

        assert created is False
        assert record.id == winner.id
        assert VentureRecord.query.filter_by(
            user_id=user.id,
            is_active=True,
        ).count() == 1


def test_create_latest_can_preserve_an_existing_legacy_profile(app):
    with app.app_context():
        user = User(
            username='legacy-profile-user',
            email='legacy-profile@example.test',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        original, created = FounderReadinessProfile.create_latest(user.id)
        db.session.commit()

        existing, created_again = FounderReadinessProfile.create_latest(
            user.id,
            replace=False,
        )
        db.session.commit()

        assert created is True
        assert created_again is False
        assert existing.id == original.id
        assert FounderReadinessProfile.query.filter_by(
            user_id=user.id,
        ).count() == 1


def test_profile_version_migration_repairs_duplicates_and_is_reversible():
    migration = _load_profile_version_migration()
    engine = create_engine('sqlite:///:memory:')
    metadata = migration.sa.MetaData()
    profile = migration.sa.Table(
        migration._TABLE,
        metadata,
        migration.sa.Column('id', migration.sa.Integer, primary_key=True),
        migration.sa.Column('user_id', migration.sa.Integer, nullable=False),
        migration.sa.Column('version', migration.sa.Integer, nullable=False),
        migration.sa.Column('is_latest', migration.sa.Boolean, nullable=False),
    )
    metadata.create_all(engine)

    with engine.begin() as connection:
        connection.execute(profile.insert(), [
            {'id': 1, 'user_id': 7, 'version': 1, 'is_latest': False},
            {'id': 2, 'user_id': 7, 'version': 1, 'is_latest': False},
            {'id': 3, 'user_id': 7, 'version': 2, 'is_latest': True},
        ])
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()

        rows = connection.execute(
            select(profile.c.version, profile.c.is_latest)
            .where(profile.c.user_id == 7)
            .order_by(profile.c.version)
        ).all()
        assert rows == [(1, False), (2, False), (3, True)]
        assert migration._INDEX in {
            index['name'] for index in inspect(connection).get_indexes(
                migration._TABLE
            )
        }

    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(profile.insert(), {
            'user_id': 7,
            'version': 3,
            'is_latest': False,
        })

    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.downgrade()
        assert migration._INDEX not in {
            index['name'] for index in inspect(connection).get_indexes(
                migration._TABLE
            )
        }


def test_latest_profile_creation_serializes_on_postgres():
    database_url = require_disposable_postgres_runtime_url()

    engine = create_engine(database_url, pool_pre_ping=True)
    suffix = uuid4().hex
    with Session(engine, expire_on_commit=False) as setup_session:
        user = User(
            username=f'profile-race-{suffix}',
            email=f'profile-race-{suffix}@example.test',
            password_hash='hashed',
        )
        setup_session.add(user)
        setup_session.commit()
        user_id = user.id

    first_has_lock = Event()
    release_first = Event()
    second_finished = Event()
    thread_state = local()

    def pause_first_owner_lock(
        _connection,
        _cursor,
        statement,
        _parameters,
        _context,
        _executemany,
    ):
        normalized = ' '.join(statement.lower().split())
        if (
            getattr(thread_state, 'name', None) == 'first'
            and ' from "user" ' in f' {normalized} '
            and ' for update' in normalized
            and 'password_hash' not in normalized
        ):
            first_has_lock.set()
            assert release_first.wait(timeout=10)

    def create_profile(name):
        thread_state.name = name
        try:
            with Session(engine, expire_on_commit=False) as session:
                profile, created = FounderReadinessProfile.create_latest(
                    user_id,
                    session=session,
                    ai_narrative=name,
                )
                session.commit()
                return profile.id, profile.version, created
        finally:
            if name == 'second':
                second_finished.set()

    event.listen(engine, 'after_cursor_execute', pause_first_owner_lock)
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(create_profile, 'first')
            assert first_has_lock.wait(timeout=10)
            second = executor.submit(create_profile, 'second')
            assert not second_finished.wait(timeout=0.25)
            release_first.set()
            results = [
                first.result(timeout=20),
                second.result(timeout=20),
            ]
    finally:
        release_first.set()
        event.remove(engine, 'after_cursor_execute', pause_first_owner_lock)

    with Session(engine) as verification_session:
        profiles = verification_session.execute(
            select(FounderReadinessProfile)
            .where(FounderReadinessProfile.user_id == user_id)
            .order_by(FounderReadinessProfile.version)
        ).scalars().all()
        assert [profile.version for profile in profiles] == [1, 2]
        assert [profile.is_latest for profile in profiles] == [False, True]
        assert {created for _id, _version, created in results} == {True}
        verification_session.execute(delete(User).where(User.id == user_id))
        verification_session.commit()

    engine.dispose()
