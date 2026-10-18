from datetime import datetime, timedelta

import pytest

from src.models.assessment import User, UserSession, db
from src.models.venture_record import VentureRecord
from src.models.vos_records import IdeaRecord
from src.services.idea_record_service import append_idea_snapshot


def _user(app, name):
    with app.app_context():
        user = User(username=name, email=f'{name}@example.test', password_hash='hashed')
        db.session.add(user)
        db.session.flush()
        token = f'{name}-session-token'
        db.session.add(UserSession(
            user_id=user.id,
            session_token=token,
            expires_at=datetime.utcnow() + timedelta(hours=1),
        ))
        db.session.commit()
        return user.id, {'Authorization': f'Bearer {token}'}


def test_idea_snapshots_are_append_only_deduplicated_and_owner_scoped(app, client):
    owner_id, owner_headers = _user(app, 'idea-record-owner')
    other_id, other_headers = _user(app, 'idea-record-other')
    with app.app_context():
        venture = VentureRecord(
            user_id=owner_id,
            version=1,
            is_active=True,
            idea_raw='Help independent cafés manage food waste',
            problem_statement='Cafés cannot predict daily surplus.',
        )
        foreign_venture = VentureRecord(
            user_id=other_id,
            version=1,
            is_active=True,
            idea_raw='Foreign founder idea',
        )
        db.session.add_all([venture, foreign_venture])
        db.session.flush()
        venture_id = venture.id
        foreign_venture_id = foreign_venture.id

        first, created = append_idea_snapshot(venture, 'NEW_VENTURE')
        assert created is True
        assert first.version == 1
        first_id = first.id
        duplicate, created = append_idea_snapshot(venture, 'PHASE2_ASSESSMENT')
        assert created is False
        assert duplicate.id == first.id

        venture.problem_statement = 'Small cafés struggle to forecast surplus.'
        second, created = append_idea_snapshot(venture, 'FOUNDER_EDIT')
        assert created is True
        second_id = second.id
        db.session.commit()

    owner_list = client.get('/api/v1/vos/idea-records', headers=owner_headers)
    other_list = client.get('/api/v1/vos/idea-records', headers=other_headers)
    assert owner_list.status_code == 200
    assert owner_list.json['count'] == 2
    assert [row['version'] for row in owner_list.json['idea_records']] == [2, 1]
    assert {row['source_label'] for row in owner_list.json['idea_records']} == {
        'NEW_VENTURE', 'FOUNDER_EDIT',
    }
    assert all(row['user_id'] == owner_id for row in owner_list.json['idea_records'])
    assert other_list.status_code == 200
    assert other_list.json['count'] == 0

    scoped = client.get(
        f'/api/v1/vos/idea-records?venture_id={venture_id}',
        headers=owner_headers,
    )
    assert scoped.status_code == 200
    assert scoped.json['count'] == 2
    assert client.get(
        f'/api/v1/vos/idea-records?venture_id={foreign_venture_id}',
        headers=owner_headers,
    ).status_code == 404
    assert client.get(
        '/api/v1/vos/idea-records?venture_id=0',
        headers=owner_headers,
    ).status_code == 400

    summary = client.get('/api/v1/vos/summary', headers=owner_headers)
    assert 'idea_records' in summary.json['vos']['implemented_record_types']
    assert summary.json['vos']['idea_records']['total'] == 2
    operational = next(
        row for row in summary.json['vos']['record_operational_status']
        if row['record_type'] == 'idea_records'
    )
    assert operational['model_exists'] is True
    assert operational['read_endpoint_exists'] is True
    assert operational['write_path_exists'] is True

    with app.app_context():
        record = db.session.get(IdeaRecord, second_id)
        record.snapshot = {'idea_raw': 'tampered'}
        with pytest.raises(RuntimeError, match='append-only'):
            db.session.commit()
        db.session.rollback()

        record = db.session.get(IdeaRecord, first_id)
        db.session.delete(record)
        with pytest.raises(RuntimeError, match='account erasure'):
            db.session.flush()
        db.session.rollback()

        assert IdeaRecord.query.filter_by(user_id=owner_id).count() == 2


def test_idea_snapshot_rejects_unknown_sources_and_empty_projection(app):
    user_id, _headers = _user(app, 'idea-record-empty')
    with app.app_context():
        venture = VentureRecord(user_id=user_id, version=1, is_active=True)
        db.session.add(venture)
        db.session.flush()
        assert append_idea_snapshot(venture, 'NEW_VENTURE') == (None, False)
        with pytest.raises(ValueError, match='Unsupported'):
            append_idea_snapshot(venture, 'USER_SUPPLIED')


def test_idea_records_route_requires_authentication(client):
    response = client.get('/api/v1/vos/idea-records')
    assert response.status_code == 401
