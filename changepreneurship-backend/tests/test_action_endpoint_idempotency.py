from datetime import datetime, timedelta

from src.models.assessment import User, UserSession, db
from src.services.micromentor_integration import OutreachDraft
from src.utils.operator_safety_stop import (
    EXTERNAL_ACTIONS,
    OperatorSafetyStopActive,
    guidance_for,
)


def _headers(app):
    with app.app_context():
        user = User(
            username='action-idempotency-owner',
            email='action-idempotency-owner@example.com',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        db.session.add(UserSession(
            user_id=user.id,
            session_token='action-idempotency-owner-token',
            expires_at=datetime.utcnow() + timedelta(hours=1),
        ))
        db.session.commit()
    return {'Authorization': 'Bearer action-idempotency-owner-token'}


def test_specialized_action_endpoints_return_the_existing_action_on_retry(
    app,
    client,
    monkeypatch,
):
    headers = _headers(app)
    monkeypatch.setattr(
        'src.routes.actions._mentor_integration.draft_outreach',
        lambda *_args, **_kwargs: OutreachDraft(
            subject='Customer discovery advice',
            body='Could we discuss customer discovery?',
            mentor_id='mentor-1',
            platform='micromentor',
            estimated_read_time_seconds=30,
        ),
    )
    monkeypatch.setattr(
        'src.routes.actions._mentor_integration.search_mentors',
        lambda *_args, **_kwargs: [],
    )

    cases = [
        (
            '/api/v1/actions/outreach/draft',
            {
                'mentor': {'id': 'mentor-1', 'name': 'Mentor'},
                'founder_context': {'founder_name': 'Founder'},
            },
            200,
        ),
        (
            '/api/v1/actions/mentors/request-match',
            {'expertise_tags': ['customer-discovery']},
            201,
        ),
        (
            '/api/v1/actions/request-referral',
            {'referral_type': 'LEGAL', 'context': 'Company formation'},
            201,
        ),
    ]

    for url, payload, created_status in cases:
        first = client.post(url, headers=headers, json=payload)
        retry = client.post(url, headers=headers, json=payload)

        assert first.status_code == created_status
        assert retry.status_code == 200
        assert first.json['action_id'] == retry.json['action_id']
        assert retry.json['action']['id'] == first.json['action_id']
        assert retry.json['duplicate'] is True

    first_search = client.post(
        '/api/v1/actions/mentors',
        headers=headers,
        json={'expertise': ['finance']},
    )
    retry_search = client.post(
        '/api/v1/actions/mentors',
        headers=headers,
        json={'expertise': ['finance']},
    )

    assert first_search.status_code == retry_search.status_code == 200
    assert first_search.json['action_id'] == retry_search.json['action_id']
    assert retry_search.json['action']['id'] == first_search.json['action_id']
    assert retry_search.json['duplicate'] is True


def test_mentor_search_reports_operator_stop_without_raw_exception_detail(
    app,
    client,
    monkeypatch,
):
    headers = _headers(app)
    stopped = OperatorSafetyStopActive(EXTERNAL_ACTIONS)
    stopped.args = ('provider detail that must not be returned',)

    def raise_operator_stop(*_args, **_kwargs):
        raise stopped

    monkeypatch.setattr(
        'src.routes.actions._mentor_integration.search_mentors',
        raise_operator_stop,
    )

    response = client.post(
        '/api/v1/actions/mentors',
        headers=headers,
        json={'expertise': ['finance']},
    )

    assert response.status_code == 503
    assert response.json['error_code'] == OperatorSafetyStopActive.code
    assert response.json['error'] == guidance_for(EXTERNAL_ACTIONS)
    assert response.json['retryable'] is True
    assert response.json['integration_available'] is False
    assert 'provider detail' not in response.get_data(as_text=True)
    assert 'not configured' not in response.get_data(as_text=True)


def test_mentor_search_get_cannot_call_provider_or_create_action(
    app,
    client,
    monkeypatch,
):
    headers = _headers(app)
    monkeypatch.setattr(
        'src.routes.actions._mentor_integration.search_mentors',
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError('provider path was called')
        ),
    )
    response = client.get(
        '/api/v1/actions/mentors?q=finance',
        headers=headers,
    )

    assert response.status_code == 405
    assert response.headers['Allow'] == 'POST'
