import os
import sys

import pytest
from sqlalchemy import inspect

os.environ.setdefault("ENABLE_TEST_HELPERS", "true")
os.environ.setdefault("FLASK_ENV", "testing")
os.environ.setdefault(
    "SANDBOX_WEBHOOK_SECRET",
    "deterministic-test-only-sandbox-signing-secret",
)

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC_PATH = os.path.join(PROJECT_ROOT, "src")
if SRC_PATH not in sys.path:
    sys.path.insert(0, SRC_PATH)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


from src.models.assessment import db
from src.main import app as _app
from src.utils.limiter import limiter


@pytest.fixture
def app(request, tmp_path):
    # Threaded request tests opt into a temporary file-backed database because
    # SQLite's default thread-local in-memory pool gives each worker a separate
    # empty database. Other tests retain the faster isolated in-memory setup.
    test_database_uri = "sqlite:///:memory:"
    if getattr(request, "param", None) == "threaded":
        test_database_uri = f"sqlite:///{tmp_path.as_posix()}/test.sqlite"
    _app.config.update(
        TESTING=True,
        SQLALCHEMY_DATABASE_URI=test_database_uri,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SECRET_KEY="test-secret-key",
        INVITATION_LOOKUP_KEY="test-invitation-lookup-key",
        RATELIMIT_ENABLED=False,
    )
    limiter.enabled = False

    with _app.app_context():
        # `src.main` initializes Flask-SQLAlchemy before this fixture switches
        # to its in-memory URI. Drop the cached development engine so the
        # configured test database is actually used; otherwise tests mutate a
        # persistent, partially-created SQLite file between runs.
        db.session.remove()
        engines_by_app = getattr(db, '_app_engines', None)
        make_engine = getattr(db, '_make_engine', None)
        try:
            engines = engines_by_app[_app]
            supports_reset = callable(make_engine) and hasattr(engines, 'clear')
        except (AttributeError, KeyError, TypeError):
            supports_reset = False
        if not supports_reset:
            db.engine.dispose()
            pytest.fail(
                'Flask-SQLAlchemy no longer exposes the engine-reset hooks '
                'required by this isolated in-memory test fixture.'
            )
        for engine in engines.values():
            engine.dispose()
        engines.clear()
        engines[None] = make_engine(
            None,
            {'url': _app.config['SQLALCHEMY_DATABASE_URI']},
            _app,
        )
        db.drop_all()
        db.create_all()
        inspector = inspect(db.engine)
        for table in db.metadata.tables.values():
            if not inspector.has_table(table.name):
                continue
            for index in table.indexes:
                index.create(bind=db.engine, checkfirst=True)
        yield _app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()
