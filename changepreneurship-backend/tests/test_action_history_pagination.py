from datetime import datetime, timedelta

from src.models.assessment import User, UserSession, db
from src.models.user_action import UserAction
from src.services.micromentor_integration import OutreachDraft


def _headers(app):
    with app.app_context():
        user = User(username='history-owner', email='history-owner@example.com', password_hash='hashed')
        db.session.add(user)
        db.session.flush()
        db.session.add(UserSession(
            user_id=user.id,
            session_token='history-owner-token',
            expires_at=datetime.utcnow() + timedelta(hours=1),
        ))
        db.session.commit()
        return user.id, {'Authorization': 'Bearer history-owner-token'}


def test_action_history_is_bounded_searchable_and_excludes_pending_when_requested(app, client):
    user_id, headers = _headers(app)
    with app.app_context():
        other = User(username='history-other', email='history-other@example.com', password_hash='hashed')
        db.session.add(other)
        db.session.flush()
        base = datetime(2026, 1, 1)
        db.session.add_all([
            UserAction(user_id=user_id, action_type='SEND_OUTREACH', title='Customer outreach', approval_status='EXECUTED', proposed_at=base),
            UserAction(user_id=user_id, action_type='DRAFT_DOCUMENT', title='Customer brief', approval_status='OUTCOME_RECORDED', proposed_at=base + timedelta(days=1)),
            UserAction(user_id=user_id, action_type='SEND_OUTREACH', title='Pending customer outreach', approval_status='PROPOSED', proposed_at=base + timedelta(days=2)),
            UserAction(user_id=other.id, action_type='SEND_OUTREACH', title='Customer outreach', approval_status='EXECUTED', proposed_at=base + timedelta(days=3)),
        ])
        db.session.commit()

    response = client.get(
        '/api/v1/actions/history?include_pending=false&search=customer&sort=oldest&page=2&per_page=1',
        headers=headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data['total'] == 2
    assert data['page'] == 2
    assert data['pages'] == 2
    assert data['history'][0]['title'] == 'Customer brief'


def test_outreach_draft_is_saved_in_its_owner_history(app, client, monkeypatch):
    _user_id, headers = _headers(app)

    def draft_outreach(*_args, **_kwargs):
        return OutreachDraft(
            subject='Advice on customer discovery',
            body='Hi Mentor,\n\nCould we discuss customer discovery?',
            mentor_id='mentor-1',
            platform='micromentor',
            estimated_read_time_seconds=45,
        )

    monkeypatch.setattr(
        'src.routes.actions._mentor_integration.draft_outreach',
        draft_outreach,
    )
    response = client.post(
        '/api/v1/actions/outreach/draft',
        headers=headers,
        json={
            'mentor': {'id': 'mentor-1', 'name': 'Mentor', 'expertise': ['research']},
            'founder_context': {'founder_name': 'Founder'},
        },
    )

    assert response.status_code == 200
    action_id = response.get_json()['action_id']
    history = client.get('/api/v1/actions/history?include_pending=false', headers=headers)

    assert history.status_code == 200
    action = next(item for item in history.get_json()['history'] if item['id'] == action_id)
    assert action['action_data'] == {
        'mentor_id': 'mentor-1',
        'subject': 'Advice on customer discovery',
        'body': 'Hi Mentor,\n\nCould we discuss customer discovery?',
    }


def test_action_history_clamps_out_of_range_page_to_last_matching_page(app, client):
    user_id, headers = _headers(app)
    with app.app_context():
        base = datetime(2026, 2, 1)
        db.session.add_all([
            UserAction(
                user_id=user_id,
                action_type='SEND_OUTREACH',
                title='First matching action',
                approval_status='EXECUTED',
                proposed_at=base,
            ),
            UserAction(
                user_id=user_id,
                action_type='SEND_OUTREACH',
                title='Second matching action',
                approval_status='OUTCOME_RECORDED',
                proposed_at=base + timedelta(days=1),
            ),
        ])
        db.session.commit()

    response = client.get(
        '/api/v1/actions/history?include_pending=false&search=matching&sort=oldest&page=99&per_page=1',
        headers=headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data['total'] == 2
    assert data['pages'] == 2
    assert data['page'] == 2
    assert data['has_previous'] is True
    assert data['has_next'] is False
    assert data['history'][0]['title'] == 'Second matching action'


def test_action_history_supports_bounded_limit_alias_without_overriding_per_page(app, client):
    user_id, headers = _headers(app)
    with app.app_context():
        other = User(username='history-limit-other', email='history-limit-other@example.com', password_hash='hashed')
        db.session.add(other)
        db.session.flush()
        base = datetime(2026, 3, 1)
        db.session.add_all([
            UserAction(
                user_id=user_id,
                action_type='DRAFT_DOCUMENT',
                title=f'Owner action {index}',
                approval_status='EXECUTED',
                proposed_at=base + timedelta(minutes=index),
            )
            for index in range(105)
        ])
        db.session.add(UserAction(
            user_id=other.id,
            action_type='DRAFT_DOCUMENT',
            title='Other owner action',
            approval_status='EXECUTED',
            proposed_at=base,
        ))
        db.session.commit()

    legacy = client.get('/api/v1/actions/history?include_pending=false&limit=25', headers=headers)
    bounded = client.get('/api/v1/actions/history?include_pending=false&limit=1000', headers=headers)
    explicit = client.get(
        '/api/v1/actions/history?include_pending=false&limit=1&per_page=23',
        headers=headers,
    )

    assert legacy.status_code == bounded.status_code == explicit.status_code == 200
    assert legacy.json['total'] == bounded.json['total'] == explicit.json['total'] == 105
    assert legacy.json['per_page'] == len(legacy.json['history']) == 25
    assert bounded.json['per_page'] == len(bounded.json['history']) == 100
    assert explicit.json['per_page'] == len(explicit.json['history']) == 23
