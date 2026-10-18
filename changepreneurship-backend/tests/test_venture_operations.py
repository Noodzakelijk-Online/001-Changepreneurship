"""Operational descriptions and calculations never dispatch or reserve work."""
from types import SimpleNamespace
import pytest
from src.data.discovery_fields import TEXT_FIELDS
from src.services.venture_discovery import evaluate_discovery
from tests.test_venture_discovery import COMMON
from tests.venture_builder_client import versioned_post

ORIGINAL = ('production', 'service_delivery', 'fulfilment', 'scheduling', 'capacity', 'demand_planning',
    'resource_planning', 'work_allocation', 'facilities', 'equipment', 'maintenance', 'inventory', 'logistics',
    'delivery_confirmation', 'operational_controls', 'exception_handling', 'operational_documentation',
    'productivity', 'cost_control', 'operational_performance', 'continuous_improvement')
PATH = '/api/v1/venture-builder/components/operations_delivery'

@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))

def test_twenty_one_original_topics_are_distinct():
    assert len(ORIGINAL) == 21 and set(ORIGINAL) <= TEXT_FIELDS.get('operations', set())

def test_partial_operations_draft_is_not_execution(client):
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'operations_register': {'items': [{'id': 'draft'}]}}})
    assert response.status_code == 200
    review = response.get_json()['discovery_review']['items'][0]['operations_review']
    assert review['delivery_executed'] is review['resource_reserved'] is False

def test_declared_capacity_shortfall_is_exact_and_not_delivery():
    result = evaluate_discovery({**COMMON, 'operations_register': {'items': [{'id': 'plan',
        'work_scope': 'Packaging', 'output_unit': 'boxes', 'resource_scope': 'Team A',
        'reporting_window': 'January', 'demand_basis': 'Declared plan', 'planning_assumptions': 'Same scope',
        'demand_units': '120.5', 'capacity_units': '100'}]}}, 'operations')
    review = result['discovery_review']['items'][0]['operations_review']
    assert review['quantities']['planned_shortfall_units'] == '20.5'
    assert review['quantities']['planned_load_percent'] == '120.50'
    assert review['delivery_state'] == 'unknown' and review['delivery_executed'] is False

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP, localcontext
from src.data.discovery_fields import OPERATIONS_CHOICES, OPERATIONS_QUANTITIES, OPERATIONS_DATES
from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord
from src.services.venture_architecture_service import VentureArchitectureService as Service
from src.services.venture_discovery import validate_register, DiscoveryRegisterError
from src.services.foundation_evidence import FoundationEvidence
from tests.venture_builder_client import versioned_put
from tests.test_venture_discovery import source
from tests.test_venture_value import catalogue

FLAGS = ('delivery_executed', 'resource_reserved', 'inventory_updated', 'automation_authorized')
EVENTS = ('resource_observed_on', 'delivery_on', 'acceptance_on', 'maintenance_on', 'control_observed_on', 'improvement_on')

def item(**changes):
    ordinary = TEXT_FIELDS['operations'] - set(OPERATIONS_CHOICES) - set(OPERATIONS_DATES) - set(OPERATIONS_QUANTITIES) - {'id', 'finding', 'finding_reason'}
    return {**{key: 'Declared ' + key for key in ordinary}, **{key: 'unknown' for key in OPERATIONS_CHOICES},
        **{key: '' for key in OPERATIONS_DATES}, **{key: '' for key in OPERATIONS_QUANTITIES},
        'id': 'operation-one', 'title': 'One operational arrangement', 'record_type': 'arrangement',
        'resource_state': 'reported_available', 'delivery_state': 'reported_delivered', 'acceptance_state': 'reported_accepted',
        'maintenance_state': 'reported_completed', 'control_state': 'reported_tested', 'improvement_state': 'reported_result',
        **{key: '2026-01-11' for key in EVENTS}, 'starts_on': '2026-01-01', 'ends_on': '2099-01-01',
        'maintenance_due_on': '2099-01-01', 'observed_on': '2026-01-11', 'review_on': '2099-01-01',
        'finding': 'supports', 'finding_reason': 'Reported findings with declared limits', 'evidence_links': [],
        'dependency_relation_ids': [], **changes}

def plan(**changes):
    return {'id': 'plan', 'title': 'Proposed arrangement', 'record_type': 'arrangement', 'accountable_party': 'Owner',
        'work_scope': 'Packaging', 'output_unit': 'boxes', 'recipient': 'Recipient', 'review_on': '2099-01-01', **changes}

def compose(client, proposed=None):
    return versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'operations_register': {'items': [item() if proposed is None else proposed]}}})

def saved():
    return VentureComponentRecord.query.filter_by(user_id=91, venture_id=None, component_id='operations_delivery').one()

def current_item(client, **changes):
    evidence, links = source(client)
    return evidence, item(evidence_links=links, **changes)

def row(client):
    return catalogue(client, 'operations_delivery')['last_result']['discovery_review']['items'][0]

def evaluate(proposed, **kwargs):
    return evaluate_discovery({**COMMON, 'operations_register': {'items': [proposed]}}, 'operations', **kwargs)

def snapshot():
    record = saved()
    return record.inputs_json, record.dependencies_json, record.outputs_json, record.version, record.version_history_json

def write(client, proposed, operation):
    body = {'inputs': {**COMMON, 'operations_register': {'items': [proposed]}}}
    return versioned_post(client, PATH + '/compose', json=body) if operation == 'compose' else versioned_put(client, PATH, json=body)

def quantities(**changes):
    return plan(resource_scope='Team A', reporting_window='January 2026', demand_basis='Reported orders, not a prediction',
        planning_assumptions='Identical output/work/resource scope and period', measurement_method='Recorded output and hours',
        observation_limits='Limited sample, no quality measurement', observed_on='2026-01-11',
        finding='supports', finding_reason='Reported observation', **changes)

def test_private_bindings_and_exact_review_are_bounded(client):
    _, proposed = current_item(client)
    response = compose(client, proposed)
    assert response.status_code == 200 and row(client)['issues'] == []
    assert set(saved().get_section('brain_context', {})['applied_concepts']) == {'capacity', 'capacity_planning', 'demand_planning', 'productivity'}
    review = row(client)['operations_review']
    assert len(review) == 46 and len(review['quantities']) == 7
    assert review['demand_basis'] == proposed['demand_basis'] and review['planning_assumptions'] == proposed['planning_assumptions']
    assert review['finding'] == proposed['finding']
    assert all(review[key] is False for key in FLAGS)
    assert 'applied_knowledge' not in str(response.get_json())

@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_original_topics_roundtrip_individually(client, operation):
    proposed = item(**{key: 'Distinct ' + key for key in ORIGINAL})
    assert write(client, proposed, operation).status_code == 200
    stored = saved().get_section('inputs', {})['operations_register']['items'][0]
    assert {key: stored[key] for key in ORIGINAL} == {key: 'Distinct ' + key for key in ORIGINAL}

@pytest.mark.parametrize('field', OPERATIONS_QUANTITIES)
@pytest.mark.parametrize('bad', [True, 1, None, '-1', '+1', 'NaN', 'Infinity', '1e2', '1,000', '01', '00.1', '.5', '1.',
    '١', ' 1', '1 ', '1000000000000000.000001', '0.1234567', '1' * 41])
def test_noncanonical_or_unbounded_quantities_rejected(field, bad):
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [plan(**{field: bad})]}, 'operations')

@pytest.mark.parametrize('demand,capacity,shortfall,load', [
    ('0', '1', '0', '0.00'), ('0', '0', '0', None), ('2.000001', '2', '0.000001', '100.00'),
    ('1', '8', '0', '12.50'), ('1', '32', '0', '3.13'), ('1000000000000000', '0.000001', '999999999999999.999999', '100000000000000000000000.00')])
def test_planned_metrics_use_decimal_scope_and_round_half_up(demand, capacity, shortfall, load):
    result = evaluate(quantities(demand_units=demand, capacity_units=capacity))['discovery_review']['items'][0]
    calculation = result['operations_review']['quantities']
    assert calculation['planned_shortfall_units'] == shortfall and calculation['planned_load_percent'] == load
    assert calculation['planning_status'] == ('needs_review' if Decimal(capacity) == 0 else 'calculated')
    assert ('operations_capacity_zero' in result['issues']) is (Decimal(capacity) == 0)

@pytest.mark.parametrize('field', ['work_scope', 'output_unit', 'resource_scope', 'reporting_window', 'demand_basis', 'planning_assumptions', 'demand_units', 'capacity_units'])
def test_incomplete_scope_or_one_missing_amount_suppresses_planning_metrics(field):
    proposed = quantities(demand_units='50', capacity_units='10')
    proposed[field] = ''
    calculation = evaluate(proposed)['discovery_review']['items'][0]['operations_review']['quantities']
    assert calculation['planning_status'] == 'needs_input'
    assert calculation['planned_shortfall_units'] is calculation['planned_load_percent'] is None

@pytest.mark.parametrize('output,hours,expected', [('0', '2', '0.00'), ('1', '8', '0.13'), ('2.5', '0.5', '5.00'), ('1000000000000000', '0.000001', '1000000000000000000000.00')])
def test_observed_output_per_hour_requires_own_current_source(client, output, hours, expected):
    _, links = source(client)
    proposed = quantities(observed_output_units=output, observed_work_hours=hours, evidence_links=links)
    assert compose(client, proposed).status_code == 200
    calculation = row(client)['operations_review']['quantities']
    assert calculation['observed_status'] == 'calculated' and calculation['observed_output_per_hour'] == expected
    assert row(client)['operations_review']['delivery_state'] == 'unknown'

def test_zero_hours_is_preserved_blocked_not_infinity(client):
    assert compose(client, quantities(observed_output_units='0', observed_work_hours='0')).status_code == 200
    current = row(client)
    assert current['operations_review']['quantities']['observed_output_per_hour'] is None
    assert current['operations_review']['quantities']['values']['observed_work_hours'] == '0'
    assert current['field_errors']['observed_work_hours']

def test_numeric_observation_does_not_inherit_another_records_evidence(client):
    _, links = source(client)
    first = quantities(observed_output_units='10', observed_work_hours='2', evidence_links=links)
    second = {**first, 'id': 'other', 'evidence_links': []}
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON, 'operations_register': {'items': [first, second]}}})
    rows = response.get_json()['discovery_review']['items']
    assert rows[0]['operations_review']['quantities']['observed_output_per_hour'] == '5.00'
    assert rows[1]['operations_review']['quantities']['observed_output_per_hour'] is None
    assert rows[1]['operations_review']['quantities']['observed_status'] == 'needs_review'

@pytest.mark.parametrize('axis,state', [(key, state) for key, states in OPERATIONS_CHOICES.items() for state in states])
def test_reported_axes_stay_independent(axis, state):
    current = evaluate(plan(**{axis: state}))['discovery_review']['items'][0]['operations_review']
    assert current[axis] == state
    assert all(current[key] == ('arrangement' if key == 'record_type' else 'unknown') for key in OPERATIONS_CHOICES if key != axis)
    assert all(current[key] is False for key in FLAGS)

@pytest.mark.parametrize('axis', list(OPERATIONS_CHOICES))
@pytest.mark.parametrize('bad', ['', 'approved', None, True])
def test_bad_states_are_not_coerced(axis, bad):
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [plan(**{axis: bad})]}, 'operations')

AUXILIARY_CONTEXT = {
    'resource_context_missing': ('resource_scope', 'resource_owner', 'resource_limits', 'inventory', 'logistics', 'equipment'),
    'planning_context_missing': ('planning_assumptions', 'reporting_window', 'scheduling'),
    'demand_context_missing': ('demand_basis', 'demand_planning'),
    'delivery_context_missing': ('delivery_scope', 'delivery_owner', 'delivery_confirmation'),
    'acceptance_context_missing': ('acceptance_criteria', 'acceptance_party', 'acceptance_scope'),
    'maintenance_context_missing': ('maintenance_scope', 'maintenance_owner', 'maintenance_plan'),
    'control_context_missing': ('control_scope', 'control_owner', 'control_method', 'control_condition'),
    'improvement_context_missing': ('proposed_change', 'expected_effect', 'change_owner', 'rollback_plan'),
    'exception_context_missing': ('exception_trigger', 'response_plan', 'response_owner'),
    'documentation_context_missing': ('document_reference', 'version_label'),
    'measurement_context_missing': ('measurement_method', 'observation_limits'),
}
@pytest.mark.parametrize('issue,field', [(issue, field) for issue, fields in AUXILIARY_CONTEXT.items() for field in fields])
def test_auxiliary_planning_fields_activate_context_without_inventing_events(issue, field):
    current = evaluate({'id': 'draft', field: 'Declared plan'})['discovery_review']['items'][0]
    assert 'operations_' + issue in current['issues']
    assert 'operations_observation_context_missing' not in current['issues']
    assert 'operations_observation_needs_evidence' not in current['issues']

@pytest.mark.parametrize('prefix,date_field', [('resource', 'resource_observed_on'), ('delivery', 'delivery_on'),
    ('acceptance', 'acceptance_on'), ('maintenance', 'maintenance_on'), ('control', 'control_observed_on'), ('improvement', 'improvement_on')])
@pytest.mark.parametrize('variant', ['text', 'date'])
def test_unknown_state_actual_observations_activate_own_domain(prefix, date_field, variant):
    patch = {prefix + '_observation': 'Actual report'} if variant == 'text' else {date_field: '2026-01-11'}
    current = evaluate({'id': 'draft', **patch})['discovery_review']['items'][0]
    assert 'operations_' + prefix + '_context_missing' in current['issues']
    assert 'operations_observation_needs_evidence' in current['issues']
    assert current['operations_review'][prefix + '_state'] == 'unknown'

@pytest.mark.parametrize('field', OPERATIONS_DATES)
@pytest.mark.parametrize('bad', ['20260101', '2026-W01-1', '2026-02-30', '0000-01-01'])
def test_calendar_dates_strict(field, bad):
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [plan(**{field: bad})]}, 'operations')

@pytest.mark.parametrize('field', EVENTS)
def test_future_events_and_review_chronology_are_blocked_drafts(client, field):
    assert compose(client, item(**{field: '2099-01-01'})).status_code == 200
    assert row(client)['field_errors'][field]
    assert compose(client, item(**{field: '2026-01-12', 'review_on': '2026-01-11'})).status_code == 200
    assert row(client)['field_errors']['review_on']

@pytest.mark.parametrize('offset', [-1, 0, 1])
def test_due_and_period_boundaries_do_not_change_states(offset):
    today = date(2026, 1, 20)
    threshold = (today + timedelta(days=offset)).isoformat()
    current = evaluate(plan(ends_on=threshold, maintenance_due_on=threshold, review_on=threshold), today=today)['discovery_review']['items'][0]
    assert current['operations_review']['period_ended'] is (offset <= 0)
    assert current['operations_review']['review_due'] is (offset <= 0)
    assert ('operations_maintenance_due' in current['issues']) is (offset <= 0)
    assert current['operations_review']['maintenance_state'] == 'unknown'

@pytest.mark.parametrize('strength,status', [('DIRECT', 'current'), ('BEHAVIORAL', 'current'), ('DESK_RESEARCH', 'weak'),
    ('AI_RESEARCH', 'weak'), ('INDIRECT', 'weak')])
def test_sources_keep_observation_quality_policy(client, strength, status):
    _, links = source(client, strength=strength)
    assert compose(client, item(evidence_links=links)).status_code == 200
    assert row(client)['evidence_status'] == status
    assert ('operations_observation_needs_evidence' in row(client)['issues']) is (status != 'current')


@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_source_changes_conflict_atomically_and_refresh_is_explicit(client, operation):
    evidence, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    before = snapshot()
    evidence.description = 'Changed operational observation source'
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


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('raw', ['invalid JSON', 'null', '[]', '"legacy"'])
def test_malformed_outer_inputs_block_read_success_and_both_writes(client, operation, raw):
    assert compose(client).status_code == 200
    saved().inputs_json = raw
    db.session.commit()
    before = snapshot()
    assert catalogue(client, 'operations_delivery')['last_result']['discovery_review']['malformed']
    assert write(client, item(), operation).status_code == 400 and snapshot() == before


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('bad', [None, {'items': [{'id': 'same'}, {'id': 'same'}]}, {'items': [item(delivery_state='approved')]}])
def test_malformed_saved_register_survives_omitted_writes_unchanged(client, operation, bad):
    assert compose(client).status_code == 200
    saved().set_section('inputs', {**COMMON, 'operations_register': bad})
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
    prior_register = saved().get_section('inputs', {})['operations_register']
    values = dict(catalogue(client, 'operations_delivery')['draft_inputs']) if mode != 'omitted' else dict(COMMON)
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
    assert current['operations_register'] == prior_register
    for key, value in extras.items():
        assert current[key] == value and type(current[key]) is type(value)
    assert all(not set(extras) & set(inputs) for inputs in captured)

def connect(client, target='venture_identity', source_id='operations_delivery', identifier='context-one', kind='informed_by', venture_id=None):
    from tests.test_component_relations import relation, put
    proposed = relation(client, target=target, source=source_id, identifier=identifier, kind=kind, venture_id=venture_id)
    response = put(client, [proposed], source_id, venture_id=venture_id)
    assert response.status_code == 200, response.get_json()
    return proposed


def test_dependency_id_is_source_component_scoped(client):
    assert compose(client).status_code == 200
    connect(client, source_id='brand_narrative', identifier='same')
    proposed = item(dependency_relation_ids=['same'])
    assert compose(client, proposed).status_code == 400
    connect(client, target='purpose_mission_vision', identifier='same')
    assert compose(client, proposed).status_code == 200
    sales = Service._component_dependency_snapshot(91, None, 'operations_delivery')['dependency_options'][0]
    brand = Service._component_dependency_snapshot(91, None, 'brand_narrative')['dependency_options'][0]
    assert sales['target_component_id'] == 'purpose_mission_vision' and brand['target_component_id'] == 'venture_identity'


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
    schema = next(field for field in catalogue(client, 'operations_delivery')['inputs'] if field['key'] == 'operations_register')
    assert schema['dependency_options'] == []
    assert compose(client, item(dependency_relation_ids=['other-scope'])).status_code == 400


def test_deleted_canonical_connection_remains_visible_until_explicit_repair(client):
    from tests.test_component_relations import put
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client)
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200
    assert put(client, [], 'operations_delivery').status_code == 200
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
    result = Service._discovery_evaluation(91, None, 'operations_delivery', {**COMMON,
        'operations_register': {'items': [item(dependency_relation_ids=['missing'])]}}, include_dependencies=False)
    assert 'dependency_unavailable' in result['discovery_review']['items'][0]['issues']


def test_record_and_evidence_boundaries_are_enforced_before_storage():
    assert len(validate_register({'items': [{'id': str(index)} for index in range(50)]}, 'operations')['items']) == 50
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': str(index)} for index in range(51)]}, 'operations')
    links = [{'id': index + 1, 'basis': '0' * 64} for index in range(20)]
    assert len(validate_register({'items': [item(evidence_links=links)]}, 'operations')['items'][0]['evidence_links']) == 20
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [item(evidence_links=links + [{'id': 21, 'basis': '0' * 64}])]}, 'operations')


def test_connection_save_fences_older_operational_draft_atomically(client):
    assert compose(client).status_code == 200
    previous = saved().version
    connect(client)
    before = snapshot()
    for response in (client.post(PATH + '/compose', json={'base_version': previous, 'inputs': COMMON}),
                     client.put(PATH, json={'base_version': previous, 'inputs': COMMON})):
        assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'component'
        assert snapshot() == before


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('patch', [{'id': True}, {'id': 'bad id'}, {'id': 'x' * 81}, {'title': 1}, {'title': 'x' * 2001},
    {'extra_private': 'x'}, {'finding': 'verified'}, {'evidence_links': None}, {'evidence_links': [{'id': True, 'basis': '0' * 64}]},
    {'evidence_links': [{'id': 2147483648, 'basis': '0' * 64}]}, {'dependency_relation_ids': None},
    {'dependency_relation_ids': ['same', 'same']}, {'dependency_relation_ids': [True]}])
def test_invalid_payloads_are_atomic_without_history_loss(client, operation, patch):
    assert compose(client).status_code == 200
    before = snapshot()
    assert write(client, item(**patch), operation).status_code == 400 and snapshot() == before


def test_private_headers_cover_success_validation_conflict_and_unauthorized(client, monkeypatch):
    responses = [compose(client), client.get('/api/v1/venture-builder/components'),
        compose(client, item(delivery_state='executed')), client.put(PATH, json={'base_version': 1, 'inputs': {}})]
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (None, None, {'error': 'Unauthorized'}, 401))
    responses.append(client.get('/api/v1/venture-builder/components'))
    assert [response.status_code for response in responses] == [200, 200, 400, 409, 401]
    assert all(response.headers['Cache-Control'] == 'private, no-store' and response.headers['Referrer-Policy'] == 'no-referrer' for response in responses)


def test_operations_never_runs_platform_operations_or_mutates_existing_state(client, monkeypatch):
    from sqlalchemy import text
    from src.models.assessment import User
    from src.models.credits import CreditAccount, CreditLedgerEntry
    from src.models.data_consent_log import DataConsentLog
    from src.models.external_connection import ExternalConnection
    from src.models.user_action import UserAction
    from src.services.email_smtp_executor import EmailSmtpExecutor
    from src.services.action_execution_policy import ActionExecutionPolicyService
    db.session.add(User(id=91, username='synthetic-founder', email='founder@example.invalid', password_hash='synthetic-not-a-credential', user_type='STANDARD'))
    db.session.flush()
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
    from src.models.notification import Notification, NotificationReminder
    from src.models.onboarding import OnboardingSnapshot
    from src.models.ecosystem import VentureStateSnapshot
    from src.models.vos_records import RiskRecord
    db.session.add_all([
        Notification(user_id=91, kind='synthetic_prior_notice', title='Existing founder notice', dedupe_key='prior-operations-test', data={'keep': True}),
        NotificationReminder(user_id=91, title='Existing founder reminder', due_at=datetime(2099, 1, 1), status='SCHEDULED', data={'keep': [False, 0]}),
        OnboardingSnapshot(user_id=91, starting_point='clear_idea', problem_statement='Founder original problem', completed=True,
            raw_intake={'founder': 'untouched'}, do_not_do_yet=['No action'], all_risks=['Original risk']),
        VentureStateSnapshot(user_id=91, snapshot_data={'stage': 'founder-only'}, blockers=['Original blocker'], next_action={'title': 'Original next step'}),
        RiskRecord(user_id=91, risk_text='Original founder risk', severity=4, status='OPEN', source_version='synthetic-prior'),
    ])
    db.session.commit()
    tables = [table for table in db.metadata.sorted_tables if table.name == 'user' or any(term in table.name for term in ('credit', 'payment', 'billing', 'consent', 'action', 'connection', 'outreach', 'notification', 'onboarding', 'risk_record', 'venture_state_snapshot', 'privacy', 'support', 'deletion'))]
    before = {table.name: list(db.session.execute(text('SELECT * FROM "' + table.name + '"'))) for table in tables}
    def forbidden(*_args, **_kwargs):
        raise AssertionError('An operational arrangement must not execute platform operations or contact external services')
    import requests
    import os
    import subprocess
    monkeypatch.setattr(requests.sessions.Session, 'request', forbidden)
    monkeypatch.setattr(os, 'system', forbidden)
    monkeypatch.setattr(subprocess, 'Popen', forbidden)
    monkeypatch.setattr(EmailSmtpExecutor, 'execute', forbidden)
    monkeypatch.setattr(ActionExecutionPolicyService, 'evaluate', forbidden)
    monkeypatch.setattr('src.models.data_consent_log.record_consent', forbidden)
    monkeypatch.setattr(ExternalConnection, 'activate', forbidden)
    monkeypatch.setattr(ExternalConnection, 'revoke', forbidden)
    monkeypatch.setattr(UserAction, 'transition', forbidden)
    from src.services.action_queue_worker import ActionQueueWorker
    from src.services.user_action_service import UserActionService
    monkeypatch.setattr(ActionQueueWorker, 'enqueue', forbidden)
    monkeypatch.setattr(ActionQueueWorker, 'ensure_enqueued', forbidden)
    monkeypatch.setattr(ActionQueueWorker, 'run_once', forbidden)
    from src.services.notification_reminder_worker import NotificationReminderWorker
    monkeypatch.setattr(NotificationReminderWorker, 'run_once', forbidden)
    monkeypatch.setattr(UserActionService, 'propose_action', forbidden)
    monkeypatch.setattr(UserActionService, 'approve_action', forbidden)
    monkeypatch.setattr(UserActionService, 'queue_action', forbidden)
    monkeypatch.setattr(UserActionService, 'mark_executed', forbidden)
    monkeypatch.setattr(UserActionService, 'prepare_execution', forbidden)
    monkeypatch.setattr(UserActionService, 'claim_for_worker', forbidden)
    from src.services.data_privacy_service import DataPrivacyService
    from src.services.notification_service import NotificationService
    from src.services.venture_state_service import VentureStateService
    for name in ('export_user_data', 'delete_account', 'recover_deletion', '_execute_deletion'):
        monkeypatch.setattr(DataPrivacyService, name, forbidden)
    for name in ('emit', 'emit_safely', 'schedule_reminder', 'cancel_reminder', 'retry_reminder', 'mark_read', 'dismiss'):
        monkeypatch.setattr(NotificationService, name, forbidden)
    monkeypatch.setattr(VentureStateService, 'compute', forbidden)
    monkeypatch.setattr('src.routes.onboarding_v1._compute_snapshot', forbidden)
    monkeypatch.setattr('src.routes.onboarding_v1._reconcile_onboarding_risks', forbidden)
    monkeypatch.setattr('src.services.support_bundle_service.create_support_bundle', forbidden)
    proposed = item(delivery_state='reported_delivered', acceptance_state='reported_accepted', control_state='reported_effective',
        control_condition="__import__('os').system('not executed')", logistics='https://example.invalid/do-not-fetch',
        document_reference='C:/private/do-not-open.docx', exception_handling='Do not trigger a worker',
        improvement_observation='Reported result without execution', improvement_on='2026-01-11')
    assert compose(client, proposed).status_code == 200
    assert write(client, proposed, 'record').status_code == 200
    assert client.get(PATH + '/history').status_code == 200
    assert client.get(PATH + '/connections').status_code == 200
    assert row(client)['operations_review']['delivery_state'] == 'reported_delivered'
    assert {table.name: list(db.session.execute(text('SELECT * FROM "' + table.name + '"'))) for table in tables} == before
    assert row(client)['operations_review']['delivery_executed'] is False

@pytest.mark.parametrize('state', ['reported_reviewed', 'superseded', 'retired'])
def test_upstream_process_document_state_is_not_delivery_or_acceptance(client, state):
    from tests.test_venture_value_streams import current_item as flow_item, compose as flow_compose, saved as flow_saved
    _, upstream = flow_item(client, document_state=state)
    assert flow_compose(client, upstream).status_code == 200
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client, target='value_streams')
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200
    before, upstream_before = snapshot(), (flow_saved().version, flow_saved().inputs_json, flow_saved().version_history_json)
    current = row(client)
    assert current['dependency_review']['items'][0]['status'] == ('current' if state == 'reported_reviewed' else 'needs_review')
    assert current['operations_review']['delivery_state'] == 'reported_delivered'
    assert current['operations_review']['acceptance_state'] == 'reported_accepted'
    assert snapshot() == before and (flow_saved().version, flow_saved().inputs_json, flow_saved().version_history_json) == upstream_before

@pytest.mark.parametrize('change', ['source', 'current_state', 'key_assumption'])
def test_upstream_process_changes_propagate_without_operational_write(client, change):
    from tests.test_venture_value_streams import current_item as flow_item, compose as flow_compose, saved as flow_saved
    evidence, upstream = flow_item(client)
    assert flow_compose(client, upstream).status_code == 200
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client, target='value_streams')
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200
    assert row(client)['dependency_review']['items'][0]['status'] == 'current'
    before = snapshot()
    if change == 'source':
        evidence.description = 'Changed process observation source'
        db.session.commit()
    else:
        values = flow_saved().get_section('inputs', {})
        values[change] = 'Changed process scope'
        assert versioned_put(client, '/api/v1/venture-builder/components/value_streams', json={'inputs': values}).status_code == 200
    upstream_after_change = flow_saved().version_history_json
    assert row(client)['dependency_review']['items'][0]['status'] == 'needs_review'
    assert snapshot() == before and flow_saved().version_history_json == upstream_after_change

@pytest.mark.parametrize('field', ['current_state', 'desired_state', 'accountable_owner', 'key_assumption'])
def test_current_ack_does_not_hide_missing_common_operational_context(client, field):
    from tests.test_component_relations import get
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200 and row(client)['issues'] == []
    values = saved().get_section('inputs', {})
    values[field] = ''
    assert versioned_put(client, PATH, json={'inputs': values}).status_code == 200
    connect(client, target='operations_delivery', source_id='quality_management')
    before = snapshot()
    dependent = Service._record_for(91, None, 'quality_management')
    dependent_before = (dependent.version, dependent.version_history_json)
    current = get(client, 'quality_management').get_json()['relations'][0]
    assert 'target_review_needed' in current['issues'] and current['reviewed_basis'] == current['current_basis']
    assert snapshot() == before and (dependent.version, dependent.version_history_json) == dependent_before

@pytest.mark.parametrize('kind', ['informed_by', 'depends_on'])
def test_operational_process_cycles_are_finite_and_ack_basis_stable(client, kind):
    from tests.test_component_relations import get, put
    from tests.test_venture_value_streams import current_item as flow_item, compose as flow_compose
    _, upstream = flow_item(client)
    assert flow_compose(client, upstream).status_code == 200
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client, target='value_streams', kind=kind)
    connect(client, target='operations_delivery', source_id='value_streams', kind=kind)
    for component in ('operations_delivery', 'value_streams'):
        response = get(client, component).get_json()
        links = [{key: value for key, value in link.items() if key in {'id', 'type', 'target_component_id', 'rationale', 'review_on', 'reviewed_basis'}} for link in response['relations']]
        for link in links:
            link['reviewed_basis'] = next(entry['current_basis'] for entry in response['relations'] if entry['id'] == link['id'])
        assert put(client, links, component).status_code == 200
    before = snapshot()
    first, second = get(client, 'operations_delivery').get_json(), get(client, 'operations_delivery').get_json()
    assert first == second and snapshot() == before
    assert ('dependency_cycle' in first['relations'][0]['issues']) is (kind == 'depends_on')

def test_clock_only_source_expiry_suppresses_productivity_without_rewriting_plan(client, monkeypatch):
    import src.services.foundation_evidence as evidence_module
    evidence, links = source(client)
    evidence.stale_at = datetime(2098, 1, 1)
    db.session.commit()
    links[0]['basis'] = FoundationEvidence.basis(evidence)
    proposed = quantities(demand_units='30', capacity_units='20', observed_output_units='12', observed_work_hours='3', evidence_links=links)
    assert compose(client, proposed).status_code == 200
    assert row(client)['operations_review']['quantities']['observed_output_per_hour'] == '4.00'
    before = snapshot()
    class Later(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2098, 1, 2, tzinfo=tz)
    monkeypatch.setattr(evidence_module, 'datetime', Later)
    current = row(client)['operations_review']['quantities']
    assert current['observed_output_per_hour'] is None and current['observed_status'] == 'needs_review'
    assert current['planned_shortfall_units'] == '10' and current['planned_load_percent'] == '150.00'
    assert snapshot() == before

def test_cached_execution_and_numeric_metrics_never_override_fresh_public_review(client):
    assert compose(client, quantities(demand_units='5', capacity_units='10')).status_code == 200
    injected = {'last_result': {'delivery_executed': True, 'private_probe': 'Do not project',
        'discovery_review': {'items': [{'id': 'plan', 'operations_review': {'quantities': {'planned_shortfall_units': '999'}}}]}},
        'owner_note': {'keep': False}}
    assert versioned_put(client, PATH, json={'outputs': injected}).status_code == 200
    before = snapshot()
    current = catalogue(client, 'operations_delivery')['last_result']
    assert 'private_probe' not in str(current) and 'delivery_executed' not in current
    assert current['discovery_review']['items'][0]['operations_review']['quantities']['planned_shortfall_units'] == '0'
    assert snapshot() == before and saved().get_section('outputs', {})['owner_note'] == {'keep': False}

@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_malformed_amount_cannot_erase_saved_numbers_or_history(client, operation):
    assert compose(client, quantities(demand_units='5', capacity_units='10')).status_code == 200
    before = snapshot()
    assert write(client, quantities(demand_units='NaN', capacity_units='10'), operation).status_code == 400
    assert snapshot() == before

def test_two_arrangements_are_not_summed_or_treated_as_matching_scopes(client):
    first = quantities(demand_units='10', capacity_units='5')
    second = {**quantities(demand_units='100', capacity_units='200'), 'id': 'other', 'output_unit': 'hours'}
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON, 'operations_register': {'items': [first, second]}}})
    body = response.get_json()
    assert body['calculated_metrics'] == {}
    assert [row['operations_review']['quantities']['planned_shortfall_units'] for row in body['discovery_review']['items']] == ['5', '0']

@pytest.mark.parametrize('field', ['work_scope', 'output_unit', 'resource_scope', 'reporting_window',
    'observed_on', 'measurement_method', 'observation_limits', 'observed_output_units', 'observed_work_hours'])
def test_missing_observation_premise_suppresses_output_per_hour(client, field):
    _, links = source(client)
    proposed = quantities(observed_output_units='12', observed_work_hours='3', evidence_links=links)
    proposed[field] = ''
    assert compose(client, proposed).status_code == 200
    calculation = row(client)['operations_review']['quantities']
    assert calculation['observed_status'] == 'needs_input' and calculation['observed_output_per_hour'] is None

@pytest.mark.parametrize('finding', ['unknown', 'mixed', 'contradicts'])
def test_non_supporting_findings_do_not_produce_observed_metric(client, finding):
    _, links = source(client)
    proposed = quantities(observed_output_units='12', observed_work_hours='3', evidence_links=links)
    proposed['finding'] = finding
    assert compose(client, proposed).status_code == 200
    current = row(client)
    assert current['operations_review']['finding'] == finding
    assert current['operations_review']['quantities']['observed_status'] == 'needs_review'
    assert current['operations_review']['quantities']['observed_output_per_hour'] is None
    if finding != 'unknown':
        assert current['issues'][0] == ('mixed_findings' if finding == 'mixed' else 'contradiction_reported')

def test_exact_load_matches_independent_integer_half_up_oracle():
    import random
    rng = random.Random(26092026)
    for _ in range(200):
        demand, capacity = rng.randrange(10 ** 15), rng.randrange(1, 10 ** 15)
        current = evaluate(quantities(demand_units=str(demand), capacity_units=str(capacity)))['discovery_review']['items'][0]
        scaled, remainder = divmod(demand * 10000, capacity)
        expected = scaled + int(2 * remainder >= capacity)
        assert current['operations_review']['quantities']['planned_load_percent'] == f'{expected // 100}.{expected % 100:02d}'
        assert current['operations_review']['quantities']['planned_shortfall_units'] == str(max(demand - capacity, 0))

def test_optional_quantities_are_absent_not_zero_and_prose_is_not_parsed():
    current = evaluate(plan(capacity='A million units', productivity='20 units per hour'))['discovery_review']['items'][0]['operations_review']['quantities']
    assert current['planning_status'] == current['observed_status'] == 'not_provided'
    assert all(value == '' for value in current['values'].values())
    assert current['planned_shortfall_units'] is current['planned_load_percent'] is current['observed_output_per_hour'] is None

@pytest.mark.parametrize('date_field,value,issue', [('starts_on', '2099-01-01', 'operations_observation_before_start'),
    ('ends_on', '2026-01-01', 'operations_observation_after_end')])
def test_actual_delivery_outside_plan_window_requests_review_without_transition(client, date_field, value, issue):
    _, proposed = current_item(client, **{date_field: value})
    assert compose(client, proposed).status_code == 200
    current = row(client)
    assert issue in current['issues']
    assert current['operations_review']['delivery_state'] == proposed['delivery_state']
    assert current['operations_review']['acceptance_state'] == proposed['acceptance_state']

def test_delivery_does_not_establish_recipient_acceptance(client):
    _, proposed = current_item(client, acceptance_state='unknown', acceptance_observation='', acceptance_on='')
    assert compose(client, proposed).status_code == 200
    assert row(client)['operations_review']['delivery_state'] == 'reported_delivered'
    assert row(client)['operations_review']['acceptance_state'] == 'unknown'
    assert compose(client, item(delivery_state='unknown')).status_code == 200
    assert 'operations_acceptance_delivery_review' in row(client)['issues']
