import os
import re
from urllib.parse import unquote, urlsplit

import pytest


DATABASE_URL_ENV = "POSTGRES_RUNTIME_DATABASE_URL"
DISPOSABLE_CONFIRMATION_ENV = "POSTGRES_RUNTIME_DATABASE_CONFIRMED_DISPOSABLE"
MIGRATION_DATABASE_URL_ENV = "POSTGRES_MIGRATION_DATABASE_URL"
MIGRATION_DISPOSABLE_CONFIRMATION_ENV = (
    "POSTGRES_MIGRATION_DATABASE_CONFIRMED_DISPOSABLE"
)
_DISPOSABLE_NAME_TOKEN = re.compile(
    r"(?:^|[_-])(?:test|testing|ci|e2e)(?:$|[_-])",
    re.IGNORECASE,
)


def _require_disposable_postgres_url(
    database_url_environment,
    confirmation_environment,
    env=None,
):
    source = os.environ if env is None else env
    database_url = source.get(database_url_environment)
    if not database_url:
        pytest.skip(f"{database_url_environment} is required")

    if (
        source.get(confirmation_environment, "").strip().lower()
        != "true"
    ):
        pytest.fail(
            f"{confirmation_environment}=true is required",
            pytrace=False,
        )

    try:
        parsed = urlsplit(database_url)
    except ValueError:
        pytest.fail(
            f"{database_url_environment} must be a valid PostgreSQL URL",
            pytrace=False,
        )
    if parsed.query or parsed.fragment:
        pytest.fail(
            f"{database_url_environment} must not include PostgreSQL query "
            "parameters or URL fragments",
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
            f"{database_url_environment} must name a disposable PostgreSQL "
            "database "
            "with a test, testing, ci, or e2e token delimited by _, -, "
            "or the database-name boundary",
            pytrace=False,
        )

    return database_url


def require_disposable_postgres_runtime_url(env=None):
    return _require_disposable_postgres_url(
        DATABASE_URL_ENV,
        DISPOSABLE_CONFIRMATION_ENV,
        env,
    )


def require_disposable_postgres_migration_url(env=None):
    return _require_disposable_postgres_url(
        MIGRATION_DATABASE_URL_ENV,
        MIGRATION_DISPOSABLE_CONFIRMATION_ENV,
        env,
    )
