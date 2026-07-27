from types import SimpleNamespace

from src.services.post_journey_decision_service import PostJourneyDecisionService
from src.services.venture_state_service import VentureStateService


def test_strategy_uses_canonical_post_journey_mode_and_next_action(app, client, monkeypatch):
    user_id = 1

    monkeypatch.setattr(
        'src.routes.venture_cockpit.verify_session_token',
        lambda: (SimpleNamespace(id=user_id), None, None, 200),
    )
    monkeypatch.setattr(
        VentureStateService,
        'get_or_compute',
        lambda self, uid: {
            'journey_stage': 'IN_PROGRESS',
            'current_phase': 4,
            'phase_gates': {
                f'phase_{index}': {'status': 'VALIDATED_COMPLETE'}
                for index in range(1, 8)
            },
            'blockers': [],
            'next_required_action': {'id': 'state-action', 'title': 'State action'},
            'deliverables_status': {},
        },
    )
    monkeypatch.setattr(
        PostJourneyDecisionService,
        'compute',
        lambda self, uid, state=None: {
            'journey_stage': 'POST_JOURNEY',
            'recommended_mode': 'funding',
            'mode_label': 'Funding Mode',
            'mode_description': 'Prepare funding materials before outreach.',
            'mode_reason': 'Evidence supports a funding readiness review.',
            'next_responsible_action': {
                'type': 'REVIEW_FUNDING_READINESS',
                'title': 'Review funding readiness',
                'why_now': 'Validate the package first.',
                'expected_effect': 'Find missing materials.',
                'url': '/post-journey',
            },
            'evidence_basis': [],
        },
    )

    response = client.get('/api/v1/venture/strategy')
    assert response.status_code == 200
    body = response.get_json()
    assert body['diagnosis']['journey_stage'] == 'POST_JOURNEY'
    assert body['diagnosis']['mode'] == 'funding'
    assert body['diagnosis']['mode_label'] == 'Funding Mode'
    assert body['diagnosis']['why_mode'] == 'Evidence supports a funding readiness review.'
    assert body['next_action']['type'] == 'REVIEW_FUNDING_READINESS'
    assert body['next_action']['title'] == 'Review funding readiness'
    assert any(option['id'] == 'funding' and option['recommended'] for option in body['options'])
