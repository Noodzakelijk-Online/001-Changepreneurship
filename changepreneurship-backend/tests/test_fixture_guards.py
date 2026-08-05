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


def test_complete_user_fixture_uses_the_active_questionnaire_contract(app):
    from src.models.assessment import Assessment, AssessmentResponse
    from src.models.founder_profile import FounderReadinessProfile
    from src.services.assessment_response_contract import (
        PHASE_RESPONSE_CONTRACTS,
        completion_contract_gaps,
    )

    user_id = CompleteUserGenerator().create_complete_user(
        username='current_contract_fixture',
        email='current-contract-fixture@example.test',
        password='CurrentContract2026!',
    )

    assert user_id is not None
    profile = FounderReadinessProfile.query.filter_by(
        user_id=user_id,
        is_latest=True,
    ).one()
    assert profile.deliverable_status == 'APPROVED'
    assert profile.recommended_route == 'CONTINUE'
    for phase_id in PHASE_RESPONSE_CONTRACTS:
        assessment = Assessment.query.filter_by(
            user_id=user_id,
            phase_id=phase_id,
        ).one()
        response_map = {
            response.question_id: response.get_response_value()
            for response in AssessmentResponse.query.filter_by(
                assessment_id=assessment.id,
            ).all()
        }
        assert completion_contract_gaps(phase_id, response_map) == ((), ())
