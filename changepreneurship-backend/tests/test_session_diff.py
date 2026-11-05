from datetime import datetime, timedelta

from src.models.assessment import User, UserSession, db
from src.models.user_action import UserAction


def test_session_diff_returns_only_owner_events_since_previous_login(app, client):
    with app.app_context():
        owner = User(
            username='session-diff-owner',
            email='session-diff-owner@example.com',
            password_hash='hashed',
        )
        other = User(
            username='session-diff-other',
            email='session-diff-other@example.com',
            password_hash='hashed',
        )
        db.session.add_all([owner, other])
        db.session.flush()
        now = datetime.utcnow().replace(microsecond=0)
        previous_login = now - timedelta(days=2)
        current_login = now
        db.session.add_all([
            UserSession(
                user_id=owner.id,
                session_token='session-diff-previous-token',
                created_at=previous_login,
                expires_at=current_login + timedelta(days=7),
            ),
            UserSession(
                user_id=owner.id,
                session_token='session-diff-current-token',
                created_at=current_login,
                expires_at=current_login + timedelta(days=7),
            ),
        ])
        db.session.add_all([
            UserAction(
                user_id=owner.id,
                action_type='CUSTOMER_INTERVIEW',
                title='Interview action',
                proposed_at=previous_login - timedelta(days=1),
                audit_trail=[
                    {'event': 'PROPOSED', 'at': (previous_login - timedelta(hours=1)).isoformat()},
                    {
                        'event': 'APPROVED',
                        'at': (previous_login + timedelta(hours=2)).isoformat(),
                        'data': {'private_note': 'must not be exposed'},
                    },
                ],
            ),
            UserAction(
                user_id=other.id,
                action_type='CUSTOMER_INTERVIEW',
                title='Other owner action',
                proposed_at=current_login,
                audit_trail=[{'event': 'APPROVED', 'at': current_login.isoformat()}],
            ),
        ])
        # More than 500 later-proposed actions must not hide an event appended
        # to an older action after the preceding session.
        db.session.add_all([
            UserAction(
                user_id=owner.id,
                action_type='CUSTOMER_INTERVIEW',
                title=f'Unchanged action {index}',
                proposed_at=previous_login + timedelta(days=1),
                audit_trail=[],
            )
            for index in range(500)
        ])
        db.session.commit()

    response = client.get(
        '/api/v1/venture/session-diff',
        headers={'Authorization': 'Bearer session-diff-current-token'},
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data['has_previous_session'] is True
    assert data['since'] == previous_login.isoformat()
    assert data['count'] == 1
    assert data['changes'][0]['title'] == 'An action was approved'
    assert data['changes'][0]['action_type'] == 'CUSTOMER_INTERVIEW'
    assert 'private_note' not in str(data)
    assert 'Other owner action' not in str(data)


def test_session_diff_has_no_false_baseline_for_first_session(app, client):
    with app.app_context():
        user = User(
            username='session-diff-first',
            email='session-diff-first@example.com',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        now = datetime.utcnow().replace(microsecond=0)
        db.session.add(UserSession(
            user_id=user.id,
            session_token='session-diff-first-token',
            created_at=now,
            expires_at=now + timedelta(days=7),
        ))
        db.session.commit()

    response = client.get(
        '/api/v1/venture/session-diff',
        headers={'Authorization': 'Bearer session-diff-first-token'},
    )

    assert response.status_code == 200
    assert response.get_json() == {
        'has_previous_session': False,
        'changes': [],
        'count': 0,
        'since': None,
    }
