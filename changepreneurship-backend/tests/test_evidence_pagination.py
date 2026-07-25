from datetime import datetime, timedelta

from src.models.assessment import User, UserSession, db
from src.models.ecosystem import EvidenceLedgerEntry


def _headers(app):
    with app.app_context():
        user = User(username='ledger-owner', email='ledger-owner@example.com', password_hash='hashed')
        db.session.add(user)
        db.session.flush()
        db.session.add(UserSession(
            user_id=user.id,
            session_token='ledger-owner-token',
            expires_at=datetime.utcnow() + timedelta(hours=1),
        ))
        db.session.commit()
        return user.id, {'Authorization': 'Bearer ledger-owner-token'}


def test_evidence_list_search_sort_and_pagination_are_scoped_to_the_owner(app, client):
    user_id, headers = _headers(app)
    with app.app_context():
        other_user = User(username='ledger-other', email='ledger-other@example.com', password_hash='hashed')
        db.session.add(other_user)
        db.session.flush()
        base = datetime(2026, 1, 1)
        db.session.add_all([
            EvidenceLedgerEntry(user_id=user_id, evidence_type='survey', strength='DIRECT', description='Customer survey result', created_at=base),
            EvidenceLedgerEntry(user_id=user_id, evidence_type='customer_interview', strength='BEHAVIORAL', description='Customer interview result', created_at=base + timedelta(days=1)),
            EvidenceLedgerEntry(user_id=user_id, evidence_type='market_signal', strength='INDIRECT', description='Market signal', created_at=base + timedelta(days=2)),
            EvidenceLedgerEntry(user_id=other_user.id, evidence_type='survey', strength='DIRECT', description='Customer survey result', created_at=base + timedelta(days=3)),
        ])
        db.session.commit()

    response = client.get(
        '/api/v1/evidence?search=customer&sort=oldest&page=2&per_page=1',
        headers=headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data['total'] == 2
    assert data['page'] == 2
    assert data['pages'] == 2
    assert data['matching_direct_count'] == 2
    assert data['has_previous'] is True
    assert data['has_next'] is False
    assert data['entries'][0]['description'] == 'Customer interview result'


def test_evidence_list_bounds_per_page_and_falls_back_to_newest_sort(app, client):
    _user_id, headers = _headers(app)

    response = client.get('/api/v1/evidence?per_page=1000&page=invalid&sort=unknown', headers=headers)

    assert response.status_code == 200
    data = response.get_json()
    assert data['per_page'] == 100
    assert data['page'] == 1
    assert data['sort'] == 'newest'


def test_evidence_list_clamps_out_of_range_page_to_last_matching_page(app, client):
    user_id, headers = _headers(app)
    with app.app_context():
        base = datetime(2026, 2, 1)
        db.session.add_all([
            EvidenceLedgerEntry(
                user_id=user_id,
                evidence_type='survey',
                strength='DIRECT',
                description='First matching signal',
                created_at=base,
            ),
            EvidenceLedgerEntry(
                user_id=user_id,
                evidence_type='survey',
                strength='DIRECT',
                description='Second matching signal',
                created_at=base + timedelta(days=1),
            ),
        ])
        db.session.commit()

    response = client.get(
        '/api/v1/evidence?search=matching&sort=oldest&page=99&per_page=1',
        headers=headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data['total'] == 2
    assert data['pages'] == 2
    assert data['page'] == 2
    assert data['has_previous'] is True
    assert data['has_next'] is False
    assert data['entries'][0]['description'] == 'Second matching signal'
