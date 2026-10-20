from types import SimpleNamespace

import pytest

from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord
from src.data.venture_knowledge_catalog import VentureKnowledgeCatalog


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def read(client, prefix='/api/v1'):
    data = client.get(prefix + '/venture-builder/components').get_json()
    assert 'components' in data, data
    return next(row for row in data['components'] if row['id'] == 'venture_identity')


def write(client, mode, body, prefix='/api/v1'):
    route = prefix + '/venture-builder/components/venture_identity'
    return client.post(route + '/compose', json=body) if mode == 'compose' else client.put(route, json=body)


@pytest.mark.parametrize('mode', ['compose', 'update'])
@pytest.mark.parametrize('version', [None, True, False, 0, -1, '1', [], {}, 1.5])
def test_invalid_version_never_mutates_component(client, mode, version):
    before = read(client)
    response = write(client, mode, {'base_version': version, 'inputs': {}, 'current_state': 'Must not save'})
    assert response.status_code == 400
    assert response.get_json()['error_code'] == 'INVALID_COMPONENT_VERSION'
    assert read(client) == before


@pytest.mark.parametrize('mode', ['compose', 'update'])
def test_absent_version_does_not_create_records(client, mode):
    assert VentureComponentRecord.query.count() == 0
    response = write(client, mode, {'inputs': {}, 'current_state': 'Must not save'})
    assert response.status_code == 400
    assert VentureComponentRecord.query.count() == 0


@pytest.mark.parametrize('mode', ['compose', 'update'])
@pytest.mark.parametrize('body', [[], ['text'], True, 'text', 12])
def test_malformed_body_is_a_safe_client_error(client, mode, body):
    assert write(client, mode, body).status_code == 400
    assert VentureComponentRecord.query.count() == 0


@pytest.mark.parametrize('mode', ['compose', 'update'])
@pytest.mark.parametrize('prefix', ['/api/v1'])
def test_stale_write_cannot_undo_newer_coverage_or_evaluate(client, monkeypatch, mode, prefix):
    original = read(client, prefix)
    version = original['state']['version']
    response = client.put(prefix + '/venture-builder/components/venture_identity/coverage', json={
        'base_version': version, 'applicability': 'outsourced',
        'current_state': 'Newer scope', 'accountable_owner': 'New owner',
    })
    assert response.status_code == 200
    before = response.get_json()['record']
    def must_not_evaluate(*_args, **_kwargs):
        raise AssertionError('Stale input reached the evaluator')
    monkeypatch.setattr(VentureKnowledgeCatalog, 'evaluate', must_not_evaluate)
    response = write(client, mode, {'base_version': version, 'current_state': 'Old scope', 'inputs': {'current_state': 'Old scope'}}, prefix)
    assert response.status_code == 409
    assert response.get_json()['error_code'] == 'VENTURE_COMPONENT_CONFLICT'
    db.session.remove()
    assert VentureComponentRecord.query.filter_by(user_id=91, component_id='venture_identity').one().to_dict() == before


@pytest.mark.parametrize('prefix', ['/api/v1'])
def test_fresh_update_and_compose_advance_version_and_replay_conflicts(client, prefix):
    initial = read(client, prefix)['state']['version']
    updated = write(client, 'update', {'base_version': initial, 'current_state': 'Saved scope'}, prefix)
    assert updated.status_code == 200
    version = updated.get_json()['component']['state']['version']
    assert version == initial + 1
    payload = {'base_version': version, 'inputs': {'current_state': 'Saved scope', 'desired_state': 'Test', 'accountable_owner': 'Founder', 'key_assumption': 'Demand'}}
    saved = write(client, 'compose', payload, prefix)
    assert saved.status_code == 200
    assert saved.get_json()['component']['state']['version'] == version + 1
    assert write(client, 'compose', payload, prefix).status_code == 409


@pytest.mark.parametrize('mode', ['compose', 'update'])
def test_foundation_report_prevents_a_later_write_using_the_old_version(client, mode):
    from datetime import datetime, timedelta, timezone
    today = datetime.now(timezone.utc).date()
    version = read(client)['state']['version']
    foundation = client.get('/api/v1/venture-builder/foundations').get_json()['criteria'][0]
    report = {'base_version': foundation['base_version'], 'basis': foundation['basis'], 'claim': {
        'statement': 'A local service excluding regulated work', 'evidence_summary': 'Written scope review',
        'source_reference': 'Scope note', 'observed_on': today.isoformat(),
        'review_on': (today + timedelta(days=30)).isoformat(), 'assessment': 'supporting',
    }}
    assert client.put('/api/v1/venture-builder/foundations/boundary', json=report).status_code == 200
    response = write(client, mode, {'base_version': version, 'current_state': 'Old scope', 'inputs': {}})
    assert response.status_code == 409
    assert client.get('/api/v1/venture-builder/foundations').get_json()['criteria'][0]['claim']['statement'] == report['claim']['statement']


def test_intervening_writer_after_version_check_is_not_silently_rebased(client, monkeypatch):
    from sqlalchemy.orm import Session
    from src.services.venture_architecture_service import VentureArchitectureService
    version = read(client)['state']['version']
    original_ensure = VentureArchitectureService._ensure_records
    intervened = False

    def ensure_after_other_writer(user_id, venture_id):
        nonlocal intervened
        if not intervened:
            intervened = True
            with Session(db.engine) as other:
                record = other.query(VentureComponentRecord).filter_by(user_id=91, component_id='venture_identity').one()
                record.current_state = 'Concurrent saved scope'
                record.version += 1
                other.commit()
        return original_ensure(user_id, venture_id)

    monkeypatch.setattr(VentureArchitectureService, '_ensure_records', ensure_after_other_writer)
    response = write(client, 'update', {'base_version': version, 'current_state': 'Stale scope'})
    assert response.status_code == 409
    db.session.remove()
    assert VentureComponentRecord.query.filter_by(user_id=91, component_id='venture_identity').one().current_state == 'Concurrent saved scope'


@pytest.mark.parametrize('mode', ['compose', 'update'])
def test_concurrent_first_record_cannot_be_overwritten_with_initial_version(client, monkeypatch, mode):
    from sqlalchemy.orm import Session
    from src.services.venture_architecture_service import VentureArchitectureService
    original_ensure = VentureArchitectureService._ensure_records
    intervened = False

    def ensure_after_creation(user_id, venture_id):
        nonlocal intervened
        if not intervened:
            intervened = True
            with Session(db.engine) as other:
                other.add(VentureComponentRecord(user_id=91, component_id='venture_identity',
                    component_name='Venture identity', domain='foundation', version=2,
                    current_state='Concurrently initialized scope'))
                other.commit()
        return original_ensure(user_id, venture_id)

    monkeypatch.setattr(VentureArchitectureService, '_ensure_records', ensure_after_creation)
    response = write(client, mode, {'base_version': 1, 'current_state': 'Stale scope', 'inputs': {'current_state': 'Stale scope'}})
    assert response.status_code == 409
    db.session.remove()
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id='venture_identity').one()
    assert record.current_state == 'Concurrently initialized scope'
    assert record.version == 2
