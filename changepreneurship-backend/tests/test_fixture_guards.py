import pytest

from src.services.complete_user_generator import CompleteUserGenerator
from src.services.test_data_generator import TestDataGenerator as DashboardTestDataGenerator
from src.utils.test_fixtures import require_non_production_test_helpers


def test_fixture_creation_requires_explicit_non_production_test_helpers(monkeypatch):
    monkeypatch.setenv('FLASK_ENV', 'development')
    monkeypatch.setenv('ENABLE_TEST_HELPERS', 'false')

    with pytest.raises(RuntimeError, match='Test fixtures require'):
        require_non_production_test_helpers()
    with pytest.raises(RuntimeError, match='Test fixtures require'):
        DashboardTestDataGenerator().create_test_user()
    with pytest.raises(RuntimeError, match='Test fixtures require'):
        CompleteUserGenerator().create_complete_user()


def test_fixture_creation_is_rejected_in_production_even_when_enabled(monkeypatch):
    monkeypatch.setenv('FLASK_ENV', 'production')
    monkeypatch.setenv('ENABLE_TEST_HELPERS', 'true')

    with pytest.raises(RuntimeError, match='Test fixtures require'):
        require_non_production_test_helpers()


@pytest.mark.parametrize('environment', ['', 'production-like', 'PROD'])
def test_fixture_creation_requires_an_explicit_allowlisted_environment(monkeypatch, environment):
    monkeypatch.setenv('FLASK_ENV', environment)
    monkeypatch.setenv('ENABLE_TEST_HELPERS', 'true')

    with pytest.raises(RuntimeError, match='Test fixtures require'):
        require_non_production_test_helpers()
