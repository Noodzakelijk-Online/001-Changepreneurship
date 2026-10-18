"""Declared routes do not connect accounts, grant access or execute distribution."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import TEXT_FIELDS
from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord
from src.services.venture_architecture_service import VentureArchitectureService as Service
from src.services.venture_discovery import validate_register, evaluate_discovery, DiscoveryRegisterError
from src.services.foundation_evidence import FoundationEvidence
from tests.venture_builder_client import versioned_post, versioned_put
from tests.test_venture_discovery import COMMON, source
from tests.test_venture_value import catalogue

PATH = '/api/v1/venture-builder/components/channels_distribution'
ORIGINAL = ('awareness_channels', 'communication_channels', 'sales_channels', 'delivery_channels', 'support_channels',
    'direct_distribution', 'indirect_distribution', 'digital_distribution', 'physical_distribution', 'platforms_and_app_stores',
    'resellers', 'distributors', 'affiliates', 'franchises', 'agents', 'channel_economics', 'channel_ownership',
    'channel_conflict', 'channel_performance', 'accessibility_and_availability')


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def item(**changes):
    return {**{key: 'Declared ' + key for key in ORIGINAL}, 'id': 'route-one', 'title': 'One bounded route',
        'accountable_party': 'Founder', 'audience_context': 'A declared audience', 'offer_scope': 'One offer in a stated territory',
        'route_purpose': 'Discovery, delivery and support', 'operator': 'Declared operator', 'handoff_owner': 'Support owner',
        'handoff_process': 'Declared handoff', 'channel_owner': 'Declared owner', 'counterparty': 'Declared partner',
        'access_basis': 'A reported basis only', 'access_scope': 'Route, audience and territory', 'access_origin': 'Reported agreement',
        'availability_scope': 'Reported times and territory', 'capacity_limits': 'Stated capacity', 'access_needs': 'Needs to check',
        'alternative_access': 'A proposed alternative route', 'planned_costs': 'Proposed resources', 'reported_costs': 'Reported resources',
        'cost_scope': 'Currency, period and scope', 'reported_performance': 'A reported observation', 'observation_period': 'A stated period',
        'measurement_method': 'Declared method', 'performance_definition': 'What the reported event means',
        'observation_limits': 'Synthetic context, not verified performance', 'conflict_condition': 'Condition for human review',
        'conflict_observation': '', 'response_plan': 'Review before a response', 'response_owner': 'Founder',
        'route_state': 'active', 'distribution_mode': 'mixed', 'access_status': 'reported_basis',
        'availability_state': 'reported_available', 'conflict_state': 'unknown', 'starts_on': '2026-01-01', 'ends_on': '',
        'observed_on': '2026-01-11', 'access_until': (datetime.now(timezone.utc) + timedelta(days=45)).date().isoformat(),
        'conflict_observed_on': '', 'review_on': (datetime.now(timezone.utc) + timedelta(days=30)).date().isoformat(),
        'finding': 'supports', 'finding_reason': 'Founder reported interpretation', 'evidence_links': [], 'dependency_relation_ids': [], **changes}


def compose(client, proposed=None):
    return versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'channels_register': {'items': [item() if proposed is None else proposed]}}})


def saved():
    return VentureComponentRecord.query.filter_by(user_id=91, venture_id=None, component_id='channels_distribution').one()


def current_item(client, **changes):
    evidence, links = source(client)
    return evidence, item(evidence_links=links, **changes)


def row(client):
    return catalogue(client, 'channels_distribution')['last_result']['discovery_review']['items'][0]


def evaluate(proposed, **kwargs):
    return evaluate_discovery({**COMMON, 'channels_register': {'items': [proposed]}}, 'channels', **kwargs)


def snapshot():
    record = saved()
    return record.inputs_json, record.dependencies_json, record.outputs_json, record.version, record.version_history_json


def test_original_twenty_topics_are_distinct_and_persisted(client):
    assert len(ORIGINAL) == 20 and set(ORIGINAL) <= TEXT_FIELDS.get('channels', set())
    assert compose(client).status_code == 200
    current = saved().get_section('inputs', {})['channels_register']['items'][0]
    assert all(current[key] == item()[key] for key in ORIGINAL)


def test_reported_rights_and_availability_never_authorize_connection_or_distribution(client):
    result = compose(client).get_json()
    review = result['discovery_review']['items'][0]['channels_review']
    assert review['connection_authorized'] is review['distribution_executed'] is review['monitoring_active'] is False
    assert result['calculated_metrics'] == {} and result['record']['confidence_level'] == 'low'


def test_partial_route_stays_saveable_without_invented_statuses(client):
    response = compose(client, {'id': 'draft'})
    assert response.status_code == 200
    assert response.get_json()['discovery_review']['items'][0]['status'] == 'needs_input'
    current = saved().get_section('inputs', {})['channels_register']['items'][0]
    assert all(current[key] == 'unknown' for key in ('route_state', 'distribution_mode', 'access_status', 'availability_state', 'conflict_state'))


@pytest.mark.parametrize('rights', ['unknown', 'reported_basis', 'restricted', 'withdrawn', 'not_applicable'])
@pytest.mark.parametrize('availability', ['unknown', 'planned', 'reported_available', 'limited', 'unavailable'])
def test_rights_and_availability_remain_independent_declarations(rights, availability):
    current = evaluate(item(access_status=rights, availability_state=availability))['discovery_review']['items'][0]
    assert current['channels_review']['access_status'] == rights
    assert current['channels_review']['availability_state'] == availability
    assert current['channels_review']['connection_authorized'] is False
    if rights in {'restricted', 'withdrawn'}:
        assert 'channels_access_' + rights in current['issues'] and 'access restriction' in current['next_action']
    if availability in {'limited', 'unavailable'}:
        assert 'channels_availability_' + availability in current['issues']


@pytest.mark.parametrize('state', ['unknown', 'planned', 'pilot', 'active', 'suspended', 'retired'])
def test_route_states_persist_without_operation_or_deletion(client, state):
    assert compose(client, item(route_state=state)).status_code == 200
    assert row(client)['channels_review']['route_state'] == state
    assert saved().confidence_level == 'low' and row(client)['channels_review']['distribution_executed'] is False


@pytest.mark.parametrize('topic', ['indirect_distribution', 'platforms_and_app_stores', 'resellers', 'distributors', 'affiliates', 'franchises', 'agents'])
@pytest.mark.parametrize('mode', ['unknown', 'direct'])
def test_intermediary_narratives_request_context_without_inferring_a_legal_relationship(topic, mode):
    proposed = item(**{key: '' for key in ORIGINAL}, distribution_mode=mode, counterparty='', operator='', handoff_owner='',
                    handoff_process='', access_scope='', access_status='not_applicable')
    proposed[topic] = 'A possible arrangement, not a contract'
    current = evaluate(proposed)['discovery_review']['items'][0]
    assert {'channels_intermediary_context_missing', 'channels_access_context_missing', 'channels_access_status_incompatible'} <= set(current['issues'])
    assert ('channels_distribution_context_needs_review' in current['issues']) is (mode == 'direct')
    assert current['channels_review']['distribution_mode'] == mode


@pytest.mark.parametrize('field,issue', [
    ('channel_owner', 'channels_direct_responsibility_missing'), ('operator', 'channels_direct_responsibility_missing'),
    ('handoff_owner', 'channels_intermediary_context_missing'), ('handoff_process', 'channels_intermediary_context_missing'),
    ('counterparty', 'channels_intermediary_context_missing'), ('access_basis', 'channels_access_context_missing'),
    ('access_scope', 'channels_access_context_missing'), ('access_origin', 'channels_access_context_missing'),
    ('availability_scope', 'channels_availability_context_missing'), ('capacity_limits', 'channels_availability_context_missing'),
    ('access_needs', 'channels_availability_context_missing'), ('alternative_access', 'channels_access_needs_context_missing'),
    ('observation_period', 'channels_measurement_context_missing'), ('measurement_method', 'channels_measurement_context_missing'),
    ('performance_definition', 'channels_measurement_context_missing'), ('observation_limits', 'channels_measurement_context_missing'),
    ('planned_costs', 'channels_cost_plan_missing'), ('cost_scope', 'channels_cost_context_missing'),
    ('conflict_condition', 'channels_conflict_plan_missing'), ('response_plan', 'channels_conflict_plan_missing'),
    ('response_owner', 'channels_conflict_plan_missing'), ('starts_on', 'channels_start_missing'),
])
def test_conditional_context_gaps_are_specific(field, issue):
    assert issue in evaluate(item(**{field: ''}))['discovery_review']['items'][0]['issues']


def test_direct_physical_support_route_does_not_require_partner_formats_or_certify_access(client):
    _, proposed = current_item(client, **{**{key: '' for key in ORIGINAL}, 'distribution_mode': 'direct', 'physical_distribution': 'Local support desk',
        'direct_distribution': 'Founder operates directly', 'access_status': 'not_applicable', 'counterparty': '', 'ends_on': ''})
    result = compose(client, proposed).get_json()
    current = result['discovery_review']['items'][0]
    assert current['issues'] == [] and result['status'] == 'needs_review'
    assert current['channels_review']['ends_on'] == ''
    assert any('never a certification' in note for note in result['analysis_notes'])
    assert set(evaluate(proposed)['applied_concepts']) == {'distribution_channel', 'direct_channel', 'channel_conflict'}


@pytest.mark.parametrize('offset', [-1, 0, 1])
def test_access_expiry_is_inclusive_without_changing_availability_or_permission(client, monkeypatch, offset):
    today = datetime.now(timezone.utc).date()
    _, proposed = current_item(client, access_until=(today + timedelta(days=offset)).isoformat())
    assert compose(client, proposed).status_code == 200
    before = snapshot()
    current = row(client)
    assert current['channels_review']['access_expired'] is (offset <= 0)
    assert current['channels_review']['access_status'] == 'reported_basis'
    assert current['channels_review']['availability_state'] == 'reported_available'
    assert snapshot() == before


@pytest.mark.parametrize('state', ['unknown', 'not_observed', 'observed', 'mixed'])
def test_conflict_states_and_due_dates_do_not_execute_response_or_infer_incident(client, state):
    today = datetime.now(timezone.utc).date().isoformat()
    assert compose(client, item(conflict_state=state, conflict_observation='Reported context' if state != 'unknown' else '',
        conflict_observed_on='2026-01-11' if state != 'unknown' else '', review_on=today)).status_code == 200
    current = row(client)
    assert current['channels_review']['conflict_state'] == state and current['channels_review']['review_due'] is True
    assert ('channels_conflict_' + state + '_reported' in current['issues']) is (state in {'observed', 'mixed'})
    assert current['channels_review']['monitoring_active'] is False


@pytest.mark.parametrize('changes,error', [
    ({'starts_on': '2026-01-12', 'ends_on': '2026-01-01'}, 'ends_on'),
    ({'observed_on': '2099-01-01'}, 'observed_on'),
    ({'conflict_observed_on': '2099-01-01'}, 'conflict_observed_on'),
    ({'conflict_observed_on': '2026-01-12', 'review_on': '2026-01-11'}, 'review_on'),
])
def test_semantically_invalid_dates_remain_saved_blocked_drafts(client, changes, error):
    response = compose(client, item(**changes))
    assert response.status_code == 200 and response.get_json()['status'] == 'needs_input'
    assert error in response.get_json()['discovery_review']['items'][0]['field_errors']
    current = saved().get_section('inputs', {})['channels_register']['items'][0]
    assert all(current[key] == value for key, value in changes.items())


@pytest.mark.parametrize('start,end,expected', [
    ('2099-01-01', '', {'channels_observation_before_start'}),
    ('2026-01-01', '2026-01-10', {'channels_observation_after_end'}),
    ('2026-01-11', '2026-01-11', set()), ('2026-01-01', '', set()),
])
def test_observed_use_outside_planned_window_is_review_not_date_rewrite(client, start, end, expected):
    response = compose(client, item(starts_on=start, ends_on=end))
    assert response.status_code == 200 and response.get_json()['field_errors'] == {}
    current = row(client)
    assert set(current['issues']) & {'channels_observation_before_start', 'channels_observation_after_end'} == expected
    assert current['channels_review']['starts_on'] == start and current['channels_review']['ends_on'] == end


def test_planned_route_without_observation_does_not_manufacture_actual_use():
    current = evaluate(item(route_state='planned', availability_state='planned', finding='unknown', observed_on='',
        reported_costs='', reported_performance='', starts_on='2099-01-01', ends_on='2099-01-02'))['discovery_review']['items'][0]
    assert not {'channels_observation_before_start', 'channels_observation_after_end', 'channels_observation_date_missing'} & set(current['issues'])


def test_another_route_cannot_supply_permission_or_evidence(client):
    _, complete = current_item(client)
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON, 'channels_register': {'items': [complete, {'id': 'other'}]}}})
    assert response.status_code == 200
    rows = response.get_json()['discovery_review']['items']
    other = next(entry for entry in rows if entry['id'] == 'other')
    assert other['channels_review']['access_status'] == 'unknown' and other['linked_evidence'] == []
    assert 'channels_access_unconfirmed' in other['issues'] and 'needs_evidence' in other['issues']


def test_unknown_conflict_with_explicit_observation_requires_own_dated_evidence_without_inferring_state():
    current = evaluate(item(conflict_state='unknown', conflict_observation='Reported disagreement', conflict_observed_on=''))['discovery_review']['items'][0]
    assert {'channels_conflict_observation_missing', 'channels_conflict_needs_evidence'} <= set(current['issues'])
    assert current['channels_review']['conflict_state'] == 'unknown'
    assert not {'channels_conflict_observed_reported', 'channels_conflict_mixed_reported'} & set(current['issues'])


def test_four_private_bindings_only_run_when_corresponding_structural_checks_run(client):
    _, proposed = current_item(client)
    result = compose(client, proposed).get_json()
    assert result['discovery_review']['items'][0]['issues'] == []
    private = saved().get_section('brain_context', {})
    assert len(private['applied_knowledge']) == 4
    assert 'applied_knowledge' not in str(result) and 'applied_concepts' not in str(result)
    assert evaluate({'id': 'blank'})['applied_concepts'] == []


def write(client, proposed, operation):
    body = {'inputs': {**COMMON, 'channels_register': {'items': [proposed]}}}
    return versioned_post(client, PATH + '/compose', json=body) if operation == 'compose' else versioned_put(client, PATH, json=body)


@pytest.mark.parametrize('strength,status', [('DIRECT', 'current'), ('BEHAVIORAL', 'current'), ('DESK_RESEARCH', 'weak'),
    ('AI_RESEARCH', 'weak'), ('INDIRECT', 'weak')])
def test_sources_keep_observation_quality_policy(client, strength, status):
    _, links = source(client, strength=strength)
    assert compose(client, item(evidence_links=links)).status_code == 200
    assert row(client)['evidence_status'] == status
    assert ('channels_observation_needs_evidence' in row(client)['issues']) is (status != 'current')


@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_source_changes_conflict_atomically_and_refresh_is_explicit(client, operation):
    evidence, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    before = snapshot()
    evidence.description = 'Changed channels observation or contact source'
    db.session.commit()
    response = write(client, proposed, operation)
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'linked_evidence'
    assert snapshot() == before and row(client)['evidence_status'] == 'changed'
    proposed['evidence_links'][0]['basis'] = FoundationEvidence.basis(evidence)
    assert write(client, proposed, operation).status_code == 200


@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_other_owner_other_venture_and_missing_source_cannot_be_linked(client, operation):
    from src.models.venture_record import VentureRecord
    assert compose(client).status_code == 200
    before = snapshot()
    other = VentureRecord(user_id=91, is_active=False)
    db.session.add(other)
    db.session.commit()
    for links in (source(client, user_id=92)[1], source(client, venture_id=other.id)[1], [{'id': 2147483647, 'basis': '0' * 64}]):
        assert write(client, item(evidence_links=links), operation).status_code == 400 and snapshot() == before


@pytest.mark.parametrize('patch', [
    {'id': True}, {'id': 'bad id'}, {'id': 'x' * 81}, {'title': 1}, {'title': 'x' * 2001}, {'extra_private': 'x'},
    {'finding': ''}, {'finding': 'verified'}, {'observed_on': '20260201'}, {'access_until': '2026-W01-1'},
    {'access_until': '2026-02-30'}, {'conflict_observed_on': '0000-01-01'}, {'evidence_links': None},
    {'evidence_links': [{'id': True, 'basis': '0' * 64}]}, {'evidence_links': [{'id': 2147483648, 'basis': '0' * 64}]},
    {'dependency_relation_ids': None}, {'dependency_relation_ids': [True]}, {'dependency_relation_ids': ['a', 'a']},
    {'dependency_relation_ids': ['a b']}, {'dependency_relation_ids': [str(i) for i in range(51)]},
    {'route_state': ''}, {'route_state': 'executed'}, {'route_state': None}, {'distribution_mode': 'email'},
    {'distribution_mode': ''}, {'distribution_mode': True}, {'access_status': 'approved'}, {'access_status': ''},
    {'access_status': True}, {'conflict_state': 'detected'}, {'conflict_state': ''}])
def test_strict_channels_schema_never_coerces_invalid_states_dates_or_references(patch):
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [item(**patch)]}, 'channels')


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('raw', ['invalid JSON', 'null', '[]', '"legacy"'])
def test_malformed_outer_inputs_block_read_success_and_both_writes(client, operation, raw):
    assert compose(client).status_code == 200
    saved().inputs_json = raw
    db.session.commit()
    before = snapshot()
    assert catalogue(client, 'channels_distribution')['last_result']['discovery_review']['malformed']
    assert write(client, item(), operation).status_code == 400 and snapshot() == before


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('bad', [None, {'items': [{'id': 'same'}, {'id': 'same'}]}, {'items': [item(access_status='approved')]}])
def test_malformed_saved_register_survives_omitted_writes_unchanged(client, operation, bad):
    assert compose(client).status_code == 200
    saved().set_section('inputs', {**COMMON, 'channels_register': bad})
    db.session.commit()
    before = snapshot()
    response = versioned_post(client, PATH + '/compose', json={'inputs': COMMON}) if operation == 'compose' else versioned_put(client, PATH, json={'inputs': COMMON})
    assert response.status_code == 400 and snapshot() == before


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('mode', ['omitted', 'echo', 'replacement'])
def test_legacy_raw_extras_remain_storage_only_and_preserve_json_types(client, monkeypatch, operation, mode):
    assert compose(client).status_code == 200
    extras = {'legacy_object': {'a': [None, False, 0]}, 'legacy_list': [], 'legacy_null': None, 'legacy_false': False, 'legacy_zero': 0}
    saved().set_section('inputs', {**saved().get_section('inputs', {}), **extras})
    db.session.commit()
    prior_register = saved().get_section('inputs', {})['channels_register']
    values = dict(catalogue(client, 'channels_distribution')['draft_inputs']) if mode != 'omitted' else dict(COMMON)
    if mode == 'replacement':
        extras.update(legacy_object=[], legacy_list=None, legacy_null=False, legacy_false=0, legacy_zero=None)
        values.update(extras)
    from src.data.venture_knowledge_catalog import VentureKnowledgeCatalog
    original = VentureKnowledgeCatalog.context_for
    captured = []
    def capture(component_id, domain, inputs):
        captured.append(inputs)
        return original(component_id, domain, inputs)
    monkeypatch.setattr(VentureKnowledgeCatalog, 'context_for', capture)
    response = versioned_post(client, PATH + '/compose', json={'inputs': values}) if operation == 'compose' else versioned_put(client, PATH, json={'inputs': values})
    assert response.status_code == 200
    current = saved().get_section('inputs', {})
    assert current['channels_register'] == prior_register
    for key, value in extras.items():
        assert current[key] == value and type(current[key]) is type(value)
    assert all(not set(extras) & set(inputs) for inputs in captured)

def connect(client, target='venture_identity', source_id='channels_distribution', identifier='context-one', kind='informed_by', venture_id=None):
    from tests.test_component_relations import relation, put
    proposed = relation(client, target=target, source=source_id, identifier=identifier, kind=kind, venture_id=venture_id)
    response = put(client, [proposed], source_id, venture_id=venture_id)
    assert response.status_code == 200, response.get_json()
    return proposed


@pytest.mark.parametrize('kind', ['informed_by', 'depends_on'])
def test_channels_brand_cycles_terminate_without_acknowledgment_pingpong(client, monkeypatch, kind):
    from tests.test_venture_brand import current_item as brand_item, compose as compose_brand
    from tests.test_component_relations import get
    _, brand = brand_item(client)
    _, channels = current_item(client)
    assert compose_brand(client, brand).status_code == compose(client, channels).status_code == 200
    connect(client, 'brand_narrative', kind=kind)
    channels['dependency_relation_ids'] = ['context-one']
    assert compose(client, channels).status_code == 200
    connect(client, 'channels_distribution', 'brand_narrative', identifier='back-link', kind=kind)
    brand['dependency_relation_ids'] = ['back-link']
    assert compose_brand(client, brand).status_code == 200
    connect(client, 'brand_narrative', kind=kind)
    connect(client, 'channels_distribution', 'brand_narrative', identifier='back-link', kind=kind)
    original = Service._relations_graph
    depth = [0, 0]
    def capture(user_id, venture_id, *args, **kwargs):
        depth[0] += 1
        depth[1] = max(depth[1], depth[0])
        try:
            return original(user_id, venture_id, *args, **kwargs)
        finally:
            depth[0] -= 1
    monkeypatch.setattr(Service, '_relations_graph', capture)
    before = {record.id: (record.inputs_json, record.dependencies_json, record.version, record.version_history_json)
              for record in VentureComponentRecord.query.all()}
    bases = {key: get(client, key).get_json()['relations'][0]['current_basis'] for key in ('brand_narrative', 'channels_distribution')}
    for _ in range(2):
        current = row(client)['dependency_review']['items'][0]
        assert current['status'] == ('current' if kind == 'informed_by' else 'needs_review')
        assert ('dependency_cycle' in current['issues']) is (kind == 'depends_on')
        for key, value in bases.items():
            assert get(client, key).get_json()['relations'][0]['current_basis'] == value
    assert depth[1] == 1
    assert {record.id: (record.inputs_json, record.dependencies_json, record.version, record.version_history_json)
            for record in VentureComponentRecord.query.all()} == before


def test_dependency_id_is_source_component_scoped(client):
    assert compose(client).status_code == 200
    connect(client, source_id='brand_narrative', identifier='same')
    proposed = item(dependency_relation_ids=['same'])
    assert compose(client, proposed).status_code == 400
    connect(client, target='purpose_mission_vision', identifier='same')
    assert compose(client, proposed).status_code == 200
    channels = Service._component_dependency_snapshot(91, None, 'channels_distribution')['dependency_options'][0]
    brand = Service._component_dependency_snapshot(91, None, 'brand_narrative')['dependency_options'][0]
    assert channels['target_component_id'] == 'purpose_mission_vision' and brand['target_component_id'] == 'venture_identity'


def test_dependency_ids_do_not_cross_owned_ventures_or_owners(client, monkeypatch):
    from src.models.venture import Venture
    assert compose(client).status_code == 200
    other = Venture(user_id=91, venture_name='Other owned venture')
    foreign = Venture(user_id=92, venture_name='Private other owner')
    db.session.add_all([other, foreign])
    db.session.commit()
    Service.catalogue(91, other.id)
    connect(client, venture_id=other.id, identifier='other-scope')
    before = snapshot()
    assert compose(client, item(dependency_relation_ids=['other-scope'])).status_code == 400 and snapshot() == before
    assert client.get(PATH + '/connections', query_string={'venture_id': foreign.id}).status_code == 404
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=92), None, None, 200))
    schema = next(field for field in catalogue(client, 'channels_distribution')['inputs'] if field['key'] == 'channels_register')
    assert schema['dependency_options'] == []
    assert compose(client, item(dependency_relation_ids=['other-scope'])).status_code == 400


def test_deleted_canonical_connection_remains_visible_until_explicit_repair(client):
    from tests.test_component_relations import put
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client)
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200
    assert put(client, [], 'channels_distribution').status_code == 200
    before = snapshot()
    assert row(client)['dependency_review']['items'][0]['status'] == 'unavailable'
    for operation in ('compose', 'record'):
        assert write(client, proposed, operation).status_code == 400 and snapshot() == before
    proposed['dependency_relation_ids'] = []
    assert compose(client, proposed).status_code == 200


def test_base_only_pass_does_not_recurse_into_graph(client, monkeypatch):
    assert compose(client).status_code == 200
    def forbidden(*_args, **_kwargs):
        raise AssertionError('Recursive graph construction')
    monkeypatch.setattr(Service, '_relations_graph', forbidden)
    result = Service._discovery_evaluation(91, None, 'channels_distribution', {**COMMON,
        'channels_register': {'items': [item(dependency_relation_ids=['missing'])]}}, include_dependencies=False)
    assert 'dependency_unavailable' in result['discovery_review']['items'][0]['issues']


@pytest.mark.parametrize('change', ['contact_clock', 'source_clock'])
def test_live_expiry_reaches_acknowledged_dependents_without_record_mutation(client, monkeypatch, change):
    from tests.test_component_relations import get
    evidence, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    assert versioned_post(client, '/api/v1/venture-builder/components/venture_identity/compose', json={'inputs': COMMON}).status_code == 200
    connect(client, target='channels_distribution', source_id='venture_identity')
    assert get(client, 'venture_identity').get_json()['relations'][0]['status'] == 'current'
    before = {record.id: (record.inputs_json, record.dependencies_json, record.version, record.version_history_json)
              for record in VentureComponentRecord.query.all()}
    basis = get(client, 'venture_identity').get_json()['relations'][0]['current_basis']
    if change == 'contact_clock':
        monkeypatch.setattr('src.services.venture_discovery.utc_today', lambda: datetime.now(timezone.utc).date() + timedelta(days=46))
    else:
        future = datetime.now(timezone.utc) + timedelta(days=31)
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return future.astimezone(tz) if tz else future.replace(tzinfo=None)
        monkeypatch.setattr('src.services.foundation_evidence.datetime', Clock)
    current = row(client)
    assert current['channels_review']['access_status'] == 'reported_basis'
    assert ('channels_access_expired' in current['issues']) if change == 'contact_clock' else current['evidence_status'] == 'stale'
    connection = get(client, 'venture_identity').get_json()['relations'][0]
    assert connection['current_basis'] == basis and 'target_review_needed' in connection['issues']
    assert {record.id: (record.inputs_json, record.dependencies_json, record.version, record.version_history_json)
            for record in VentureComponentRecord.query.all()} == before


@pytest.mark.parametrize('change', ['withdrawn', 'clock', 'source'])
def test_linked_brand_permission_and_evidence_conditions_propagate_without_rewriting_channels(client, monkeypatch, change):
    from tests.test_venture_brand import current_item as brand_item, compose as compose_brand
    evidence, brand = brand_item(client, permission_until=(datetime.now(timezone.utc) + timedelta(days=2)).date().isoformat())
    assert compose_brand(client, brand).status_code == 200
    _, channels = current_item(client)
    assert compose(client, channels).status_code == 200
    connect(client, target='brand_narrative')
    channels['dependency_relation_ids'] = ['context-one']
    assert compose(client, channels).status_code == 200
    assert row(client)['dependency_review']['items'][0]['status'] == 'current'
    before = snapshot()
    if change == 'withdrawn':
        brand['permission_status'] = 'withdrawn'
        assert compose_brand(client, brand).status_code == 200
    elif change == 'clock':
        monkeypatch.setattr('src.services.venture_discovery.utc_today', lambda: datetime.now(timezone.utc).date() + timedelta(days=3))
    else:
        evidence.description = 'Changed brand source'
        db.session.commit()
    current = row(client)
    assert current['evidence_status'] == 'current' and current['dependency_review']['items'][0]['status'] == 'needs_review'
    assert snapshot() == before and current['channels_review']['connection_authorized'] is False


@pytest.mark.parametrize('component', ['customer_system', 'problem_opportunity'])
def test_customer_and_deeper_problem_facts_propagate_without_channels_rewrite(client, component):
    from tests.test_venture_value import customer_chain
    customer_chain(client)
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client, target='customer_system')
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200
    assert row(client)['dependency_review']['items'][0]['status'] == 'current'
    before = snapshot()
    values = catalogue(client, component)['draft_inputs']
    values['current_state'] = 'Changed underlying context'
    assert versioned_put(client, '/api/v1/venture-builder/components/' + component, json={'inputs': values}).status_code == 200
    assert row(client)['dependency_review']['items'][0]['status'] == 'needs_review'
    assert snapshot() == before


def test_connection_edit_fences_older_channels_draft(client):
    assert compose(client).status_code == 200
    old = saved().version
    connect(client)
    before = snapshot()
    for response in (client.post(PATH + '/compose', json={'base_version': old, 'inputs': COMMON}),
                     client.put(PATH, json={'base_version': old, 'inputs': COMMON})):
        assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'component'
        assert snapshot() == before


def test_channels_does_not_touch_existing_consents_actions_connections_ledger_or_smtp(client, monkeypatch):
    from sqlalchemy import text
    from src.models.credits import CreditAccount, CreditLedgerEntry
    from src.models.data_consent_log import DataConsentLog
    from src.models.external_connection import ExternalConnection
    from src.models.user_action import UserAction
    from src.services.email_smtp_executor import EmailSmtpExecutor
    from src.services.action_execution_policy import ActionExecutionPolicyService
    account = CreditAccount(user_id=91, balance=37, monthly_cap=90, monthly_spend=13)
    db.session.add(account)
    db.session.flush()
    db.session.add_all([
        CreditLedgerEntry(user_id=91, account_id=account.id, action_type='synthetic_prior_action', category='RESEARCH',
                          billed_credits=13, balance_after=37, actual_cost_eur=0.52, status='CHARGED'),
        DataConsentLog(user_id=91, data_category='EXTERNAL_OUTREACH', consent_given=False, context={'reason': 'Synthetic withdrawal'}),
        DataConsentLog(user_id=91, data_category='ACCOUNT_CONNECTION', consent_given=False),
        ExternalConnection(user_id=91, platform='EMAIL', permission_level='READ_ONLY', connection_status='ACTIVE',
                           external_account_email='synthetic@example.invalid'),
        UserAction(user_id=91, action_type='SEND_OUTREACH', approval_status='APPROVED', source='synthetic_test',
                   action_data={'recipient_email': 'recipient@example.invalid'}, audit_trail=[{'event': 'synthetic_prior_state'}]),
    ])
    db.session.commit()
    tables = [table for table in db.metadata.sorted_tables if any(term in table.name for term in ('credit', 'payment', 'billing', 'consent', 'action', 'connection', 'outreach'))]
    before = {table.name: list(db.session.execute(text('SELECT * FROM "' + table.name + '"'))) for table in tables}
    def forbidden(*_args, **_kwargs):
        raise AssertionError('A channels record must not execute, grant consent or contact an external service')
    import requests
    monkeypatch.setattr(requests.sessions.Session, 'request', forbidden)
    monkeypatch.setattr(EmailSmtpExecutor, 'execute', forbidden)
    monkeypatch.setattr(ActionExecutionPolicyService, 'evaluate', forbidden)
    monkeypatch.setattr('src.models.data_consent_log.record_consent', forbidden)
    monkeypatch.setattr(ExternalConnection, 'activate', forbidden)
    monkeypatch.setattr(ExternalConnection, 'revoke', forbidden)
    monkeypatch.setattr(UserAction, 'transition', forbidden)
    assert compose(client, item(conflict_state='observed', conflict_observation='Reported condition', conflict_observed_on='2026-01-11')).status_code == 200
    assert {table.name: list(db.session.execute(text('SELECT * FROM "' + table.name + '"'))) for table in tables} == before
    assert row(client)['channels_review']['connection_authorized'] is False


def test_progressive_schema_has_five_groups_and_all_original_fields(client):
    schema = next(field for field in catalogue(client, 'channels_distribution')['inputs'] if field['key'] == 'channels_register')
    assert schema['register_type'] == 'channels' and len(schema['sections']) == 5
    keys = [field['key'] for section in schema['sections'] for field in section['fields']]
    assert len(keys) == len(set(keys)) and set(ORIGINAL) <= set(keys)
    assert schema['dependency_options'] == [] and schema['dependency_connections_writable'] is True


def test_private_headers_cover_success_validation_conflict_and_unauthorized(client, monkeypatch):
    responses = [compose(client), client.get('/api/v1/venture-builder/components'),
        compose(client, item(access_status='approved')), client.put(PATH, json={'base_version': 1, 'inputs': {}})]
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (None, None, {'error': 'Unauthorized'}, 401))
    responses.append(client.get('/api/v1/venture-builder/components'))
    assert [response.status_code for response in responses] == [200, 200, 400, 409, 401]
    for response in responses:
        assert response.headers['Cache-Control'] == 'private, no-store' and response.headers['Referrer-Policy'] == 'no-referrer'


@pytest.mark.parametrize('field', ['current_state', 'desired_state', 'accountable_owner', 'key_assumption'])
def test_acknowledged_channel_with_missing_common_context_still_requests_review(client, field):
    from tests.test_component_relations import get
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    values = dict(catalogue(client, 'channels_distribution')['draft_inputs'])
    values[field] = ''
    assert versioned_put(client, PATH, json={'inputs': values}).status_code == 200
    review = catalogue(client, 'channels_distribution')['last_result']
    assert review['missing_inputs'] and review['discovery_review']['items'][0]['issues'] == []
    connect(client, source_id='venture_identity', target='channels_distribution')
    before = {record.id: (record.inputs_json, record.outputs_json, record.dependencies_json, record.version, record.version_history_json)
              for record in VentureComponentRecord.query.all()}
    relation = get(client, 'venture_identity').get_json()['relations'][0]
    assert relation['reviewed_basis'] == relation['current_basis'] and 'target_review_needed' in relation['issues']
    assert {record.id: (record.inputs_json, record.outputs_json, record.dependencies_json, record.version, record.version_history_json)
            for record in VentureComponentRecord.query.all()} == before


@pytest.mark.parametrize('change', ['withdrawn', 'clock', 'source'])
def test_marketing_access_conditions_propagate_without_inheriting_contact_rights(client, monkeypatch, change):
    from tests.test_venture_marketing import current_item as marketing_item, compose as compose_marketing
    evidence, marketing = marketing_item(client, contact_until=(datetime.now(timezone.utc) + timedelta(days=2)).date().isoformat())
    assert compose_marketing(client, marketing).status_code == 200
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client, target='marketing_demand')
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200
    assert row(client)['dependency_review']['items'][0]['status'] == 'current'
    before = snapshot()
    if change == 'withdrawn':
        marketing['contact_status'] = 'withdrawn'
        assert compose_marketing(client, marketing).status_code == 200
    elif change == 'clock':
        monkeypatch.setattr('src.services.venture_discovery.utc_today', lambda: datetime.now(timezone.utc).date() + timedelta(days=3))
    else:
        evidence.description = 'Changed upstream marketing source'
        db.session.commit()
    current = row(client)
    assert current['evidence_status'] == 'current' and current['dependency_review']['items'][0]['status'] == 'needs_review'
    assert current['channels_review']['access_status'] == 'reported_basis' and snapshot() == before


@pytest.mark.parametrize('change', ['source', 'current_state', 'key_assumption', 'excluded'])
def test_business_model_context_and_sources_propagate_without_channel_write(client, change):
    from tests.test_venture_business_model import chain, compose as compose_model
    *_, model_source, model = chain(client)
    assert compose_model(client, model).status_code == 200
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client, target='business_model')
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200
    assert row(client)['dependency_review']['items'][0]['status'] == 'current'
    before = snapshot()
    if change == 'source':
        model_source.description = 'Changed upstream business arrangement source'
        db.session.commit()
    elif change == 'excluded':
        assert versioned_put(client, '/api/v1/venture-builder/components/business_model', json={'applicability': 'not_applicable', 'current_state': 'Explicit synthetic exclusion'}).status_code == 200
    else:
        values = dict(catalogue(client, 'business_model')['draft_inputs'])
        values[change] = 'Changed reported business context'
        assert versioned_put(client, '/api/v1/venture-builder/components/business_model', json={'inputs': values}).status_code == 200
    assert row(client)['dependency_review']['items'][0]['status'] == 'needs_review' and row(client)['evidence_status'] == 'current'
    assert snapshot() == before


def test_cost_and_performance_prose_does_not_change_existing_decimal_scenario(client):
    from tests.test_venture_economic_register import SCENARIO
    economic_path = '/api/v1/venture-builder/components/economic_model'
    assert versioned_post(client, economic_path + '/compose', json={'inputs': {**COMMON, **SCENARIO}}).status_code == 200
    economic = VentureComponentRecord.query.filter_by(user_id=91, component_id='economic_model', venture_id=None).one()
    before = economic.inputs_json, economic.outputs_json, economic.version, economic.version_history_json
    result = compose(client, item(planned_costs='USD 99999999999', reported_costs='EUR 1200', cost_scope='Intentionally different scopes',
        channel_economics='100/0', channel_performance='Guaranteed sales')).get_json()
    assert result['calculated_metrics'] == {}
    assert (economic.inputs_json, economic.outputs_json, economic.version, economic.version_history_json) == before
    assert catalogue(client, 'economic_model')['last_result']['calculated_metrics']['monthly_operating_result'] == '200'


@pytest.mark.parametrize('stage', ['active', 'deprecating', 'retired'])
def test_retired_offering_remains_reviewable_after_explicit_connection_acknowledgement(client, stage):
    from tests.test_component_relations import get
    from tests.test_venture_offering import chain, compose as compose_offering
    *_, offering = chain(client)
    offering.update(lifecycle_stage=stage, retirement_on='2099-01-01' if stage == 'deprecating' else '2026-01-11', transition_plan='Founder-reported transition plan')
    assert compose_offering(client, offering).status_code == 200
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client, target='offering_portfolio')
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200
    before = {record.id: (record.inputs_json, record.outputs_json, record.version, record.version_history_json)
              for record in VentureComponentRecord.query.all()}
    current = row(client)
    assert current['dependency_review']['items'][0]['status'] == ('current' if stage == 'active' else 'needs_review')
    relation = get(client, 'channels_distribution').get_json()['relations'][0]
    assert relation['reviewed_basis'] == relation['current_basis']
    assert ('target_review_needed' in relation['issues']) is (stage != 'active')
    assert current['evidence_status'] == 'current' and current['channels_review']['route_state'] == 'active'
    assert {record.id: (record.inputs_json, record.outputs_json, record.version, record.version_history_json)
            for record in VentureComponentRecord.query.all()} == before


@pytest.mark.parametrize('bad', [None, {'items': 'legacy'}, {'items': [{'id': 'offer', 'lifecycle_stage': 'invented'}]}])
def test_malformed_offering_lifecycle_is_not_repaired_or_treated_as_current(client, bad):
    from tests.test_venture_offering import chain, compose as compose_offering, saved as saved_offering
    *_, offering = chain(client)
    assert compose_offering(client, offering).status_code == 200
    target = saved_offering()
    target.set_section('inputs', {**COMMON, 'offering_register': bad})
    db.session.commit()
    before = target.inputs_json, target.version, target.version_history_json
    assert 'offering_portfolio' in Service._relation_live_attention(91, None, [target])
    assert (target.inputs_json, target.version, target.version_history_json) == before


def test_optional_conflict_plan_is_distinct_from_date_only_report_and_bounds_remain_strict():
    planned = evaluate(item(conflict_state='unknown', conflict_observation='', conflict_observed_on=''))['discovery_review']['items'][0]
    dated = evaluate(item(conflict_state='unknown', conflict_observation='', conflict_observed_on='2026-01-11'))['discovery_review']['items'][0]
    assert 'channels_conflict_observation_missing' not in planned['issues']
    assert {'channels_conflict_observation_missing', 'channels_conflict_needs_evidence'} <= set(dated['issues'])
    assert dated['channels_review']['conflict_state'] == 'unknown'
    assert len(validate_register({'items': [{'id': str(index)} for index in range(50)]}, 'channels')['items']) == 50
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': str(index)} for index in range(51)]}, 'channels')
    links = [{'id': index + 1, 'basis': '0' * 64} for index in range(20)]
    assert len(validate_register({'items': [item(evidence_links=links)]}, 'channels')['items'][0]['evidence_links']) == 20
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [item(evidence_links=links + [{'id': 21, 'basis': '0' * 64}])]}, 'channels')
