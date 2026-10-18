"""Read-only, bounded founder history: snapshots, never a restoration API."""
from types import SimpleNamespace

import pytest
from sqlalchemy import event

from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord
from src.models.venture import Venture
from src.services.venture_architecture_service import VentureArchitectureService


BASE = '/api/v1/venture-builder/components/venture_identity'


@pytest.fixture(autouse=True)
def owner(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token',
                        lambda: (SimpleNamespace(id=91), None, None, 200))


def record(user_id=91, venture_id=None, history=None, version=3):
    row = VentureComponentRecord(user_id=user_id, venture_id=venture_id,
        component_id='venture_identity', component_name='Venture identity',
        domain='foundation', version=version)
    row.set_section('version_history', history if history is not None else [])
    db.session.add(row)
    db.session.commit()
    return row


def entry(version=2, **kwargs):
    return {'version': version, 'event': 'component_record_updated',
            'at': '2026-09-20T10:00:00',
            'snapshot': {'component_id': 'venture_identity', 'version': version,
                         'current_state': 'Earlier scope'}, **kwargs}


def privacy(response):
    assert 'no-store' in response.headers['Cache-Control']
    assert 'private' in response.headers['Cache-Control']
    assert response.headers['Referrer-Policy'] == 'no-referrer'


def test_empty_history_does_not_initialize_or_write(client):
    statements = []
    def capture(_conn, _cursor, statement, *_args):
        statements.append(statement)
    event.listen(db.engine, 'before_cursor_execute', capture)
    try:
        response = client.get(BASE + '/history')
    finally:
        event.remove(db.engine, 'before_cursor_execute', capture)
    assert response.status_code == 200
    assert response.get_json() == {'component_id': 'venture_identity', 'current_version': 1,
        'entries': [], 'history_limit': 30, 'omitted_entries': 0, 'has_earlier_gap': False}
    assert VentureComponentRecord.query.count() == 0
    assert not any(s.lstrip().upper().startswith(('INSERT', 'UPDATE', 'DELETE')) for s in statements)
    privacy(response)


def test_history_roundtrip_two_writes_utc_and_no_mutation(client):
    for version, text in ((1, 'First'), (2, 'Second')):
        response = client.put(BASE, json={'base_version': version, 'current_state': text})
        assert response.status_code == 200
    row = VentureComponentRecord.query.filter_by(user_id=91, component_id='venture_identity').one()
    before = (row.version_history_json, row.version, row.updated_at)
    response = client.get(BASE + '/history')
    assert response.status_code == 200
    data = response.get_json()
    assert [e['version'] for e in data['entries']] == [3, 2]
    assert [e['snapshot']['current_state'] for e in data['entries']] == ['Second', 'First']
    assert all(e['at'].endswith('+00:00') for e in data['entries'])
    assert not data['has_earlier_gap']
    db.session.refresh(row)
    assert before == (row.version_history_json, row.version, row.updated_at)
    privacy(response)


def test_history_owner_and_venture_scope(client):
    first = Venture(user_id=91, venture_name='First')
    second = Venture(user_id=91, venture_name='Second')
    foreign = Venture(user_id=92, venture_name='Foreign')
    db.session.add_all([first, second, foreign])
    db.session.commit()
    record(91, first.id, [entry(snapshot={'component_id': 'venture_identity', 'current_state': 'Owned'})])
    record(91, second.id, [entry(snapshot={'component_id': 'venture_identity', 'current_state': 'Other venture'})])
    record(92, None, [entry(snapshot={'component_id': 'venture_identity', 'current_state': 'Other owner'})])
    assert client.get(BASE + '/history').get_json()['entries'] == []
    data = client.get(BASE + '/history', query_string={'venture_id': first.id}).get_json()
    assert data['entries'][0]['snapshot']['current_state'] == 'Owned'
    denied = client.get(BASE + '/history', query_string={'venture_id': foreign.id})
    assert denied.status_code == 404
    privacy(denied)


@pytest.mark.parametrize('raw', ['null', '{}', '42', '"old"', 'not-json'])
def test_malformed_history_container_preserved(client, raw):
    row = record()
    row.version_history_json = raw
    db.session.commit()
    response = client.get(BASE + '/history')
    assert response.status_code == 200
    assert response.get_json()['entries'] == []
    assert response.get_json()['omitted_entries'] == 1
    assert response.get_json()['has_earlier_gap']
    db.session.refresh(row)
    assert row.version_history_json == raw


def test_malformed_entries_and_private_context_are_not_exported(client):
    private = {'brain_context': {'secret': 'routing'}, 'applied_concepts': ['hidden'],
               'applied_knowledge': ['hidden'], 'master_concept_ids': ['hidden'],
               'internal_methods': ['hidden'], 'knowledge_unit_ids': ['hidden'],
               'master_ids': ['hidden'], 'Brain_Context': ['hidden']}
    snapshot = {'component_id': 'venture_identity', 'version': 2, **private,
        'inputs': {'notes': ['Keep', {'keep': 5, **private}]},
        'outputs': {'last_result': {'decision': 'Public decision', **private}},
        'actions': [{'title': 'Public action'}], 'version_history': [entry()],
        'unknown_private_field': 'hidden'}
    invalid = [None, [], 'bad', entry(True), entry(0), entry(4), entry('2'),
               entry(snapshot=[]), entry(snapshot={'component_id': 'economic_model'})]
    row = record(history=[*invalid, entry(snapshot=snapshot), entry()], version=3)
    before = row.version_history_json
    data = client.get(BASE + '/history').get_json()
    assert len(data['entries']) == 1
    assert data['omitted_entries'] == len(invalid) + 1
    assert data['entries'][0]['snapshot'] == {k: v for k, v in {
        'component_id': 'venture_identity', 'version': 2,
        'inputs': {'notes': ['Keep', {'keep': 5}]},
        'outputs': {'last_result': {'decision': 'Public decision'}},
        'actions': [{'title': 'Public action'}]}.items()}
    assert data['entries'][0]['at'] == '2026-09-20T10:00:00'
    db.session.refresh(row)
    assert row.version_history_json == before


@pytest.mark.parametrize('timestamp', [None, [], {}, 123, 'not-a-date', '2026-09-20'])
def test_invalid_timestamp_and_arbitrary_public_sections_do_not_crash(client, timestamp):
    row = entry(at=timestamp, snapshot={'component_id': 'venture_identity',
        'inputs': ['legacy', None], 'outputs': 17, 'assumptions': None})
    record(history=[row])
    response = client.get(BASE + '/history')
    assert response.status_code == 200
    exported = response.get_json()['entries'][0]
    assert exported['at'] is None
    assert exported['snapshot']['outputs'] == 17


def test_bounded_descending_history_and_earlier_gap(client):
    record(history=[entry(v) for v in range(2, 42)], version=41)
    data = client.get(BASE + '/history').get_json()
    assert [e['version'] for e in data['entries']] == list(range(41, 11, -1))
    assert data['omitted_entries'] == 0  # valid snapshots outside the retained window
    assert data['has_earlier_gap']
    assert data['history_limit'] == 30


@pytest.mark.parametrize('versions,current', [([2, 4], 4), ([2, 3], 4), ([], 2)])
def test_internal_latest_or_entire_missing_history_is_a_gap(client, versions, current):
    record(history=[entry(v) for v in versions], version=current)
    assert client.get(BASE + '/history').get_json()['has_earlier_gap']


@pytest.mark.parametrize('snapshot_version', [True, '2', 1, 3, None])
def test_snapshot_version_disagreement_is_omitted_without_mutation(client, snapshot_version):
    row = record(history=[entry(snapshot={'component_id': 'venture_identity',
                                          'version': snapshot_version})])
    before = row.version_history_json
    data = client.get(BASE + '/history').get_json()
    assert data['entries'] == []
    assert data['omitted_entries'] == 1
    assert data['has_earlier_gap']
    db.session.refresh(row)
    assert row.version_history_json == before


def test_all_public_sections_preserved_unknown_event_not_exposed(client):
    snapshot = {'component_id': 'venture_identity',
                **{key: [] if shape is list else {} for key, shape
                   in VentureArchitectureService.RECORD_SECTIONS.items()},
                'current_state': 'Current', 'desired_state': 'Desired',
                'target_date': None, 'review_date': None,
                'created_at': '2026-09-20T10:00:00', 'updated_at': None}
    record(history=[entry(snapshot=snapshot, event={'internal': 'method'})])
    data = client.get(BASE + '/history').get_json()['entries'][0]
    assert data['snapshot'] == snapshot
    assert data['event'] is None


def test_actual_writes_retain_thirty_snapshots_and_read_does_not_change_them(client):
    for version in range(1, 34):
        response = client.put(BASE, json={'base_version': version,
            'current_state': f'Revision {version}'})
        assert response.status_code == 200
    row = VentureComponentRecord.query.filter_by(user_id=91, component_id='venture_identity').one()
    before = row.version_history_json
    assert len(row.get_section('version_history', [])) == 30
    data = client.get(BASE + '/history').get_json()
    assert [e['version'] for e in data['entries']] == list(range(34, 4, -1))
    assert data['has_earlier_gap']
    assert data['omitted_entries'] == 0  # earlier retention loss is not fabricated rows
    db.session.refresh(row)
    assert row.version_history_json == before


def test_history_service_does_not_flush_dirty_session_or_ensure_records(client, monkeypatch):
    row = record(history=[entry()])
    row.current_state = 'Pending, not persisted'
    statements = []
    def capture(_conn, _cursor, statement, *_args):
        statements.append(statement)
    def forbidden(*_args):
        raise AssertionError('history must never initialize records')
    monkeypatch.setattr(VentureArchitectureService, '_ensure_records', forbidden)
    event.listen(db.engine, 'before_cursor_execute', capture)
    try:
        result = VentureArchitectureService.history(91, 'venture_identity')
    finally:
        event.remove(db.engine, 'before_cursor_execute', capture)
    assert result['current_version'] == 3
    assert not any(s.lstrip().upper().startswith(('INSERT', 'UPDATE', 'DELETE')) for s in statements)
    db.session.rollback()


@pytest.mark.parametrize('path,status', [
    (BASE + '/history?venture_id=001', 400),
    (BASE + '/history?venture_id=999', 404),
    ('/api/v1/venture-builder/components/not-real/history', 404),
])
def test_history_errors_are_private_and_safe(client, path, status):
    response = client.get(path)
    assert response.status_code == status
    privacy(response)


def test_history_auth_and_unexpected_error_are_private(client, monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token',
                        lambda: (None, None, {'error': 'Unauthorized'}, 401))
    response = client.get(BASE + '/history')
    assert response.status_code == 401
    privacy(response)
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token',
                        lambda: (SimpleNamespace(id=91), None, None, 200))
    def fail(*_args):
        raise RuntimeError('private-founder-content')
    monkeypatch.setattr(VentureArchitectureService, 'history', fail)
    response = client.get(BASE + '/history')
    assert response.status_code == 500
    assert 'private-founder-content' not in response.get_data(as_text=True)
    privacy(response)
