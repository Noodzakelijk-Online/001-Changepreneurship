import pytest

from src.models.onboarding import OnboardingSnapshot
from src.services.first_snapshot_service import FirstSnapshotService


BASE_ANSWERS = {
    'q_problem': 'Independent founders lose hours reconciling invoices manually.',
    'q_who': 'Independent service founders with recurring customers.',
    'q_fear': 'Running out of time before proving demand.',
}


@pytest.mark.parametrize('regulatory', ['yes', 'unsure'])
def test_regulatory_select_choices_fail_closed(regulatory):
    snapshot = FirstSnapshotService().compute(
        'clear_idea',
        {
            **BASE_ANSWERS,
            'q_evidence': 'validated',
            'q_runway': 'sixPlusMonths',
            'q_time': 'fifteenPlusHours',
            'q_regulatory': regulatory,
        },
    )

    assert snapshot['is_regulated'] is True
    assert snapshot['initial_phase_route'] == 1
    assert snapshot['regulatory_caution']


def test_low_select_choices_do_not_become_positive_signals():
    snapshot = FirstSnapshotService().compute(
        'clear_idea',
        {
            **BASE_ANSWERS,
            'q_evidence': 'personalExperience',
            'q_runway': 'underThreeMonths',
            'q_time': 'underFiveHours',
            'q_regulatory': 'no',
        },
    )

    assert snapshot['founder_readiness'] == 'MEDIUM'
    assert snapshot['evidence_signal'] == 'NONE'
    assert snapshot['has_evidence'] is False
    assert any('runway' in risk.lower() for risk in snapshot['all_risks'])
    assert any('time' in risk.lower() for risk in snapshot['all_risks'])


def test_positive_select_choices_preserve_validated_evidence():
    snapshot = FirstSnapshotService().compute(
        'clear_idea',
        {
            **BASE_ANSWERS,
            'q_evidence': 'validated',
            'q_runway': 'threeToSixMonths',
            'q_time': 'fiveToFifteenHours',
            'q_regulatory': 'no',
        },
    )

    assert snapshot['founder_readiness'] == 'HIGH'
    assert snapshot['evidence_signal'] == 'EXISTS'
    assert snapshot['has_evidence'] is True
    assert snapshot['is_regulated'] is False


def test_legacy_free_text_intake_remains_supported():
    snapshot = FirstSnapshotService().compute(
        'clear_idea',
        {
            **BASE_ANSWERS,
            'q_evidence': 'Interviewed five customers who confirmed the problem.',
            'q_runway': '6 months',
            'q_time': '10 hours per week',
            'q_regulatory': '',
        },
    )

    assert snapshot['founder_readiness'] == 'HIGH'
    assert snapshot['has_evidence'] is True


def test_intake_persists_the_fail_closed_regulatory_route(app, client):
    registration = client.post('/api/auth/register', json={
        'username': 'regulated-intake-founder',
        'email': 'regulated-intake-founder@example.test',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    }).json

    response = client.post(
        '/api/v1/onboarding/intake',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={
            'starting_point': 'clear_idea',
            'answers': {
                **BASE_ANSWERS,
                'q_evidence': 'validated',
                'q_runway': 'sixPlusMonths',
                'q_time': 'fifteenPlusHours',
                'q_regulatory': 'unsure',
            },
        },
    )

    assert response.status_code == 201
    assert response.json['is_regulated'] is True
    assert response.json['recommended_phase'] == 1
    with app.app_context():
        stored = OnboardingSnapshot.query.one()
        assert stored.recommended_starting_phase == 1
        assert stored.raw_intake['_snapshot']['is_regulated'] is True
