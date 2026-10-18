from datetime import datetime, timedelta

import pytest

from src.models.assessment import User, UserSession, db
from src.models.vos_records import ContactRecord, OpportunityRecord, OpportunityStageRecord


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


def test_opportunity_create_stage_history_and_summary_are_owner_scoped(app, client):
    user_id, headers = _user(app, 'opportunity-owner')
    other_user_id, other_headers = _user(app, 'opportunity-other')
    with app.app_context():
        own_contact = ContactRecord(user_id=user_id, name='Owner contact')
        other_contact = ContactRecord(user_id=other_user_id, name='Other contact')
        db.session.add_all([own_contact, other_contact])
        db.session.commit()
        own_contact_id, other_contact_id = own_contact.id, other_contact.id

    response = client.post('/api/v1/vos/opportunities', headers=headers, json={
        'opportunity_type': 'grant',
        'title': 'Regional innovation grant',
        'description': 'Potential funding round',
        'contact_record_id': own_contact_id,
        'estimated_value': '12500.50',
        'currency': 'eur',
        'expected_decision_at': '2026-12-01',
    })
    assert response.status_code == 201
    opportunity = response.json['opportunity']
    assert opportunity['opportunity_type'] == 'GRANT'
    assert opportunity['stage'] == 'DISCOVERED'
    assert opportunity['estimated_value'] == '12500.50'
    assert opportunity['currency'] == 'EUR'
    assert opportunity['contact_record_id'] == own_contact_id

    opportunity_id = opportunity['id']
    moved = client.patch(
        f'/api/v1/vos/opportunities/{opportunity_id}/stage',
        headers=headers,
        json={'stage': 'QUALIFIED', 'change_reason': 'Eligibility confirmed'},
    )
    assert moved.status_code == 200
    assert moved.json['opportunity']['stage'] == 'QUALIFIED'

    duplicate = client.patch(
        f'/api/v1/vos/opportunities/{opportunity_id}/stage',
        headers=headers,
        json={'stage': 'qualified'},
    )
    assert duplicate.status_code == 200
    assert duplicate.json['unchanged'] is True

    history = client.get(
        f'/api/v1/vos/opportunities/{opportunity_id}/history',
        headers=headers,
    )
    assert history.status_code == 200
    assert [(event['from_stage'], event['to_stage']) for event in history.json['history']] == [
        (None, 'DISCOVERED'), ('DISCOVERED', 'QUALIFIED'),
    ]
    assert history.json['history'][1]['change_reason'] == 'Eligibility confirmed'

    listed = client.get('/api/v1/vos/opportunities', headers=other_headers)
    assert listed.status_code == 200
    assert listed.json['count'] == 0
    summary = client.get('/api/v1/vos/summary', headers=headers)
    assert summary.status_code == 200
    assert summary.json['vos']['opportunities']['by_stage']['QUALIFIED'] == 1
    assert 'opportunities' in summary.json['vos']['implemented_record_types']
    operational = next(
        item for item in summary.json['vos']['record_operational_status']
        if item['record_type'] == 'opportunities'
    )
    assert operational['model_exists'] is True
    assert operational['read_endpoint_exists'] is True
    assert operational['write_path_exists'] is True

    assert client.patch(
        f'/api/v1/vos/opportunities/{opportunity_id}/stage',
        headers=other_headers,
        json={'stage': 'WON'},
    ).status_code == 404
    assert client.get(
        f'/api/v1/vos/opportunities/{opportunity_id}/history',
        headers=other_headers,
    ).status_code == 404

    with app.app_context():
        assert OpportunityStageRecord.query.filter_by(user_id=user_id, opportunity_id=opportunity_id).count() == 2
        assert OpportunityRecord.query.filter_by(user_id=other_user_id).count() == 0
        assert ContactRecord.query.filter_by(id=other_contact_id).one().user_id == other_user_id


def test_opportunity_rejects_contact_owned_by_another_user(app, client):
    user_id, headers = _user(app, 'opportunity-contact-owner')
    other_user_id, _ = _user(app, 'opportunity-contact-other')
    with app.app_context():
        contact = ContactRecord(user_id=other_user_id, name='Private contact')
        db.session.add(contact)
        db.session.commit()
        contact_id = contact.id

    response = client.post('/api/v1/vos/opportunities', headers=headers, json={
        'opportunity_type': 'CUSTOMER',
        'title': 'Potential buyer',
        'contact_record_id': contact_id,
    })
    assert response.status_code == 404
    with app.app_context():
        assert OpportunityRecord.query.filter_by(user_id=user_id).count() == 0


@pytest.mark.parametrize(
    'payload',
    [
        [],
        {'opportunity_type': 'UNKNOWN', 'title': 'Title'},
        {'opportunity_type': 'PILOT', 'title': 'Title', 'stage': 'UNKNOWN'},
        {'opportunity_type': 'PILOT', 'title': 'Title', 'estimated_value': True, 'currency': 'EUR'},
        {'opportunity_type': 'PILOT', 'title': 'Title', 'estimated_value': '1.234', 'currency': 'EUR'},
        {'opportunity_type': 'PILOT', 'title': 'Title', 'estimated_value': '10', 'currency': '€UR'},
        {'opportunity_type': 'PILOT', 'title': 'Title', 'currency': 'EUR'},
        {'opportunity_type': 'PILOT', 'title': 'Title', 'expected_decision_at': 'not-a-date'},
    ],
)
def test_opportunity_create_rejects_invalid_contract_without_persisting(app, client, payload):
    user_id, headers = _user(app, f'opportunity-invalid-{len(str(payload))}')
    response = client.post('/api/v1/vos/opportunities', headers=headers, json=payload)
    assert response.status_code == 400
    with app.app_context():
        assert OpportunityRecord.query.filter_by(user_id=user_id).count() == 0


def test_opportunity_stage_rejects_invalid_contract_without_mutation(app, client):
    user_id, headers = _user(app, 'opportunity-invalid-stage')
    created = client.post('/api/v1/vos/opportunities', headers=headers, json={
        'opportunity_type': 'PILOT',
        'title': 'Pilot opportunity',
    })
    opportunity_id = created.json['opportunity']['id']

    response = client.patch(
        f'/api/v1/vos/opportunities/{opportunity_id}/stage',
        headers=headers,
        json={'stage': 'WON', 'change_reason': {'not': 'text'}},
    )
    assert response.status_code == 400
    with app.app_context():
        record = OpportunityRecord.query.filter_by(id=opportunity_id, user_id=user_id).one()
        assert record.stage == 'DISCOVERED'
        assert OpportunityStageRecord.query.filter_by(opportunity_id=opportunity_id).count() == 1
