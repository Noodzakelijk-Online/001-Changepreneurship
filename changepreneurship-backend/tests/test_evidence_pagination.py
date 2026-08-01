from datetime import datetime, timedelta

from sqlalchemy import event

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


def test_evidence_summary_is_owner_scoped_and_independent_of_filters_and_pages(app, client):
    user_id, headers = _headers(app)
    with app.app_context():
        other_user = User(username='ledger-summary-other', email='ledger-summary-other@example.com', password_hash='hashed')
        db.session.add(other_user)
        db.session.flush()
        now = datetime.utcnow()
        db.session.add_all([
            EvidenceLedgerEntry(
                user_id=user_id,
                evidence_type='survey',
                strength='DIRECT',
                description='Matching direct signal',
                stale_at=now + timedelta(days=1),
            ),
            EvidenceLedgerEntry(
                user_id=user_id,
                evidence_type='mentor_feedback',
                strength='BELIEF',
                description='Old founder belief',
                stale_at=now - timedelta(days=1),
                externally_validated=True,
                validated_by='Ledger reviewer',
            ),
            EvidenceLedgerEntry(
                user_id=user_id,
                evidence_type='market_signal',
                strength='INDIRECT',
                description='Separate market signal',
                stale_at=None,
            ),
            EvidenceLedgerEntry(
                user_id=other_user.id,
                evidence_type='survey',
                strength='BEHAVIORAL',
                description='Other owner signal',
                stale_at=now - timedelta(days=1),
                externally_validated=True,
                validated_by='Other reviewer',
            ),
        ])
        db.session.commit()

    response = client.get(
        '/api/v1/evidence?search=Matching&page=1&per_page=1',
        headers=headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data['total'] == 1
    assert data['summary']['total'] == 3
    assert data['summary']['direct_count'] == 1
    assert data['summary']['stale_count'] == 1
    assert data['summary']['validated_count'] == 1
    assert data['summary']['strength_distribution']['by_strength'] == {
        'AI_RESEARCH': 0,
        'BEHAVIORAL': 0,
        'BELIEF': 1,
        'DESK_RESEARCH': 0,
        'DIRECT': 1,
        'INDIRECT': 1,
        'OPINION': 0,
    }
    assert data['gaps']['strength_distribution'] == data['summary']['strength_distribution']


def test_evidence_create_rejects_caller_supplied_validation_state(app, client):
    user_id, headers = _headers(app)

    response = client.post('/api/v1/evidence', headers=headers, json={
        'evidence_type': 'survey',
        'strength': 'BELIEF',
        'description': 'Unverified claim',
        'externally_validated': 'false',
    })

    assert response.status_code == 400
    assert 'cannot be pre-validated' in response.get_json()['error']
    with app.app_context():
        assert EvidenceLedgerEntry.query.filter_by(user_id=user_id).count() == 0


def test_evidence_validation_requires_owner_and_validator_identity(app, client):
    owner_id, owner_headers = _headers(app)
    with app.app_context():
        other = User(
            username='ledger-validator-other',
            email='ledger-validator-other@example.com',
            password_hash='hashed',
        )
        db.session.add(other)
        db.session.flush()
        db.session.add(UserSession(
            user_id=other.id,
            session_token='ledger-validator-other-token',
            expires_at=datetime.utcnow() + timedelta(hours=1),
        ))
        entry = EvidenceLedgerEntry(
            user_id=owner_id,
            evidence_type='survey',
            strength='DIRECT',
            description='Owner-only evidence',
        )
        db.session.add(entry)
        db.session.commit()
        entry_id = entry.id

    other_headers = {'Authorization': 'Bearer ledger-validator-other-token'}
    assert client.post(
        f'/api/v1/evidence/{entry_id}/validate',
        headers=other_headers,
        json={'validated_by': 'Wrong owner'},
    ).status_code == 404
    assert client.post(
        f'/api/v1/evidence/{entry_id}/validate',
        headers=owner_headers,
        json={'validated_by': '   '},
    ).status_code == 400

    response = client.post(
        f'/api/v1/evidence/{entry_id}/validate',
        headers=owner_headers,
        json={'validated_by': 'Independent reviewer'},
    )
    assert response.status_code == 200
    assert response.get_json()['entry']['externally_validated'] is True
    assert response.get_json()['entry']['validated_by'] == 'Independent reviewer'


def test_evidence_list_derives_rows_summary_and_gaps_from_one_owner_snapshot(app, client):
    user_id, headers = _headers(app)
    with app.app_context():
        db.session.add(EvidenceLedgerEntry(
            user_id=user_id,
            evidence_type='customer_interview',
            strength='DIRECT',
            description='Single snapshot evidence',
        ))
        db.session.commit()
        engine = db.engine
        evidence_selects = []

        def track_evidence_select(_connection, _cursor, statement, _parameters, _context, _many):
            normalized = statement.casefold()
            if normalized.lstrip().startswith('select') and 'evidence_ledger_entry' in normalized:
                evidence_selects.append(statement)

        event.listen(engine, 'before_cursor_execute', track_evidence_select)
        try:
            response = client.get('/api/v1/evidence', headers=headers)
        finally:
            event.remove(engine, 'before_cursor_execute', track_evidence_select)

    assert response.status_code == 200
    data = response.get_json()
    assert len(evidence_selects) == 1
    assert data['entries'][0]['description'] == 'Single snapshot evidence'
    assert data['summary']['total'] == 1
    assert data['summary']['direct_count'] == 1
    assert data['gaps']['strength_distribution'] == data['summary']['strength_distribution']
