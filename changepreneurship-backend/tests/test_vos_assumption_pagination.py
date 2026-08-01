from datetime import datetime, timedelta

from src.models.assessment import User, UserSession, db
from src.models.vos_records import AssumptionRecord


def _headers(app):
    with app.app_context():
        user = User(username='vos-owner', email='vos-owner@example.com', password_hash='hashed')
        db.session.add(user)
        db.session.flush()
        db.session.add(UserSession(
            user_id=user.id,
            session_token='vos-owner-token',
            expires_at=datetime.utcnow() + timedelta(hours=1),
        ))
        db.session.commit()
        return user.id, {'Authorization': 'Bearer vos-owner-token'}


def test_assumption_list_paginates_filtered_owner_records(app, client):
    user_id, headers = _headers(app)
    with app.app_context():
        other = User(username='vos-other', email='vos-other@example.com', password_hash='hashed')
        db.session.add(other)
        db.session.flush()
        base = datetime(2026, 1, 1)
        db.session.add_all([
            AssumptionRecord(user_id=user_id, assumption_text='Customers will pay', assumption_type='HYPOTHESIS', status='UNTESTED', updated_at=base),
            AssumptionRecord(user_id=user_id, assumption_text='Customers need faster exports', assumption_type='HYPOTHESIS', status='TESTED', updated_at=base + timedelta(days=1)),
            AssumptionRecord(user_id=user_id, assumption_text='Other market belief', assumption_type='USER_BELIEF', status='VALIDATED', updated_at=base + timedelta(days=2)),
            AssumptionRecord(user_id=other.id, assumption_text='Customers will pay', assumption_type='HYPOTHESIS', status='TESTED', updated_at=base + timedelta(days=3)),
        ])
        db.session.commit()

    response = client.get('/api/v1/vos/assumptions?search=customers&type=HYPOTHESIS&sort=oldest&page=2&per_page=1', headers=headers)

    assert response.status_code == 200
    data = response.get_json()
    assert data['count'] == 2
    assert data['tested_count'] == 1
    assert data['page'] == 2
    assert data['pages'] == 2
    assert data['assumptions'][0]['assumption_text'] == 'Customers need faster exports'


def test_assumption_summary_counts_all_owner_records_beyond_first_page(app, client):
    user_id, headers = _headers(app)
    with app.app_context():
        other = User(username='vos-summary-other', email='vos-summary-other@example.com', password_hash='hashed')
        db.session.add(other)
        db.session.flush()
        base = datetime(2026, 2, 1)
        db.session.add_all([
            AssumptionRecord(
                user_id=user_id,
                assumption_text=f'Owner assumption {index}',
                assumption_type='AI_RESEARCH' if index < 5 else 'HYPOTHESIS',
                provenance='AI_PROVIDER' if index < 5 else 'LEGACY_UNKNOWN',
                status='TESTED' if index % 2 == 0 else 'UNTESTED',
                updated_at=base + timedelta(minutes=index),
            )
            for index in range(25)
        ])
        db.session.add(AssumptionRecord(
            user_id=other.id,
            assumption_text='Other owner AI assumption',
            assumption_type='AI_RESEARCH',
            provenance='AI_PROVIDER',
            status='TESTED',
            updated_at=base,
        ))
        db.session.commit()

    response = client.get('/api/v1/vos/assumptions', headers=headers)

    assert response.status_code == 200
    data = response.get_json()
    assert len(data['assumptions']) == 20
    assert not any(item['assumption_type'] == 'AI_RESEARCH' for item in data['assumptions'])
    assert data['count'] == 25
    assert data['tested_count'] == 13
    assert data['ai_count'] == 5


def test_empty_assumption_page_normalizes_out_of_range_request(app, client):
    _user_id, headers = _headers(app)

    response = client.get('/api/v1/vos/assumptions?page=99&per_page=1', headers=headers)

    assert response.status_code == 200
    data = response.get_json()
    assert data['assumptions'] == []
    assert data['count'] == 0
    assert data['page'] == 1
    assert data['pages'] == 0
    assert data['has_previous'] is False
    assert data['has_next'] is False
