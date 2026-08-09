import pytest

from tests.postgres_runtime import (
    DATABASE_URL_ENV,
    DISPOSABLE_CONFIRMATION_ENV,
    MIGRATION_DATABASE_URL_ENV,
    MIGRATION_DISPOSABLE_CONFIRMATION_ENV,
    require_disposable_postgres_migration_url,
    require_disposable_postgres_runtime_url,
)


def _environment(database_name, confirmation="true"):
    return {
        DATABASE_URL_ENV: (
            "postgresql://postgres:do-not-echo@example.test/" + database_name
        ),
        DISPOSABLE_CONFIRMATION_ENV: confirmation,
    }


@pytest.mark.parametrize(
    "database_name",
    (
        "changepreneurship_test",
        "changepreneurship-testing-runtime",
        "changepreneurship_ci_source",
        "e2e",
    ),
)
def test_disposable_postgres_runtime_url_accepts_delimited_test_names(
    database_name,
):
    env = _environment(database_name)

    assert require_disposable_postgres_runtime_url(env) == env[DATABASE_URL_ENV]


@pytest.mark.parametrize(
    "database_name",
    (
        "changepreneurship",
        "contest",
        "citadel",
        "testingground",
        "changepreneurship.ci.source",
    ),
)
def test_disposable_postgres_runtime_url_rejects_production_like_names(
    database_name,
):
    with pytest.raises(
        pytest.fail.Exception,
        match="disposable PostgreSQL",
    ) as raised:
        require_disposable_postgres_runtime_url(_environment(database_name))
    assert "do-not-echo" not in str(raised.value)


def test_disposable_postgres_runtime_url_requires_postgresql_scheme():
    env = _environment("changepreneurship_ci")
    env[DATABASE_URL_ENV] = "sqlite:///changepreneurship_ci"

    with pytest.raises(pytest.fail.Exception, match="disposable PostgreSQL"):
        require_disposable_postgres_runtime_url(env)


def test_disposable_postgres_runtime_url_rejects_malformed_url_safely():
    env = _environment("changepreneurship_ci")
    env[DATABASE_URL_ENV] = "postgresql://[malformed/changepreneurship_ci"

    with pytest.raises(
        pytest.fail.Exception,
        match="valid PostgreSQL URL",
    ) as raised:
        require_disposable_postgres_runtime_url(env)
    assert "malformed" not in str(raised.value)


@pytest.mark.parametrize(
    "routing_suffix",
    ("?dbname=production", "#?dbname=production"),
)
def test_disposable_postgres_runtime_url_rejects_routing_override_safely(
    routing_suffix,
):
    env = _environment("changepreneurship_ci")
    env[DATABASE_URL_ENV] += routing_suffix

    with pytest.raises(
        pytest.fail.Exception,
        match="must not include PostgreSQL query parameters",
    ) as raised:
        require_disposable_postgres_runtime_url(env)
    assert "do-not-echo" not in str(raised.value)


@pytest.mark.parametrize("confirmation", ("", "false", "1"))
def test_disposable_postgres_runtime_url_requires_explicit_confirmation(
    confirmation,
):
    with pytest.raises(pytest.fail.Exception, match="CONFIRMED_DISPOSABLE=true"):
        require_disposable_postgres_runtime_url(
            _environment("changepreneurship_ci", confirmation)
        )


def test_disposable_postgres_runtime_url_skips_when_unconfigured():
    with pytest.raises(pytest.skip.Exception, match=DATABASE_URL_ENV):
        require_disposable_postgres_runtime_url({})


def test_disposable_postgres_migration_url_uses_its_separate_environment():
    migration_url = (
        "postgresql://postgres:do-not-echo@example.test/"
        "changepreneurship_ci_migrations"
    )
    env = {
        DATABASE_URL_ENV: (
            "postgresql://postgres:do-not-echo@example.test/"
            "changepreneurship_ci_runtime"
        ),
        DISPOSABLE_CONFIRMATION_ENV: "true",
        MIGRATION_DATABASE_URL_ENV: migration_url,
        MIGRATION_DISPOSABLE_CONFIRMATION_ENV: "true",
    }

    assert require_disposable_postgres_migration_url(env) == migration_url


@pytest.mark.parametrize("confirmation", (None, "", "false", "1"))
def test_disposable_postgres_migration_url_requires_its_confirmation(
    confirmation,
):
    env = {
        MIGRATION_DATABASE_URL_ENV: (
            "postgresql://postgres:do-not-echo@example.test/"
            "changepreneurship_ci_migrations"
        ),
    }
    if confirmation is not None:
        env[MIGRATION_DISPOSABLE_CONFIRMATION_ENV] = confirmation

    with pytest.raises(
        pytest.fail.Exception,
        match="POSTGRES_MIGRATION_DATABASE_CONFIRMED_DISPOSABLE=true",
    ):
        require_disposable_postgres_migration_url(env)


@pytest.mark.parametrize(
    "database_name",
    ("changepreneurship", "migrationproduction", "postgres"),
)
def test_disposable_postgres_migration_url_rejects_production_like_names(
    database_name,
):
    env = {
        MIGRATION_DATABASE_URL_ENV: (
            "postgresql://postgres:do-not-echo@example.test/" + database_name
        ),
        MIGRATION_DISPOSABLE_CONFIRMATION_ENV: "true",
    }

    with pytest.raises(
        pytest.fail.Exception,
        match="disposable PostgreSQL",
    ) as raised:
        require_disposable_postgres_migration_url(env)
    assert "do-not-echo" not in str(raised.value)


@pytest.mark.parametrize(
    "routing_suffix",
    ("?dbname=production", "#?dbname=production"),
)
def test_disposable_postgres_migration_url_rejects_routing_override_safely(
    routing_suffix,
):
    env = {
        MIGRATION_DATABASE_URL_ENV: (
            "postgresql://postgres:do-not-echo@example.test/"
            "changepreneurship_ci_migrations" + routing_suffix
        ),
        MIGRATION_DISPOSABLE_CONFIRMATION_ENV: "true",
    }

    with pytest.raises(
        pytest.fail.Exception,
        match="must not include PostgreSQL query parameters",
    ) as raised:
        require_disposable_postgres_migration_url(env)
    assert "do-not-echo" not in str(raised.value)
