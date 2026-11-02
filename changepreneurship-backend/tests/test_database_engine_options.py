"""Pool classification and lifetime tests without importing src.main."""

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.pool import QueuePool, StaticPool

from src.utils.database_engine_options import database_engine_options
from src.utils.production_config import validate_production_environment


QUEUE_OPTIONS = {
    'pool_size': 10, 'pool_recycle': 300, 'pool_pre_ping': True, 'max_overflow': 5,
}


@pytest.mark.parametrize('uri', [
    'sqlite://', 'sqlite:///', 'sqlite:///:memory:',
    'sqlite+pysqlite://', 'sqlite+pysqlite:///', 'sqlite+pysqlite:///:memory:',
])
def test_plain_memory_survives_aged_connection_and_app_contexts(uri):
    app = Flask(__name__)
    options = database_engine_options(make_url(uri))
    assert options == {'pool_recycle': -1, 'pool_pre_ping': True}
    app.config.update(SQLALCHEMY_DATABASE_URI=uri, SQLALCHEMY_ENGINE_OPTIONS=options)
    db = SQLAlchemy(app)
    with app.app_context():
        engine = db.engine
        assert isinstance(engine.pool, StaticPool)
        with engine.begin() as connection:
            connection.execute(text('CREATE TABLE lifetime_probe (value INTEGER)'))
            connection.execute(text('INSERT INTO lifetime_probe VALUES (42)'))
        # Age the actual pool record, not time.sleep or an alternative engine.
        # A 300-second recycle would close this connection and lose the table.
        engine.pool.connection.starttime -= 301
    try:
        with app.app_context():
            assert db.session.execute(text('SELECT value FROM lifetime_probe')).scalar_one() == 42
    finally:
        engine.dispose()


@pytest.mark.parametrize('uri', [
    'sqlite:///app.sqlite', 'sqlite+pysqlite:///app.sqlite',
    'sqlite:///contains:memory:.sqlite',
    'sqlite:///file:example?mode=memory',
    'sqlite:///file:example?mode=memory&uri=false',
    'sqlite:///file:example?mode=memory&cache=shared&uri=true',
    'postgresql://synthetic:synthetic@127.0.0.1/synthetic',
    'postgresql+psycopg://synthetic:synthetic@127.0.0.1/synthetic',
])
def test_other_database_options_remain_unchanged(uri):
    assert database_engine_options(uri) == QUEUE_OPTIONS


def test_file_database_has_unchanged_real_queue_pool(tmp_path):
    uri = 'sqlite:///' + str(tmp_path / 'synthetic.sqlite')
    engine = create_engine(uri, **database_engine_options(uri))
    try:
        assert isinstance(engine.pool, QueuePool)
        assert engine.pool.size() == 10
        assert engine.pool._max_overflow == 5
        assert engine.pool._recycle == 300
        with engine.connect() as connection:
            assert connection.execute(text('SELECT 1')).scalar_one() == 1
    finally:
        engine.dispose()


def test_postgresql_pool_is_unchanged_without_connecting():
    uri = 'postgresql+psycopg://synthetic:synthetic@127.0.0.1/synthetic'
    engine = create_engine(uri, **database_engine_options(uri))
    try:
        assert isinstance(engine.pool, QueuePool)
        assert engine.pool.size() == 10
        assert engine.pool._max_overflow == 5
        assert engine.pool._recycle == 300
        assert engine.pool._pre_ping is True
    finally:
        engine.dispose()


def test_callers_do_not_share_mutable_options():
    first = database_engine_options('sqlite:///example.sqlite')
    first['pool_size'] = 1
    assert database_engine_options('sqlite:///example.sqlite') == QUEUE_OPTIONS


def test_recycling_control_really_destroys_the_memory_database():
    engine = create_engine('sqlite://', poolclass=StaticPool, pool_recycle=300)
    try:
        with engine.begin() as connection:
            connection.execute(text('CREATE TABLE lifetime_probe (value INTEGER)'))
        engine.pool.connection.starttime -= 301
        with engine.connect() as connection:
            with pytest.raises(OperationalError, match='no such table: lifetime_probe'):
                connection.execute(text('SELECT value FROM lifetime_probe'))
    finally:
        engine.dispose()


@pytest.mark.parametrize('uri', [
    'sqlite://', 'sqlite:///', 'sqlite:///:memory:', 'sqlite+pysqlite:///:memory:',
    'sqlite:///file:example?mode=memory&cache=shared&uri=true',
    'sqlite:///example.sqlite',
])
def test_production_still_rejects_all_sqlite_databases(uri):
    # Other missing deployment settings are intentionally not validated here.
    errors = validate_production_environment({'DATABASE_URL': uri})
    assert 'DATABASE_URL must be a non-placeholder PostgreSQL URL' in errors


@pytest.mark.parametrize('uri', [
    'postgresql://synthetic:synthetic@127.0.0.1/synthetic',
    'postgresql+psycopg://synthetic:synthetic@127.0.0.1/synthetic',
])
def test_production_still_accepts_postgresql_database_urls(uri):
    errors = validate_production_environment({'DATABASE_URL': uri})
    assert not any(error.startswith('DATABASE_URL ') for error in errors)
