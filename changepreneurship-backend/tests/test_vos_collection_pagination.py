from datetime import datetime, timedelta

import pytest

from src.models.assessment import User, UserSession, db
from src.models.vos_records import (
    ApprovalRecord,
    AssumptionRecord,
    ContactRecord,
    DecisionRecord,
    DocumentRecord,
    IntegrationRecord,
    MetricRecord,
    OutreachRecord,
    RelationshipRecord,
    RiskRecord,
    TaskRecord,
    VersionRecord,
)


COLLECTIONS = [
    (ContactRecord, 'contacts', '/api/v1/vos/contacts'),
    (OutreachRecord, 'outreach', '/api/v1/vos/outreach'),
    (RiskRecord, 'risks', '/api/v1/vos/risks'),
    (DecisionRecord, 'decisions', '/api/v1/vos/decisions'),
    (RelationshipRecord, 'relationships', '/api/v1/vos/relationships'),
    (TaskRecord, 'tasks', '/api/v1/vos/tasks'),
    (DocumentRecord, 'documents', '/api/v1/vos/documents'),
    (MetricRecord, 'metrics', '/api/v1/vos/metrics'),
    (IntegrationRecord, 'integrations', '/api/v1/vos/integrations'),
    (ApprovalRecord, 'approvals', '/api/v1/vos/approvals'),
    (VersionRecord, 'versions', '/api/v1/vos/versions'),
]


def _headers(app, suffix):
    with app.app_context():
        user = User(
            username=f'vos-{suffix}',
            email=f'vos-{suffix}@example.com',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        token = f'vos-{suffix}-token'
        db.session.add(UserSession(
            user_id=user.id,
            session_token=token,
            expires_at=datetime.utcnow() + timedelta(hours=1),
        ))
        db.session.commit()
        return user.id, {'Authorization': f'Bearer {token}'}


def _record(model, user_id, index, timestamp):
    values = {'user_id': user_id}
    if model is ContactRecord:
        values['name'] = f'Contact {index}'
    elif model is RiskRecord:
        values.update(risk_text=f'Risk {index}', severity=3)
    elif model is DecisionRecord:
        values['decision_text'] = f'Decision {index}'
    elif model is TaskRecord:
        values.update(title=f'Task {index}', priority=3)
    elif model is DocumentRecord:
        values['title'] = f'Document {index}'
    elif model is MetricRecord:
        values.update(
            metric_type='TEST_METRIC',
            metric_value=float(index),
            recorded_at=timestamp,
        )
    elif model is IntegrationRecord:
        values['platform'] = f'PLATFORM_{index}'
    elif model is VersionRecord:
        values.update(source_version=f'version-{index}', created_at=timestamp)

    if model not in {MetricRecord, VersionRecord}:
        values['updated_at'] = timestamp
    return model(**values)


@pytest.mark.parametrize(
    'model,collection_key,endpoint',
    COLLECTIONS,
    ids=[key for _, key, _ in COLLECTIONS],
)
def test_vos_collection_first_and_final_pages_are_bounded_sorted_and_owner_scoped(
    app,
    client,
    model,
    collection_key,
    endpoint,
):
    user_id, headers = _headers(app, collection_key)
    timestamp = datetime(2026, 3, 1)

    with app.app_context():
        other = User(
            username=f'vos-{collection_key}-other',
            email=f'vos-{collection_key}-other@example.com',
            password_hash='hashed',
        )
        db.session.add(other)
        db.session.flush()
        records = [_record(model, user_id, index, timestamp) for index in range(101)]
        db.session.add_all(records)
        db.session.flush()
        expected_ids = sorted((record.id for record in records), reverse=True)
        db.session.add(_record(model, other.id, 999, timestamp))
        db.session.commit()

    first = client.get(
        f'{endpoint}?page=1&per_page=100',
        headers=headers,
    )
    final = client.get(
        f'{endpoint}?page=2&per_page=100',
        headers=headers,
    )

    assert first.status_code == final.status_code == 200
    assert [item['id'] for item in first.json[collection_key]] == expected_ids[:100]
    assert [item['id'] for item in final.json[collection_key]] == expected_ids[100:]
    assert all(item['user_id'] == user_id for item in first.json[collection_key])
    assert first.json['count'] == final.json['count'] == 101
    assert first.json['page'] == 1
    assert first.json['per_page'] == 100
    assert first.json['pages'] == 2
    assert first.json['has_next'] is True
    assert first.json['has_previous'] is False
    assert final.json['page'] == 2
    assert final.json['has_next'] is False
    assert final.json['has_previous'] is True


def test_vos_collection_invalid_bounds_fall_back_or_clamp(app, client):
    user_id, headers = _headers(app, 'invalid-bounds')
    with app.app_context():
        db.session.add_all([
            ContactRecord(user_id=user_id, name='First'),
            ContactRecord(user_id=user_id, name='Second'),
        ])
        db.session.commit()

    invalid = client.get(
        '/api/v1/vos/contacts?page=invalid&per_page=invalid',
        headers=headers,
    )
    lower_bound = client.get(
        '/api/v1/vos/contacts?page=-2&per_page=0',
        headers=headers,
    )
    upper_bound = client.get(
        '/api/v1/vos/contacts?page=99&per_page=1000',
        headers=headers,
    )

    assert invalid.status_code == lower_bound.status_code == upper_bound.status_code == 200
    assert invalid.json['page'] == 1
    assert invalid.json['per_page'] == 20
    assert lower_bound.json['page'] == 1
    assert lower_bound.json['per_page'] == 1
    assert upper_bound.json['page'] == 1
    assert upper_bound.json['per_page'] == 100
    assert upper_bound.json['count'] == 2


@pytest.mark.parametrize(
    'severity',
    (None, True, 1.5, '3.5', {'value': 3}),
    ids=('null', 'boolean', 'float', 'numeric-string', 'object'),
)
def test_create_risk_rejects_malformed_severity_without_persisting(
    app,
    client,
    severity,
):
    user_id, headers = _headers(app, f'invalid-severity-{type(severity).__name__}')

    response = client.post(
        '/api/v1/vos/risks',
        headers=headers,
        json={'risk_text': 'Must not be persisted', 'severity': severity},
    )

    assert response.status_code == 400
    assert response.json == {
        'error': 'severity must be 1–5',
        'success': False,
    }
    with app.app_context():
        assert RiskRecord.query.filter_by(user_id=user_id).count() == 0


def test_assumption_filters_and_sort_are_applied_before_pagination(app, client):
    user_id, headers = _headers(app, 'assumption-filters')
    base = datetime(2026, 4, 1)
    with app.app_context():
        other = User(
            username='vos-assumption-filter-other',
            email='vos-assumption-filter-other@example.com',
            password_hash='hashed',
        )
        db.session.add(other)
        db.session.flush()
        db.session.add_all([
            AssumptionRecord(
                user_id=user_id,
                assumption_text=f'Customer signal {index}',
                assumption_type='AI_RESEARCH',
                provenance='AI_PROVIDER',
                status='TESTED',
                updated_at=base + timedelta(days=index),
            )
            for index in range(3)
        ])
        db.session.add_all([
            AssumptionRecord(
                user_id=user_id,
                assumption_text='Customer signal with wrong status',
                assumption_type='AI_RESEARCH',
                provenance='AI_PROVIDER',
                status='UNTESTED',
                updated_at=base,
            ),
            AssumptionRecord(
                user_id=other.id,
                assumption_text='Customer signal owned by someone else',
                assumption_type='AI_RESEARCH',
                provenance='AI_PROVIDER',
                status='TESTED',
                updated_at=base,
            ),
        ])
        db.session.commit()

    response = client.get(
        '/api/v1/vos/assumptions'
        '?search=customer&type=AI_RESEARCH&status=TESTED&sort=oldest&page=2&per_page=2',
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json['count'] == 3
    assert response.json['tested_count'] == 3
    assert response.json['ai_count'] == 3
    assert response.json['pages'] == 2
    assert response.json['page'] == 2
    assert response.json['sort'] == 'oldest'
    assert [item['assumption_text'] for item in response.json['assumptions']] == [
        'Customer signal 2',
    ]
