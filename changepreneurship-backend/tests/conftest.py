import os
import sys

import pytest
from sqlalchemy import inspect

os.environ.setdefault("ENABLE_TEST_HELPERS", "true")
os.environ.setdefault("FLASK_ENV", "testing")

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
def app():
    _app.config.update(
        TESTING=True,
        SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SECRET_KEY="test-secret-key",
        RATELIMIT_ENABLED=False,
    )
    limiter.enabled = False

    with _app.app_context():
        # The application module may have initialized its development SQLite
        # file before this fixture switches configuration.  Start from a
        # clean schema so a prior run cannot leave partial tables or indexes.
        db.session.remove()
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
