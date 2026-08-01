import os
import re
from urllib.parse import unquote, urlsplit

import pytest


DATABASE_URL_ENV = "POSTGRES_RUNTIME_DATABASE_URL"
DISPOSABLE_CONFIRMATION_ENV = "POSTGRES_RUNTIME_DATABASE_CONFIRMED_DISPOSABLE"
_DISPOSABLE_NAME_TOKEN = re.compile(
    r"(?:^|[_-])(?:test|testing|ci|e2e)(?:$|[_-])",
    re.IGNORECASE,
)


def require_disposable_postgres_runtime_url(env=None):
    source = os.environ if env is None else env
    database_url = source.get(DATABASE_URL_ENV)
    if not database_url:
        pytest.skip(f"{DATABASE_URL_ENV} is required")

    if (
        source.get(DISPOSABLE_CONFIRMATION_ENV, "").strip().lower()
        != "true"
    ):
        pytest.fail(
            f"{DISPOSABLE_CONFIRMATION_ENV}=true is required",
            pytrace=False,
        )

    try:
        parsed = urlsplit(database_url)
    except ValueError:
        pytest.fail(
            f"{DATABASE_URL_ENV} must be a valid PostgreSQL URL",
            pytrace=False,
        )
    database_name = unquote(parsed.path.removeprefix("/"))
    if (
        not (
            parsed.scheme == "postgresql"
            or parsed.scheme.startswith("postgresql+")
        )
        or not database_name
        or "/" in database_name
        or not _DISPOSABLE_NAME_TOKEN.search(database_name)
    ):
        pytest.fail(
            f"{DATABASE_URL_ENV} must name a disposable PostgreSQL database "
            "with a test, testing, ci, or e2e token delimited by _, -, "
            "or the database-name boundary",
            pytrace=False,
        )

    return database_url
