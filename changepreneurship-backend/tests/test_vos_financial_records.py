from datetime import datetime, timedelta

import pytest

from src.models.assessment import User, UserSession, db
from src.models.vos_records import FinancialRecord
from src.models.venture_record import VentureRecord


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


def _financial_payload(**overrides):
    return {
        'record_kind': 'COST',
        'record_basis': 'ACTUAL',
        'amount': '145.25',
        'currency': 'eur',
        'period_start': '2026-09-01',
        'period_end': '2026-09-30',
        'source_label': 'Founder-provided September expense report',
        **overrides,
    }


def test_financial_records_are_source_labelled_owner_scoped_and_summarized(app, client):
    owner_id, owner_headers = _user(app, 'financial-record-owner')
    _, other_headers = _user(app, 'financial-record-other')

    actual = client.post(
        '/api/v1/vos/financial-records',
        headers=owner_headers,
        json=_financial_payload(),
    )
    assert actual.status_code == 201
    actual_record = actual.json['financial_record']
    assert actual_record['currency'] == 'EUR'
    assert actual_record['record_basis'] == 'ACTUAL'
    assert actual_record['source_label'] == 'Founder-provided September expense report'

    forecast = client.post(
        '/api/v1/vos/financial-records',
        headers=owner_headers,
        json=_financial_payload(
            record_kind='REVENUE',
            record_basis='FORECAST',
            amount='900.00',
            source_label='Phase 4 forecast',
            source_version='phase4-v3',
        ),
    )
    assert forecast.status_code == 201

    runway = client.post(
        '/api/v1/vos/financial-records',
        headers=owner_headers,
        json=_financial_payload(
            record_kind='RUNWAY',
            record_basis='FORECAST',
            amount='4.5',
            currency=None,
            unit='MONTHS',
            period_start='2026-10-01',
            period_end=None,
            source_label='Founder estimate',
        ),
    )
    assert runway.status_code == 201
    assert runway.json['financial_record']['unit'] == 'MONTHS'

    owner_list = client.get('/api/v1/vos/financial-records', headers=owner_headers)
    other_list = client.get('/api/v1/vos/financial-records', headers=other_headers)
    assert owner_list.status_code == 200
    assert owner_list.json['count'] == 3
    assert other_list.status_code == 200
    assert other_list.json['count'] == 0

    summary = client.get('/api/v1/vos/summary', headers=owner_headers)
    assert summary.status_code == 200
    assert 'financial_records' in summary.json['vos']['implemented_record_types']
    assert summary.json['vos']['financial_records']['total'] == 3
    assert summary.json['vos']['financial_records']['by_basis'] == {
        'ACTUAL': 1,
        'FORECAST': 2,
    }
    operational = next(
        item for item in summary.json['vos']['record_operational_status']
        if item['record_type'] == 'financial_records'
    )
    assert operational['model_exists'] is True
    assert operational['read_endpoint_exists'] is True
    assert operational['write_path_exists'] is True

    with app.app_context():
        assert FinancialRecord.query.filter_by(user_id=owner_id).count() == 3


def test_financial_records_can_be_scoped_to_any_owned_venture(app, client):
    owner_id, owner_headers = _user(app, 'financial-record-venture-scope')
    other_id, other_headers = _user(app, 'financial-record-venture-other')
    with app.app_context():
        first = VentureRecord(user_id=owner_id, version=1, is_active=False)
        second = VentureRecord(user_id=owner_id, version=2, is_active=True)
        foreign = VentureRecord(user_id=other_id, version=1, is_active=True)
        db.session.add_all([first, second, foreign])
        db.session.commit()
        first_id, second_id, foreign_id = first.id, second.id, foreign.id

    for venture_id, source in ((first_id, 'Archived venture ledger'), (second_id, 'Current venture ledger')):
        response = client.post(
            '/api/v1/vos/financial-records',
            headers=owner_headers,
            json=_financial_payload(venture_id=venture_id, source_label=source),
        )
        assert response.status_code == 201
        assert response.json['financial_record']['venture_id'] == venture_id

    all_records = client.get('/api/v1/vos/financial-records', headers=owner_headers)
    first_records = client.get(
        f'/api/v1/vos/financial-records?venture_id={first_id}', headers=owner_headers
    )
    unassigned_records = client.get(
        '/api/v1/vos/financial-records?venture_id=unassigned', headers=owner_headers
    )
    assert all_records.json['count'] == 2
    assert first_records.json['count'] == 1
    assert first_records.json['financial_records'][0]['venture_id'] == first_id
    assert unassigned_records.json['count'] == 0
    assert client.get(
        f'/api/v1/vos/financial-records?venture_id={foreign_id}', headers=owner_headers
    ).status_code == 404
    assert client.post(
        '/api/v1/vos/financial-records',
        headers=owner_headers,
        json=_financial_payload(venture_id=foreign_id),
    ).status_code == 404
    assert client.post(
        '/api/v1/vos/financial-records',
        headers=owner_headers,
        json=_financial_payload(venture_id=True),
    ).status_code == 400
    assert client.get('/api/v1/vos/financial-records', headers=other_headers).json['count'] == 0


def test_financial_corrections_append_a_successor_without_mutating_source(app, client):
    _, headers = _user(app, 'financial-record-corrections')
    original = client.post(
        '/api/v1/vos/financial-records',
        headers=headers,
        json=_financial_payload(),
    )
    assert original.status_code == 201
    original_record = original.json['financial_record']

    correction = client.post(
        '/api/v1/vos/financial-records',
        headers=headers,
        json=_financial_payload(
            amount='154.25',
            source_label='Corrected expense report',
            supersedes_record_id=original_record['id'],
        ),
    )
    assert correction.status_code == 201
    assert correction.json['financial_record']['supersedes_record_id'] == original_record['id']

    duplicate_correction = client.post(
        '/api/v1/vos/financial-records',
        headers=headers,
        json=_financial_payload(
            amount='160.00',
            source_label='Second correction',
            supersedes_record_id=original_record['id'],
        ),
    )
    assert duplicate_correction.status_code == 409

    records = client.get('/api/v1/vos/financial-records', headers=headers).json['financial_records']
    assert [item['amount'] for item in records] == ['154.25', '145.25']


def test_financial_record_orm_mutations_are_rejected(app, client):
    _, headers = _user(app, 'financial-record-immutable')
    created = client.post(
        '/api/v1/vos/financial-records',
        headers=headers,
        json=_financial_payload(),
    )
    assert created.status_code == 201

    with app.app_context():
        record = db.session.get(FinancialRecord, created.json['financial_record']['id'])
        record.amount = 999
        with pytest.raises(RuntimeError, match='append-only'):
            db.session.commit()
        db.session.rollback()

        record = db.session.get(FinancialRecord, created.json['financial_record']['id'])
        db.session.delete(record)
        with pytest.raises(RuntimeError, match='account erasure'):
            db.session.flush()
        db.session.rollback()

        persisted = db.session.get(FinancialRecord, created.json['financial_record']['id'])
        assert str(persisted.amount) == '145.25'


def test_financial_record_foreign_keys_preserve_immutable_provenance():
    foreign_keys = {
        foreign_key.parent.name: foreign_key
        for foreign_key in FinancialRecord.__table__.foreign_keys
    }

    assert foreign_keys['venture_id'].ondelete == 'RESTRICT'
    assert foreign_keys['source_evidence_id'].ondelete == 'RESTRICT'
    # Account erasure is the only permitted deletion path. If a record is
    # deleted in that transaction, its correction chain must be erased too;
    # ordinary deletion still fails the database append-only guard.
    assert foreign_keys['supersedes_record_id'].ondelete == 'CASCADE'


def test_financial_record_rejects_ambiguous_or_malformed_money_and_periods(app, client):
    _, headers = _user(app, 'financial-record-validation')
    invalid_payloads = [
        _financial_payload(amount='-1'),
        _financial_payload(amount='1.001'),
        _financial_payload(record_basis='UNVERIFIED'),
        _financial_payload(verified=True),
        _financial_payload(currency='EURO'),
        _financial_payload(period_start='2026-10-01', period_end='2026-09-01'),
        _financial_payload(period_start=None),
        _financial_payload(record_kind='RUNWAY', unit='YEARS'),
        _financial_payload(source_label=''),
    ]
    for payload in invalid_payloads:
        response = client.post('/api/v1/vos/financial-records', headers=headers, json=payload)
        assert response.status_code == 400, (payload, response.json)

    with app.app_context():
        assert FinancialRecord.query.count() == 0


def test_financial_record_rejects_unknown_fields_instead_of_silently_dropping_them(app, client):
    _, headers = _user(app, 'financial-record-unknown-field')
    response = client.post(
        '/api/v1/vos/financial-records',
        headers=headers,
        json=_financial_payload(verified=True),
    )

    assert response.status_code == 400
    assert response.json['unsupported_fields'] == ['verified']
    with app.app_context():
        assert FinancialRecord.query.count() == 0


def test_financial_correction_cannot_cross_owner_boundary(app, client):
    _, owner_headers = _user(app, 'financial-record-owner-a')
    _, other_headers = _user(app, 'financial-record-owner-b')
    original = client.post(
        '/api/v1/vos/financial-records',
        headers=owner_headers,
        json=_financial_payload(),
    ).json['financial_record']

    response = client.post(
        '/api/v1/vos/financial-records',
        headers=other_headers,
        json=_financial_payload(supersedes_record_id=original['id']),
    )
    assert response.status_code == 404
    with app.app_context():
        assert FinancialRecord.query.count() == 1


@pytest.mark.parametrize('record_basis', ['ACTUAL', 'OBSERVED', 'FORECAST', 'BUDGET', 'TARGET'])
def test_runway_is_explicitly_recorded_in_months(app, client, record_basis):
    _, headers = _user(app, f'financial-runway-{record_basis.lower()}')
    response = client.post(
        '/api/v1/vos/financial-records',
        headers=headers,
        json=_financial_payload(
            record_kind='RUNWAY',
            record_basis=record_basis,
            amount='6',
            currency=None,
            unit='MONTHS',
            period_start='2026-10-01',
            period_end=None,
            source_label='Founder runway estimate',
        ),
    )
    assert response.status_code == 201
    assert response.json['financial_record']['unit'] == 'MONTHS'
