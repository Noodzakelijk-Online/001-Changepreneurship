"""Whole-system matrix uses actual scoped data and never promotes declarations."""
from types import SimpleNamespace

import pytest
from sqlalchemy import event

from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord
from src.models.venture import Venture
from src.services.component_relations import MARKER
from src.services.venture_architecture_service import VentureArchitectureService as Service


URL = '/api/v1/venture-builder/graph'
A, B = 'venture_identity', 'purpose_mission_vision'


@pytest.fixture(autouse=True)
def owner(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token',
                        lambda: (SimpleNamespace(id=91), None, None, 200))


def row(component_id=A, user_id=91, venture_id=None):
    spec = Service._spec(component_id)
    record = VentureComponentRecord(user_id=user_id, venture_id=venture_id,
        component_id=component_id, component_name=spec['title'], domain=spec['domain'],
        definition=spec['definition'], maturity_level='defined', current_state='Synthetic recorded facts')
    db.session.add(record)
    db.session.commit()
    return record


def private(response):
    assert response.headers['Cache-Control'] == 'private, no-store'
    assert response.headers['Referrer-Policy'] == 'no-referrer'


def test_canonical_graph_is_complete_public_and_does_not_initialize_records(client):
    response = client.get(URL)
    assert response.status_code == 200
    data = response.get_json()
    assert len(data['nodes']) == len(Service.SPECS) == 44
    assert all(node['state'] is None and not node['recorded'] for node in data['nodes'])
    expected = {(spec[0], target) for spec in Service.SPECS for target in spec[4]}
    assert {(edge['source'], edge['target']) for edge in data['edges']} == expected
    assert all(edge['origin'] == 'canonical' and edge['status'] == 'defined' for edge in data['edges'])
    assert data['summary']['canonical_edges'] == len(expected)
    assert not data['launch_authorized']
    assert VentureComponentRecord.query.count() == 0
    serialized = response.get_data(as_text=True)
    assert all(name not in serialized for methods in Service.INTERNAL_METHODS.values() for name in methods)
    private(response)


def test_declared_graph_shares_live_review_without_mutating_records(client):
    source, target = row(), row(B)
    basis = Service.connections(91, A)['targets']
    target_basis = next(item['basis'] for item in basis if item['component_id'] == B)
    source.set_section('dependencies', [{**MARKER, 'id': 'saved-link', 'type': 'informed_by',
        'target_component_id': B, 'rationale': 'A reported direction informs identity.',
        'reviewed_basis': target_basis, 'review_on': ''}])
    db.session.commit()
    before = source.version, source.dependencies_json, source.version_history_json
    edge = next(item for item in client.get(URL).get_json()['edges'] if item['origin'] == 'declared')
    assert edge['status'] == 'current' and edge['type'] == 'informed_by'
    assert edge['source'] == A and edge['target'] == B
    assert edge['rationale'] == 'A reported direction informs identity.'
    target.current_state = 'Changed recorded direction'
    db.session.commit()
    data = client.get(URL).get_json()
    edge = next(item for item in data['edges'] if item['origin'] == 'declared')
    assert edge['status'] == 'needs_review' and 'target_changed' in edge['issues']
    assert data['summary']['needs_review'] == 1
    assert before == (source.version, source.dependencies_json, source.version_history_json)


def test_unavailable_and_malformed_saved_references_remain_explicit(client):
    source = row()
    source.set_section('dependencies', [
        {**MARKER, 'id': 'retired-link', 'type': 'depends_on', 'target_component_id': 'retired_component',
         'rationale': 'Retained old reference', 'reviewed_basis': 'a' * 64, 'review_on': ''},
        {**MARKER, 'id': 'broken'}, 'legacy-reference'])
    db.session.commit()
    data = client.get(URL).get_json()
    edge = next(item for item in data['edges'] if item['origin'] == 'declared')
    assert edge['target'] == 'retired_component' and not edge['target_available']
    assert edge['status'] == 'needs_review' and 'target_unavailable' in edge['issues']
    assert data['summary']['malformed_count'] == data['summary']['legacy_count'] == 1
    assert len(source.get_section('dependencies', [])) == 3


def test_owner_and_venture_isolation_and_invalid_identifiers(client):
    owned = Venture(user_id=91, venture_name='Owned synthetic venture')
    foreign = Venture(user_id=92, venture_name='Foreign synthetic venture')
    db.session.add_all([owned, foreign])
    db.session.commit()
    row(A, 92)
    row(B, 91, owned.id)
    assert client.get(URL).get_json()['summary']['recorded'] == 0
    scoped = client.get(URL, query_string={'venture_id': owned.id}).get_json()
    assert scoped['summary']['recorded'] == 1
    assert next(node for node in scoped['nodes'] if node['id'] == B)['recorded']
    for value, status in [(foreign.id, 404), ('01', 400), ('-1', 400), ('bad', 400)]:
        response = client.get(URL, query_string={'venture_id': value})
        assert response.status_code == status
        private(response)


def test_graph_read_never_flushes_pending_answers_or_writes_sql(client):
    source = row()
    source.current_state = 'Unsaved process-local change'
    statements = []
    def capture(_conn, _cursor, statement, *_args):
        statements.append(statement)
    event.listen(db.engine, 'before_cursor_execute', capture)
    try:
        assert client.get(URL).status_code == 200
    finally:
        event.remove(db.engine, 'before_cursor_execute', capture)
    assert not any(statement.lstrip().upper().startswith(('UPDATE', 'DELETE', 'INSERT')) for statement in statements)
    db.session.rollback()
    assert source.current_state == 'Synthetic recorded facts'


def test_graph_denies_missing_auth_and_does_not_disclose_exception_details(client, monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token',
                        lambda: (None, None, {'error': 'Authentication required'}, 401))
    response = client.get(URL)
    assert response.status_code == 401
    private(response)
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token',
                        lambda: (SimpleNamespace(id=91), None, None, 200))
    def broken(*args, **kwargs):
        raise RuntimeError('private-database-details')
    monkeypatch.setattr(Service, '_relations_graph', broken)
    response = client.get(URL)
    assert response.status_code == 500 and 'private-database-details' not in response.get_data(as_text=True)
    private(response)
