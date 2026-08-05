from datetime import datetime, timedelta

import pytest
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError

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
    assert data['summary']['fresh_count'] == 2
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
    assert 'cannot be self-validated' in response.get_json()['error']
    with app.app_context():
        assert EvidenceLedgerEntry.query.filter_by(user_id=user_id).count() == 0


@pytest.mark.parametrize('collected_at', [
    (datetime.utcnow().date() + timedelta(days=1)).isoformat(),
    '9999-12-31',
])
def test_evidence_create_rejects_future_or_overflowing_collected_at(
    app,
    client,
    collected_at,
):
    user_id, headers = _headers(app)

    response = client.post('/api/v1/evidence', headers=headers, json={
        'evidence_type': 'customer_interview',
        'strength': 'DIRECT',
        'description': 'A signal dated beyond the accepted range',
        'collected_at': collected_at,
    })

    assert response.status_code == 400
    assert 'collected_at' in response.get_json()['error']
    with app.app_context():
        assert EvidenceLedgerEntry.query.filter_by(user_id=user_id).count() == 0


def test_stale_direct_evidence_does_not_project_phase4_unlock(app, client):
    _user_id, headers = _headers(app)
    collected_at = (
        datetime.utcnow().date() - timedelta(days=181)
    ).isoformat()

    response = client.post('/api/v1/evidence', headers=headers, json={
        'evidence_type': 'customer_interview',
        'strength': 'DIRECT',
        'description': 'An old customer interview',
        'collected_at': collected_at,
    })

    assert response.status_code == 201
    data = response.get_json()
    assert data['entry']['is_stale'] is True
    assert data['changes_decision']['would_change'] is False
    assert data['changes_decision']['projected_decision'] == 'NO_CHANGE'
    assert 'unlock' not in data['changes_decision']['reason'].casefold()


def test_only_the_first_fresh_direct_evidence_projects_phase4_unlock(app, client):
    _user_id, headers = _headers(app)
    payload = {
        'evidence_type': 'customer_interview',
        'strength': 'DIRECT',
        'description': 'A current customer interview',
    }

    first = client.post('/api/v1/evidence', headers=headers, json=payload)
    second = client.post('/api/v1/evidence', headers=headers, json={
        **payload,
        'description': 'A second current customer interview',
    })

    assert first.status_code == 201
    assert first.get_json()['changes_decision'] == {
        'would_change': True,
        'current_decision': 'MISSING_DIRECT_EVIDENCE',
        'projected_decision': 'UNLOCK_PHASE_4',
        'reason': (
            'This DIRECT evidence is the first direct customer signal. '
            'Phase 4 (Business Pillars) will unlock.'
        ),
    }
    assert second.status_code == 201
    assert second.get_json()['changes_decision']['would_change'] is False
    assert second.get_json()['changes_decision']['projected_decision'] == 'NO_CHANGE'


def test_evidence_table_rejects_self_asserted_validation_state(app):
    user_id, _headers_value = _headers(app)
    with app.app_context(), pytest.raises(IntegrityError):
        db.session.add(EvidenceLedgerEntry(
            user_id=user_id,
            evidence_type='mentor_feedback',
            strength='BELIEF',
            description='Founder-entered validation claim',
            externally_validated=True,
            validated_by='Claimed reviewer',
        ))
        db.session.commit()


def test_evidence_has_no_founder_validation_endpoint(app, client):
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
    other_response = client.post(
        f'/api/v1/evidence/{entry_id}/validate',
        headers=other_headers,
        json={'validated_by': 'Wrong owner'},
    )
    owner_response = client.post(
        f'/api/v1/evidence/{entry_id}/validate',
        headers=owner_headers,
        json={'validated_by': 'Independent reviewer'},
    )

    assert other_response.status_code == 405
    assert owner_response.status_code == 405
    with app.app_context():
        stored = db.session.get(EvidenceLedgerEntry, entry_id)
        assert stored.externally_validated is False
        assert stored.validated_by is None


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
