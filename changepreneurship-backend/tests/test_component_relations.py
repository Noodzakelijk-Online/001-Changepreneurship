"""Typed graph declarations, preservation, ownership and live review contracts."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import json
import random

import pytest
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError

from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord
from src.models.venture import Venture
from src.models.ecosystem import EvidenceLedgerEntry
from src.services.component_relations import MARKER, ComponentRelations, BUSINESS_SECTIONS
from src.services.venture_architecture_service import VentureArchitectureService as Service
from src.services.venture_kernel import VentureKernel
from src.services.foundation_evidence import FoundationEvidence


BASE = '/api/v1/venture-builder/components/'
A, B, C = 'venture_identity', 'purpose_mission_vision', 'goals_outcomes'
COMMON = {'current_state': 'Current founder facts', 'desired_state': 'Reviewed direction',
          'accountable_owner': 'Founder', 'key_assumption': 'People need this offering'}


@pytest.fixture(autouse=True)
def owner(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token',
                        lambda: (SimpleNamespace(id=91), None, None, 200))


def row(component_id=A, user_id=91, venture_id=None, **changes):
    spec = Service._spec(component_id)
    record = VentureComponentRecord(user_id=user_id, venture_id=venture_id,
        component_id=component_id, component_name=spec['title'], domain=spec['domain'],
        definition=spec['definition'], maturity_level='defined', current_state='Defined facts', **changes)
    db.session.add(record)
    db.session.commit()
    return record


def get(client, component_id=A, venture_id=None):
    return client.get(BASE + component_id + '/connections', query_string={} if venture_id is None else {'venture_id': venture_id})


def relation(client, target=B, source=A, kind='depends_on', identifier='link-one', venture_id=None):
    choice = next(item for item in get(client, source, venture_id).get_json()['targets'] if item['component_id'] == target)
    return {'id': identifier, 'type': kind, 'target_component_id': target,
            'rationale': 'This decision uses the linked work', 'review_on': '', 'reviewed_basis': choice['basis']}


def put(client, relations, component_id=A, *, version=None, venture_id=None):
    version = get(client, component_id, venture_id).get_json()['base_version'] if version is None else version
    body = {'base_version': version, 'relations': relations}
    if venture_id is not None:
        body['venture_id'] = venture_id
    return client.put(BASE + component_id + '/connections', json=body)


def assert_private(response):
    assert response.headers['Cache-Control'] == 'private, no-store'
    assert response.headers['Referrer-Policy'] == 'no-referrer'


def test_empty_read_no_initialization_no_autoflush_or_sql_write(client):
    statements = []
    record = row(B)
    record.current_state = 'Pending edit'
    def capture(_conn, _cursor, statement, *_args):
        statements.append(statement)
    event.listen(db.engine, 'before_cursor_execute', capture)
    try:
        response = get(client)
    finally:
        event.remove(db.engine, 'before_cursor_execute', capture)
    data = response.get_json()
    assert response.status_code == 200
    assert data['base_version'] == 1 and len(data['targets']) == 43
    assert data['relations'] == data['incoming'] == []
    assert not data['launch_authorized'] and data['writable']
    assert not any(statement.lstrip().upper().startswith(('UPDATE', 'DELETE', 'INSERT')) for statement in statements)
    db.session.rollback()
    assert VentureComponentRecord.query.count() == 1
    assert_private(response)


@pytest.mark.parametrize('component_id', [spec[0] for spec in Service.SPECS])
def test_every_component_supports_typed_persisted_connections(client, component_id):
    target = B if component_id != B else A
    row(target)
    response = put(client, [relation(client, target, component_id)], component_id)
    assert response.status_code == 200
    data = response.get_json()
    assert data['component']['id'] == component_id
    assert data['component']['state']['version'] == data['base_version'] == 2
    assert data['summary'] == {'total': 1, 'current': 1, 'needs_review': 0}
    record = VentureComponentRecord.query.filter_by(component_id=component_id).one()
    assert record.get_section('dependencies', [])[0]['kind'] == 'component_relation'
    assert record.maturity_level == 'unknown' and record.confidence_level == 'low'
    assert record.applicability == 'unknown'
    assert record.get_section('version_history', [])[0]['event'] == 'component_record_updated'
    assert len(get(client, target).get_json()['incoming']) == 1
    assert_private(response)


def test_changing_connections_preserves_and_marks_prior_analysis_for_review(client):
    row(B)
    source = row(A)
    previous = {"status": "ready_for_review", "decision": "Review the current evidence"}
    source.set_section("outputs", {
        "last_result": previous,
        "founder_note": {"text": "Do not lose this note."},
        "next_action": "Check the evidence",
        "decision": "Review the current evidence",
    })
    db.session.commit()

    response = put(client, [relation(client)])
    assert response.status_code == 200
    component = response.get_json()["component"]
    outputs = source.get_section("outputs", {})
    assert outputs["last_result"] == previous
    assert outputs["founder_note"] == {"text": "Do not lose this note."}
    assert outputs["analysis_review"]["status"] == "needs_review"
    assert outputs["analysis_review"]["changed_fields"] == ["dependencies"]
    assert component["analysis_review"] == outputs["analysis_review"]
    assert component["last_result"] == previous


@pytest.mark.parametrize('patch', [
    {'id': True}, {'id': 'x' * 81}, {'id': '../path'}, {'type': 'executes'}, {'type': []},
    {'target_component_id': A}, {'target_component_id': 'other_owner'}, {'target_component_id': None},
    {'rationale': ''}, {'rationale': ' '}, {'rationale': 'x' * 2001}, {'rationale': {}},
    {'reviewed_basis': 'a' * 63}, {'reviewed_basis': 'A' * 64}, {'reviewed_basis': False},
    {'review_on': '2026-02-30'}, {'review_on': '2026-9-20'}, {'review_on': None},
    {'brain_context': {'secret': 'must-not-leak'}}, {'schema_version': 1},
])
def test_strict_atomic_validation(client, patch):
    proposed = {**relation(client), **patch}
    response = put(client, [proposed], version=1)
    assert response.status_code == 400
    assert response.get_json()['error_code'] == 'INVALID_COMPONENT_CONNECTIONS'
    assert 'must-not-leak' not in response.get_data(as_text=True)
    assert VentureComponentRecord.query.count() == 0
    assert_private(response)


@pytest.mark.parametrize('version', [None, True, 0, '1', 1.0])
def test_requires_exact_component_version(client, version):
    response = client.put(BASE + A + '/connections', json={'base_version': version, 'relations': []})
    assert response.status_code == 400
    assert response.get_json()['error_code'] == 'INVALID_COMPONENT_VERSION'
    assert VentureComponentRecord.query.count() == 0


def test_stale_source_and_target_conflicts_leave_drafts_unchanged(client):
    target = row(B)
    source = row(A)
    original = relation(client)
    target.current_state = 'Changed after selection'
    db.session.commit()
    response = put(client, [original])
    assert response.status_code == 409
    assert response.get_json()['conflict_kind'] == 'linked_evidence'
    assert source.version == 1 and source.get_section('dependencies', []) == []
    assert put(client, [relation(client)], version=1).status_code == 200
    response = put(client, [], version=1)
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'component'
    assert len(get(client).get_json()['relations']) == 1
    assert_private(response)


def test_scope_never_borrows_other_owners_or_ventures(client):
    owned = Venture(user_id=91, venture_name='Scoped')
    foreign = Venture(user_id=92, venture_name='Foreign')
    db.session.add_all([owned, foreign])
    db.session.commit()
    secret = row(B, user_id=92)
    secret.current_state = 'foreign-secret'
    scoped = row(B, venture_id=owned.id)
    scoped.current_state = 'another-venture-secret'
    db.session.commit()
    data = get(client).get_json()
    assert 'foreign-secret' not in str(data) and 'another-venture-secret' not in str(data)
    default_basis = relation(client)['reviewed_basis']
    assert default_basis != relation(client, venture_id=owned.id)['reviewed_basis']
    response = put(client, [relation(client)], venture_id=owned.id)
    assert response.status_code == 409  # identical component names do not bridge scopes
    for method in ('get', 'put'):
        response = (get(client, venture_id=foreign.id) if method == 'get' else
                    client.put(BASE + A + '/connections', json={'base_version': 1, 'venture_id': foreign.id, 'relations': []}))
        assert response.status_code == 404
        assert_private(response)


@pytest.mark.parametrize('raw', ['bad-json', 'null', '{}', '"old"', '7'])
def test_malformed_container_preserved_on_reads_and_all_writes(client, raw):
    source = row()
    source.dependencies_json = raw
    db.session.commit()
    data = get(client).get_json()
    assert data['malformed_count'] == 1 and not data['writable']
    assert put(client, []).status_code == 400
    response = client.put(BASE + A, json={'base_version': 1, 'dependencies': []})
    assert response.status_code == 400
    assert source.dependencies_json == raw
    response = client.post(BASE + A + '/compose', json={'base_version': 1, 'inputs': COMMON})
    assert response.status_code == 200
    assert source.dependencies_json == raw


@pytest.mark.parametrize('raw', ['bad-json', 'null', '[]', '"old"', '7'])
def test_unrelated_malformed_outputs_and_context_preserved_while_connections_save(client, raw):
    row(B)
    source = row()
    source.outputs_json, source.brain_context_json = raw, raw
    db.session.commit()
    response = put(client, [relation(client)])
    assert response.status_code == 200
    assert response.get_json()['component']['state']['version'] == 2
    assert len(response.get_json()['relations']) == 1
    db.session.refresh(source)
    assert source.outputs_json == source.brain_context_json == raw


@pytest.mark.parametrize('raw', ['bad-json', 'null', '{}', '"old"', '7'])
def test_malformed_history_blocks_dedicated_save_without_data_loss(client, raw):
    source = row()
    source.version_history_json = raw
    db.session.commit()
    assert get(client).get_json()['writable'] is False
    response = put(client, [relation(client)])
    assert response.status_code == 400
    db.session.refresh(source)
    assert source.version_history_json == raw
    assert source.get_section('dependencies', []) == [] and source.version == 1


def test_legacy_and_malformed_typed_entries_preserved_not_exported(client):
    row(B)
    source = row()
    malformed = {**MARKER, 'id': 'broken', 'type': 'depends_on', 'target_component_id': B, 'unknown': 'private value'}
    old = ['original legacy link', None, {'brain_context': 'not-public'}, malformed]
    source.set_section('dependencies', old)
    db.session.commit()
    # Same malformed pair cannot become a third duplicate hidden by projection.
    assert put(client, [relation(client)]).status_code == 400
    proposed = relation(client, kind='informed_by')
    assert put(client, [proposed]).status_code == 200
    assert source.get_section('dependencies', [])[:4] == old
    data = get(client).get_json()
    assert data['legacy_count'] == 3 and data['malformed_count'] == 1
    assert 'private value' not in str(data) and 'not-public' not in str(data)
    assert source.version == 2


def test_duplicate_stored_ids_and_pairs_cannot_be_hidden_overwritten(client):
    source = row()
    original = relation(client)
    duplicates = [{**MARKER, **original}, {**MARKER, **original, 'id': 'second'}]
    source.set_section('dependencies', duplicates)
    db.session.commit()
    assert get(client).get_json()['malformed_count'] == 2
    assert put(client, [{**original, 'id': 'third'}]).status_code == 400
    assert source.get_section('dependencies', []) == duplicates
    assert put(client, []).status_code == 200
    assert source.get_section('dependencies', []) == duplicates


def test_generic_cannot_inject_modify_or_delete_typed_relations(client):
    target = row(B)
    proposed = relation(client)
    for dependencies in [[{**MARKER, **proposed}]]:
        response = client.put(BASE + A, json={'base_version': 1, 'dependencies': dependencies})
        assert response.status_code == 400
    assert put(client, [proposed]).status_code == 200
    source = VentureComponentRecord.query.filter_by(component_id=A).one()
    existing = source.get_section('dependencies', [])
    for dependencies in ([], [{**existing[0], 'rationale': 'Changed outside editor'}]):
        response = client.put(BASE + A, json={'base_version': source.version, 'dependencies': dependencies})
        assert response.status_code == 400
        assert source.get_section('dependencies', []) == existing
    assert client.post(BASE + A + '/compose', json={'base_version': source.version, 'inputs': COMMON}).status_code == 200
    assert existing[0] in source.get_section('dependencies', [])
    assert target.version == 1


def test_chain_propagation_and_acknowledgment_not_ping_pong(client):
    for component in (A, B, C):
        row(component)
    assert put(client, [relation(client, C, B)], B).status_code == 200
    assert put(client, [relation(client, B, A)]).status_code == 200
    before = {record.component_id: (record.version, record.dependencies_json) for record in VentureComponentRecord.query.all()}
    c = VentureComponentRecord.query.filter_by(component_id=C).one()
    c.current_state = 'New goal constraints'
    db.session.commit()
    assert 'target_changed' in get(client, B).get_json()['relations'][0]['issues']
    a = get(client).get_json()['relations'][0]
    assert a['reviewed_basis'] == a['current_basis'] and 'upstream_needs_review' in a['issues']
    for record in VentureComponentRecord.query.all():
        assert (record.version, record.dependencies_json) == before[record.component_id]
    assert put(client, [relation(client, C, B)], B).status_code == 200
    assert get(client).get_json()['relations'][0]['issues'] == []
    assert put(client, [{**relation(client, C, B), 'rationale': 'New dependency definition'}], B).status_code == 200
    assert 'target_changed' in get(client).get_json()['relations'][0]['issues']


def test_cycle_is_bounded_and_review_acknowledgment_does_not_change_business_basis(client):
    row(A)
    row(B)
    assert put(client, [relation(client)]).status_code == 200
    assert put(client, [relation(client, A, B)], B).status_code == 200
    assert put(client, [relation(client)]).status_code == 200
    for component in (A, B):
        data = get(client, component).get_json()
        assert 'target_changed' not in data['relations'][0]['issues']
        assert 'dependency_cycle' in data['relations'][0]['issues']
        assert not data['launch_authorized']


def test_unchanged_recomposition_and_history_only_do_not_stale_but_founder_facts_do(client):
    assert client.post(BASE + B + '/compose', json={'base_version': 1, 'inputs': COMMON}).status_code == 200
    assert put(client, [relation(client)]).status_code == 200
    target = VentureComponentRecord.query.filter_by(component_id=B).one()
    assert client.post(BASE + B + '/compose', json={'base_version': target.version, 'inputs': COMMON}).status_code == 200
    assert 'target_changed' not in get(client).get_json()['relations'][0]['issues']
    target.set_section('actions', target.get_section('actions', []) + [{'title': 'Founder authored commitment'}])
    db.session.commit()
    assert 'target_changed' in get(client).get_json()['relations'][0]['issues']


@pytest.mark.parametrize('applicability,issue', [('not_applicable', 'target_excluded'), ('deliberately_deferred', 'target_deferred')])
def test_excluded_or_deferred_target_does_not_become_ready_after_ack(client, applicability, issue):
    target = row(B, applicability=applicability)
    assert put(client, [relation(client)]).status_code == 200
    assert issue in get(client).get_json()['relations'][0]['issues']
    assert target.confidence_level == 'low'


def test_undefined_target_and_due_reviews_remain_attention(client):
    proposed = {**relation(client), 'review_on': (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()}
    data = put(client, [proposed]).get_json()
    assert {'target_undefined', 'review_due'} <= set(data['relations'][0]['issues'])
    target = row(B)
    target.review_date = datetime.now(timezone.utc) - timedelta(days=1)
    db.session.commit()
    assert put(client, [relation(client)]).status_code == 200
    assert 'target_review_needed' in get(client).get_json()['relations'][0]['issues']


def test_conflict_is_reported_not_inferred_and_never_executes_actions(client):
    target = row(B)
    data = put(client, [relation(client, kind='conflicts_with')]).get_json()
    assert data['relations'][0]['issues'] == ['reported_conflict']
    assert not data['launch_authorized']
    assert target.get_section('actions', []) == []
    source = VentureComponentRecord.query.filter_by(component_id=A).one()
    assert source.get_section('actions', []) == []


def test_preview_recursively_hides_private_routing_and_preserves_storage(client):
    target = row(B)
    content = {'kept': {'title': 'Visible', 'brain_context': 'routing-secret', 'applied_concepts': ['secret']}}
    target.set_section('inputs', content)
    db.session.commit()
    data = get(client).get_json()
    assert 'routing-secret' not in str(data) and 'applied_concepts' not in str(data)
    assert 'Visible' in str(data)
    assert target.get_section('inputs', {}) == content


def test_reported_foundation_change_and_review_conditions_propagate(client):
    Service.catalogue(91)
    target = VentureComponentRecord.query.filter_by(component_id=B).one()
    target.current_state, target.maturity_level = 'A clear purpose', 'defined'
    now = datetime.now(timezone.utc)
    claim = {'statement': 'Declared purpose', 'evidence_summary': 'Recorded interviews', 'source_reference': 'Interview notes',
        'assessment': 'supporting', 'observed_on': (now - timedelta(days=1)).date().isoformat(),
        'review_on': (now + timedelta(days=10)).date().isoformat(), 'recorded_at': now.isoformat(), 'recorded_by': 91,
        'basis_schema': VentureKernel.BASIS_SCHEMA,
        'basis': VentureKernel.basis(VentureKernel.spec('purpose'), {r.component_id: r for r in VentureComponentRecord.query.all()})}
    target.set_section('outputs', {'kernel_claims': {'purpose': claim}})
    db.session.commit()
    assert put(client, [relation(client)]).status_code == 200
    assert 'target_review_needed' not in get(client).get_json()['relations'][0]['issues']
    original_basis = relation(client)['reviewed_basis']
    claim['review_on'] = (now - timedelta(days=1)).date().isoformat()
    target.set_section('outputs', {'kernel_claims': {'purpose': claim}})
    db.session.commit()
    assert relation(client)['reviewed_basis'] == original_basis
    assert 'target_review_needed' in get(client).get_json()['relations'][0]['issues']
    claim['assessment'] = 'contradicting'
    target.set_section('outputs', {'kernel_claims': {'purpose': claim}})
    db.session.commit()
    assert {'target_changed', 'target_review_needed'} <= set(get(client).get_json()['relations'][0]['issues'])


def test_live_ledger_change_propagates_even_when_saved_component_hash_unchanged(client):
    Service.catalogue(91)
    target = VentureComponentRecord.query.filter_by(component_id=B).one()
    target.current_state, target.maturity_level = 'Purpose under review', 'defined'
    now = datetime.now(timezone.utc)
    evidence = EvidenceLedgerEntry(user_id=91, evidence_type='document_upload', strength='DIRECT',
        description='Synthetic source', collected_at=now.date(), stale_at=now + timedelta(days=2))
    db.session.add(evidence)
    db.session.commit()
    claim = {'statement': 'Declared purpose', 'evidence_summary': 'Recorded interviews', 'source_reference': 'Interview notes',
        'assessment': 'supporting', 'observed_on': (now - timedelta(days=1)).date().isoformat(),
        'review_on': (now + timedelta(days=10)).date().isoformat(), 'recorded_at': now.isoformat(), 'recorded_by': 91,
        'basis_schema': VentureKernel.BASIS_SCHEMA,
        'basis': VentureKernel.basis(VentureKernel.spec('purpose'), {r.component_id: r for r in VentureComponentRecord.query.all()}),
        'evidence_links': [{'id': evidence.id, 'basis': FoundationEvidence.basis(evidence)}]}
    target.set_section('outputs', {'kernel_claims': {'purpose': claim}})
    db.session.commit()
    assert put(client, [relation(client)]).status_code == 200
    assert get(client).get_json()['relations'][0]['issues'] == []
    original = relation(client)['reviewed_basis']
    evidence.description = 'Changed source content'
    db.session.commit()
    assert relation(client)['reviewed_basis'] == original
    assert 'target_review_needed' in get(client).get_json()['relations'][0]['issues']


def test_reported_conflict_attention_reaches_both_endpoint_dependants(client):
    d = 'founder_readiness'
    for component in (A, B, C, d):
        row(component)
    assert put(client, [relation(client, C, d, kind='informed_by')], d).status_code == 200
    assert put(client, [relation(client, B, C)], C).status_code == 200
    assert put(client, [relation(client, B, A, kind='conflicts_with')], A).status_code == 200
    assert get(client, B).get_json()['incoming'][0]['issues'] == ['reported_conflict']
    for component in (C, d):
        assert 'upstream_needs_review' in get(client, component).get_json()['relations'][0]['issues']
    assert put(client, []).status_code == 200
    for component in (C, d):
        # Definitions of the relevant target still need review only if its own
        # outgoing definitions changed, not from an incoming declaration removal.
        assert 'upstream_needs_review' not in get(client, component).get_json()['relations'][0]['issues']


def test_attention_prioritizes_next_focus_without_rewriting_downstream(client):
    Service.catalogue(91)
    source, target = (VentureComponentRecord.query.filter_by(component_id=key).one() for key in (B, C))
    source.maturity_level, source.current_state = 'defined', 'Scoped purpose'
    target.maturity_level, target.current_state = 'defined', 'Scoped outcomes'
    db.session.commit()
    assert put(client, [relation(client, C, B)], B).status_code == 200
    before = (source.version, source.version_history_json, source.dependencies_json)
    target.current_state = 'Outcomes changed'
    db.session.commit()
    assert Service.catalogue(91)['summary']['next_focus'] == B
    assert before == (source.version, source.version_history_json, source.dependencies_json)


def test_unknown_persisted_target_is_unavailable_and_can_be_explicitly_removed(client):
    source = row()
    old = {**MARKER, **relation(client), 'target_component_id': 'retired_component'}
    source.set_section('dependencies', [old])
    db.session.commit()
    item = get(client).get_json()['relations'][0]
    assert item['current_basis'] is None and item['target_title'] is None
    assert item['issues'] == ['target_unavailable']
    assert put(client, []).status_code == 200
    assert source.get_section('dependencies', []) == []


@pytest.mark.parametrize('exception', [StaleDataError('concurrent update'), IntegrityError('insert', {}, Exception('duplicate'))])
def test_orm_conflict_rolls_back_changes(client, monkeypatch, exception):
    row(B)
    source = row()
    proposed = relation(client)
    def fail(*args, **kwargs):
        raise exception
    monkeypatch.setattr(Service, '_record_history', fail)
    response = put(client, [proposed])
    assert response.status_code == 409
    assert response.get_json()['conflict_kind'] == 'component'
    assert source.get_section('dependencies', []) == [] and source.version == 1
    assert_private(response)


def test_random_graph_finite_transitive_closure_and_ack_stability():
    rng = random.Random(9202026)
    identifiers = [f'c{number}' for number in range(8)]
    specs = [{'id': key, 'title': key, 'definition': key, 'dependencies': []} for key in identifiers]
    for _trial in range(100):
        records, edges = [], {}
        for key in identifiers:
            edges[key] = [target for target in identifiers if target != key and rng.random() < .2]
            values = {section + '_json': '{}' if section in {'inputs', 'financial_effects'} else '[]'
                      for section in BUSINESS_SECTIONS}
            declarations = [{**MARKER, 'id': target, 'type': 'informed_by', 'target_component_id': target,
                             'rationale': 'Declared information flow', 'review_on': '', 'reviewed_basis': '0' * 64}
                            for target in edges[key]]
            records.append(SimpleNamespace(**values, user_id=91, venture_id=None, component_id=key,
                definition=key, applicability='active_internally', lifecycle_status='unknown', current_state='Defined facts',
                desired_state=None, maturity_level='defined', accountable_owner=None, confidence_level='low',
                target_date=None, outputs_json='{}', dependencies_json=json.dumps(declarations)))
        graph = ComponentRelations(records, specs, 91, None)
        before = graph.bases.copy()
        for record in records:
            declarations = json.loads(record.dependencies_json)
            for item in declarations:
                item['reviewed_basis'] = before[item['target_component_id']]
            record.dependencies_json = json.dumps(declarations)
        graph = ComponentRelations(records, specs, 91, None)
        assert graph.bases == before
        assert not any(row['issues'] for rows in graph.rows.values() for row in rows)
        changed = rng.choice(identifiers)
        next(record for record in records if record.component_id == changed).current_state = 'Changed fact'
        graph = ComponentRelations(records, specs, 91, None)
        impacted = {key for key, targets in edges.items() if changed in targets}
        for _ in range(len(identifiers)):
            expanded = impacted | {key for key, targets in edges.items() if any(target in impacted for target in targets)}
            if expanded == impacted:
                break
            impacted = expanded
        assert {key for key, rows in graph.rows.items() if any(row['issues'] for row in rows)} == impacted


@pytest.mark.parametrize('method', ['get', 'put'])
def test_private_headers_on_denied_unknown_and_unexpected_error(client, monkeypatch, method):
    invoke = lambda: (get(client) if method == 'get' else client.put(BASE + A + '/connections', json={'base_version': 1, 'relations': []}))
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (None, None, {'error': 'Authentication required'}, 401))
    response = invoke()
    assert response.status_code == 401
    assert_private(response)
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))
    def broken(*args, **kwargs):
        raise RuntimeError('secret-database-details')
    monkeypatch.setattr(Service, '_relations_graph', broken)
    response = invoke()
    assert response.status_code == 500 and 'secret-database-details' not in response.get_data(as_text=True)
    assert_private(response)
