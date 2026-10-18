"""Venture customer declarations cannot execute platform customer operations."""
from types import SimpleNamespace
import pytest
from src.data.discovery_fields import TEXT_FIELDS
from src.services.venture_discovery import evaluate_discovery
from tests.test_venture_discovery import COMMON
from tests.venture_builder_client import versioned_post

ORIGINAL = ('customer_acceptance', 'onboarding', 'implementation', 'configuration', 'training', 'activation', 'adoption',
    'customer_education', 'support', 'service_desk', 'service_levels', 'complaint_management', 'incident_communication',
    'service_recovery', 'customer_success_plans', 'health_scores', 'retention', 'renewal', 'churn_prevention',
    'upselling_and_cross_selling', 'feedback', 'customer_advocacy', 'reference_customers', 'offboarding', 'data_export_and_deletion')
PATH = '/api/v1/venture-builder/components/customer_success'

@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))

def test_original_twenty_five_topics_are_separate():
    assert len(ORIGINAL) == 25 and set(ORIGINAL) <= TEXT_FIELDS.get('customer_success', set())

def test_partial_customer_record_saves_without_platform_actions(client):
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'customer_success_register': {'items': [{'id': 'partial'}]}}})
    assert response.status_code == 200
    review = response.get_json()['discovery_review']['items'][0]['customer_success_review']
    assert review['privacy_request_kind'] == 'unknown'
    assert all(review[key] is False for key in ('onboarding_executed', 'notification_sent', 'service_recovery_executed',
        'privacy_export_executed', 'privacy_deletion_executed', 'offboarding_executed', 'monitoring_active'))

def test_privacy_report_is_not_founder_deletion():
    result = evaluate_discovery({**COMMON, 'customer_success_register': {'items': [{
        'id': 'privacy', 'record_type': 'customer_account', 'privacy_state': 'reported_completed',
        'privacy_request_kind': 'deletion'}]}}, 'customer_success')
    review = result['discovery_review']['items'][0]['customer_success_review']
    assert review['privacy_state'] == 'reported_completed' and review['privacy_deletion_executed'] is False


from datetime import datetime, timedelta, timezone
from src.data.discovery_fields import CUSTOMER_SUCCESS_CHOICES, SECTIONS
from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord
from src.services.venture_architecture_service import VentureArchitectureService as Service
from src.services.venture_discovery import validate_register, DiscoveryRegisterError
from src.services.foundation_evidence import FoundationEvidence
from tests.venture_builder_client import versioned_put
from tests.test_venture_discovery import source
from tests.test_venture_value import catalogue

DATES = ('starts_on', 'target_on', 'acceptance_on', 'acceptance_until', 'activation_on', 'adoption_on', 'issue_on',
    'renewal_on', 'offboarding_on', 'privacy_on', 'observed_on', 'review_on')
EVENTS = ('acceptance', 'activation', 'adoption', 'issue', 'renewal', 'offboarding', 'privacy')
FLAGS = ('onboarding_executed', 'notification_sent', 'service_recovery_executed', 'privacy_export_executed',
    'privacy_deletion_executed', 'offboarding_executed', 'monitoring_active')

def item(**changes):
    ordinary = TEXT_FIELDS['customer_success'] - set(CUSTOMER_SUCCESS_CHOICES) - set(DATES) - {'id', 'finding', 'finding_reason'}
    return {**{key: 'Declared ' + key for key in ordinary}, **{key: 'unknown' for key in CUSTOMER_SUCCESS_CHOICES},
        **{key: '' for key in DATES}, 'id': 'care-one', 'title': 'A scoped customer relationship', 'record_type': 'customer_account',
        'acceptance_state': 'reported_accepted', 'activation_state': 'reported_active', 'adoption_state': 'reported_adopting',
        'offboarding_state': 'planned', 'privacy_state': 'planned', 'privacy_request_kind': 'export',
        'starts_on': '2026-01-01', 'target_on': '2099-01-01', 'acceptance_on': '2026-01-11',
        'acceptance_until': '2099-01-01', 'activation_on': '2026-01-11', 'adoption_on': '2026-01-11',
        'issue_observation': '', 'renewal_observation': '', 'offboarding_observation': '', 'privacy_observation': '',
        'customer_advocacy': '', 'reference_customers': '', 'observed_on': '2026-01-11', 'review_on': '2099-01-01',
        'finding': 'supports', 'finding_reason': 'Reported interpretation with limits', 'evidence_links': [],
        'dependency_relation_ids': [], **changes}

def compose(client, proposed=None):
    return versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'customer_success_register': {'items': [item() if proposed is None else proposed]}}})

def saved():
    return VentureComponentRecord.query.filter_by(user_id=91, venture_id=None, component_id='customer_success').one()

def current_item(client, **changes):
    evidence, links = source(client)
    return evidence, item(evidence_links=links, **changes)

def row(client):
    return catalogue(client, 'customer_success')['last_result']['discovery_review']['items'][0]

def evaluate(proposed, **kwargs):
    return evaluate_discovery({**COMMON, 'customer_success_register': {'items': [proposed]}}, 'customer_success', **kwargs)

def snapshot():
    record = saved()
    return record.inputs_json, record.dependencies_json, record.outputs_json, record.version, record.version_history_json

def write(client, proposed, operation):
    body = {'inputs': {**COMMON, 'customer_success_register': {'items': [proposed]}}}
    return versioned_post(client, PATH + '/compose', json=body) if operation == 'compose' else versioned_put(client, PATH, json=body)

def process_item(**changes):
    return {'id': 'process', 'record_type': 'process', 'process_state': 'planned', 'title': 'Proposed care process',
        'accountable_party': 'Founder', 'customer_scope': 'Non-identifying relationship scope', 'offer_scope': 'Service',
        'service_outcome': 'Intended useful outcome', 'starts_on': '2099-01-01', 'review_on': '2099-02-01', **changes}


def test_private_bindings_are_source_backed_and_public_review_does_not_expose_routing(client):
    _, proposed = current_item(client)
    response = compose(client, proposed)
    assert response.status_code == 200 and row(client)['issues'] == []
    assert set(saved().get_section('brain_context', {})['applied_concepts']) == {'customer_success', 'customer_onboarding', 'customer_support'}
    assert not {'applied_concepts', 'applied_knowledge', 'source_references'} & set(response.get_json())
    assert 'applied_knowledge' not in str(response.get_json())
    assert len(row(client)['customer_success_review']) == 43

@pytest.mark.parametrize('strength,status', [('DIRECT', 'current'), ('BEHAVIORAL', 'current'), ('DESK_RESEARCH', 'weak'),
    ('AI_RESEARCH', 'weak'), ('INDIRECT', 'weak')])
def test_sources_keep_observation_quality_policy(client, strength, status):
    _, links = source(client, strength=strength)
    assert compose(client, item(evidence_links=links)).status_code == 200
    assert row(client)['evidence_status'] == status
    assert ('customer_success_observation_needs_evidence' in row(client)['issues']) is (status != 'current')


@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_source_changes_conflict_atomically_and_refresh_is_explicit(client, operation):
    evidence, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    before = snapshot()
    evidence.description = 'Changed customer-care observation source'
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
    assert catalogue(client, 'customer_success')['last_result']['discovery_review']['malformed']
    assert write(client, item(), operation).status_code == 400 and snapshot() == before


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('bad', [None, {'items': [{'id': 'same'}, {'id': 'same'}]}, {'items': [item(acceptance_state='approved')]}])
def test_malformed_saved_register_survives_omitted_writes_unchanged(client, operation, bad):
    assert compose(client).status_code == 200
    saved().set_section('inputs', {**COMMON, 'customer_success_register': bad})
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
    prior_register = saved().get_section('inputs', {})['customer_success_register']
    values = dict(catalogue(client, 'customer_success')['draft_inputs']) if mode != 'omitted' else dict(COMMON)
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
    assert current['customer_success_register'] == prior_register
    for key, value in extras.items():
        assert current[key] == value and type(current[key]) is type(value)
    assert all(not set(extras) & set(inputs) for inputs in captured)

def connect(client, target='venture_identity', source_id='customer_success', identifier='context-one', kind='informed_by', venture_id=None):
    from tests.test_component_relations import relation, put
    proposed = relation(client, target=target, source=source_id, identifier=identifier, kind=kind, venture_id=venture_id)
    response = put(client, [proposed], source_id, venture_id=venture_id)
    assert response.status_code == 200, response.get_json()
    return proposed


@pytest.mark.parametrize('kind', ['informed_by', 'depends_on'])
def test_customer_care_brand_cycles_terminate_without_acknowledgment_pingpong(client, monkeypatch, kind):
    from tests.test_venture_brand import current_item as brand_item, compose as compose_brand
    from tests.test_component_relations import get
    _, brand = brand_item(client)
    _, sales = current_item(client)
    assert compose_brand(client, brand).status_code == compose(client, sales).status_code == 200
    connect(client, 'brand_narrative', kind=kind)
    sales['dependency_relation_ids'] = ['context-one']
    assert compose(client, sales).status_code == 200
    connect(client, 'customer_success', 'brand_narrative', identifier='back-link', kind=kind)
    brand['dependency_relation_ids'] = ['back-link']
    assert compose_brand(client, brand).status_code == 200
    connect(client, 'brand_narrative', kind=kind)
    connect(client, 'customer_success', 'brand_narrative', identifier='back-link', kind=kind)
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
    bases = {key: get(client, key).get_json()['relations'][0]['current_basis'] for key in ('brand_narrative', 'customer_success')}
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
    sales = Service._component_dependency_snapshot(91, None, 'customer_success')['dependency_options'][0]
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
    schema = next(field for field in catalogue(client, 'customer_success')['inputs'] if field['key'] == 'customer_success_register')
    assert schema['dependency_options'] == []
    assert compose(client, item(dependency_relation_ids=['other-scope'])).status_code == 400


def test_deleted_canonical_connection_remains_visible_until_explicit_repair(client):
    from tests.test_component_relations import put
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client)
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200
    assert put(client, [], 'customer_success').status_code == 200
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
    result = Service._discovery_evaluation(91, None, 'customer_success', {**COMMON,
        'customer_success_register': {'items': [item(dependency_relation_ids=['missing'])]}}, include_dependencies=False)
    assert 'dependency_unavailable' in result['discovery_review']['items'][0]['issues']


def test_record_and_evidence_boundaries_are_enforced_before_storage():
    assert len(validate_register({'items': [{'id': str(index)} for index in range(50)]}, 'customer_success')['items']) == 50
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': str(index)} for index in range(51)]}, 'customer_success')
    links = [{'id': index + 1, 'basis': '0' * 64} for index in range(20)]
    assert len(validate_register({'items': [item(evidence_links=links)]}, 'customer_success')['items'][0]['evidence_links']) == 20
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [item(evidence_links=links + [{'id': 21, 'basis': '0' * 64}])]}, 'customer_success')


def test_connection_save_fences_older_customer_care_draft_atomically(client):
    assert compose(client).status_code == 200
    previous = saved().version
    connect(client)
    before = snapshot()
    for response in (client.post(PATH + '/compose', json={'base_version': previous, 'inputs': COMMON}),
                     client.put(PATH, json={'base_version': previous, 'inputs': COMMON})):
        assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'component'
        assert snapshot() == before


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
    relation = get(client, 'customer_success').get_json()['relations'][0]
    assert relation['reviewed_basis'] == relation['current_basis']
    assert ('target_review_needed' in relation['issues']) is (stage != 'active')
    assert current['evidence_status'] == 'current' and current['customer_success_review']['acceptance_state'] == 'reported_accepted'
    assert {record.id: (record.inputs_json, record.outputs_json, record.version, record.version_history_json)
            for record in VentureComponentRecord.query.all()} == before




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



@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_all_original_topics_persist_with_distinct_values(client, operation):
    proposed = item(**{key: 'Original topic: ' + key for key in ORIGINAL})
    assert compose(client, proposed).status_code == 200
    assert write(client, proposed, operation).status_code == 200
    normalized = saved().get_section('inputs', {})['customer_success_register']['items'][0]
    assert all(normalized[key] == proposed[key] for key in ORIGINAL)
    schema = next(field for field in catalogue(client, 'customer_success')['inputs'] if field['key'] == 'customer_success_register')
    fields = [field['key'] for section in schema['sections'] for field in section['fields']]
    assert len(fields) == len(set(fields)) and set(ORIGINAL) <= set(fields) and len(schema['sections']) == 6

@pytest.mark.parametrize('axis,state', [(key, value) for key, choices in CUSTOMER_SUCCESS_CHOICES.items() for value in choices])
def test_all_axes_are_independent_reported_values(axis, state):
    proposed = item(**{axis: state})
    current = evaluate(proposed)['discovery_review']['items'][0]['customer_success_review']
    assert current[axis] == state
    assert all(current[key] == proposed[key] for key in CUSTOMER_SUCCESS_CHOICES)
    assert all(current[key] is False for key in FLAGS)

@pytest.mark.parametrize('field', [prefix + suffix for prefix in ('activation', 'adoption', 'issue', 'renewal', 'offboarding', 'privacy') for suffix in ('_observation', '_on')] + ['acceptance_on', 'service_observation', 'observed_progress'])
def test_explicit_unknown_state_observations_activate_own_context(field):
    proposed = process_item(**{field: '2026-01-11' if field.endswith('_on') else 'An explicitly reported observation'})
    current = evaluate(proposed)['discovery_review']['items'][0]
    assert 'customer_success_observation_needs_evidence' in current['issues']
    if field.startswith(('activation', 'adoption')):
        assert 'customer_success_onboarding_context_missing' in current['issues']
    if field.startswith('issue'):
        assert 'customer_success_service_context_missing' in current['issues']
    if field.startswith('renewal'):
        assert 'customer_success_relationship_context_missing' in current['issues']
    assert all(current['customer_success_review'][key] is False for key in FLAGS)

@pytest.mark.parametrize('prefix', EVENTS)
def test_review_date_before_each_reported_event_is_saveable_but_blocked(client, prefix):
    response = compose(client, item(**{prefix + '_on': '2026-02-01', 'review_on': '2026-01-31'}))
    assert response.status_code == 200
    current = response.get_json()['discovery_review']['items'][0]
    assert 'review_on' in current['field_errors'] and 'customer_success_review_before_event' in current['issues']
    assert saved().get_section('inputs', {})['customer_success_register']['items'][0][prefix + '_on'] == '2026-02-01'

@pytest.mark.parametrize('field', [prefix + '_on' for prefix in EVENTS] + ['observed_on'])
def test_future_event_dates_save_blocked_without_changing_states(client, field):
    response = compose(client, item(**{field: '2099-01-01'}))
    assert response.status_code == 200 and response.get_json()['status'] == 'needs_input'
    current = response.get_json()['discovery_review']['items'][0]
    assert field in current['field_errors'] and all(current['customer_success_review'][key] is False for key in FLAGS)

@pytest.mark.parametrize('offset', [-1, 0, 1])
def test_acceptance_expiry_is_inclusive_and_never_changes_acceptance(client, monkeypatch, offset):
    today = datetime.now(timezone.utc).date()
    assert compose(client, item(acceptance_until=(today + timedelta(days=offset)).isoformat())).status_code == 200
    before = snapshot()
    current = row(client)['customer_success_review']
    assert current['acceptance_expired'] is (offset <= 0) and current['acceptance_state'] == 'reported_accepted'
    assert snapshot() == before

@pytest.mark.parametrize('state', ['proposed', 'unknown'])
def test_expiry_alone_does_not_report_acceptance(state):
    current = evaluate(process_item(acceptance_state=state, acceptance_until='2026-01-01'))['discovery_review']['items'][0]
    assert current['customer_success_review']['acceptance_expired'] is True
    assert 'customer_success_acceptance_observation_missing' not in current['issues']
    assert 'customer_success_observation_needs_evidence' not in current['issues']

def test_plans_dates_do_not_manufacture_customer_events_or_breach():
    current = evaluate(process_item(target_on='2026-01-01', response_plan='A proposed recovery', privacy_state='planned',
        privacy_request_kind='deletion', offboarding_state='planned'))['discovery_review']['items'][0]
    assert 'customer_success_target_review_due' in current['issues']
    assert 'customer_success_record_scope_needs_review' not in current['issues']
    assert 'customer_success_observation_needs_evidence' not in current['issues']
    assert all(current['customer_success_review'][key] == 'unknown' for key in ('issue_state', 'activation_state', 'adoption_state'))

@pytest.mark.parametrize('changes', [{'acceptance_state': 'reported_accepted'}, {'activation_state': 'reported_active'},
    {'adoption_state': 'reported_adopting'}, {'issue_state': 'reported_resolved'}, {'renewal_state': 'reported_renewed'},
    {'offboarding_state': 'reported_completed'}, {'privacy_state': 'reported_completed'}, {'privacy_observation': 'Reported erased'}])
def test_process_actual_customer_events_request_scope_reconciliation(changes):
    current = evaluate(process_item(**changes))['discovery_review']['items'][0]
    assert 'customer_success_record_scope_needs_review' in current['issues']

@pytest.mark.parametrize('field', ['onboarding', 'implementation', 'configuration', 'training', 'customer_education', 'activation', 'adoption'])
def test_original_onboarding_topics_activate_handoff_context(field):
    current = evaluate(process_item(**{field: 'A declared process'}))['discovery_review']['items'][0]
    assert 'customer_success_onboarding_context_missing' in current['issues']

@pytest.mark.parametrize('field', ['support', 'service_desk', 'service_levels', 'complaint_management', 'incident_communication', 'service_recovery'])
def test_original_service_topics_activate_support_context(field):
    current = evaluate(process_item(**{field: 'A declared service process'}))['discovery_review']['items'][0]
    assert 'customer_success_service_context_missing' in current['issues']

@pytest.mark.parametrize('field', ['customer_advocacy', 'reference_customers'])
def test_advocacy_never_grants_publication_permission(field):
    current = evaluate(process_item(**{field: 'A reference proposal'}))['discovery_review']['items'][0]
    assert 'customer_success_advocacy_context_missing' in current['issues']
    assert 'customer_success_advocacy_permission_needs_review' in current['issues']

@pytest.mark.parametrize('field', ['health_criteria', 'health_window', 'health_method', 'health_assumptions', 'observation_limits'])
def test_health_narrative_needs_context_without_computing_score(field):
    result = evaluate(item(**{field: ''}))
    assert 'customer_success_health_context_missing' in result['discovery_review']['items'][0]['issues']
    assert result['calculated_metrics'] == {}

@pytest.mark.parametrize('kind', ['export', 'deletion', 'both', 'other', 'unknown'])
def test_reported_privacy_completion_keeps_requested_operation_separate(client, kind):
    response = compose(client, item(privacy_request_kind=kind, privacy_state='reported_completed',
        privacy_on='2026-01-11', privacy_observation='External reported handling, not platform execution'))
    assert response.status_code == 200
    current = response.get_json()['discovery_review']['items'][0]
    assert current['customer_success_review']['privacy_request_kind'] == kind
    assert ('customer_success_privacy_kind_unknown' in current['issues']) is (kind == 'unknown')
    assert all(current['customer_success_review'][key] is False for key in FLAGS)

@pytest.mark.parametrize('axis', list(CUSTOMER_SUCCESS_CHOICES))
@pytest.mark.parametrize('value', ['', 'executed', None, True])
def test_invalid_state_never_coerces_to_reported_completion(axis, value):
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [item(**{axis: value})]}, 'customer_success')

@pytest.mark.parametrize('bad', ['20260201', '2026-W01-1', '2026-02-30', '0000-01-01', '２０２６-01-01'])
@pytest.mark.parametrize('field', ['acceptance_until', 'privacy_on', 'target_on'])
def test_strict_calendar_dates_are_not_normalized(field, bad):
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [item(**{field: bad})]}, 'customer_success')

def test_record_local_sources_acceptance_and_privacy_are_not_inherited(client):
    _, complete = current_item(client, privacy_state='reported_completed', privacy_on='2026-01-11', privacy_observation='Scoped reported export')
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'customer_success_register': {'items': [complete, {'id': 'other', 'record_type': 'service_case'}]}}})
    other = response.get_json()['discovery_review']['items'][1]
    assert other['linked_evidence'] == [] and other['customer_success_review']['acceptance_state'] == 'unknown'
    assert other['customer_success_review']['privacy_state'] == other['customer_success_review']['activation_state'] == 'unknown'

@pytest.mark.parametrize('field', ['current_state', 'desired_state', 'accountable_owner', 'key_assumption'])
def test_acknowledged_customer_record_missing_common_context_still_needs_review(client, field):
    from tests.test_component_relations import get
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200 and row(client)['issues'] == []
    values = dict(catalogue(client, 'customer_success')['draft_inputs'])
    values[field] = ''
    assert versioned_put(client, PATH, json={'inputs': values}).status_code == 200
    assert row(client)['issues'] == []
    connect(client, source_id='venture_identity', target='customer_success')
    before = {record.id: (record.inputs_json, record.outputs_json, record.dependencies_json, record.version, record.version_history_json)
              for record in VentureComponentRecord.query.all()}
    relation = get(client, 'venture_identity').get_json()['relations'][0]
    assert relation['reviewed_basis'] == relation['current_basis'] and 'target_review_needed' in relation['issues']
    assert {record.id: (record.inputs_json, record.outputs_json, record.dependencies_json, record.version, record.version_history_json)
            for record in VentureComponentRecord.query.all()} == before

@pytest.mark.parametrize('condition', ['acceptance', 'source'])
def test_clock_only_expiry_propagates_without_rewriting_customer_state(client, monkeypatch, condition):
    from tests.test_component_relations import get
    evidence, proposed = current_item(client, acceptance_until=(datetime.now(timezone.utc) + timedelta(days=2)).date().isoformat())
    assert compose(client, proposed).status_code == 200 and row(client)['issues'] == []
    connect(client, source_id='venture_identity', target='customer_success')
    assert get(client, 'venture_identity').get_json()['relations'][0]['status'] == 'current'
    before = snapshot()
    if condition == 'acceptance':
        monkeypatch.setattr('src.services.venture_discovery.utc_today', lambda: datetime.now(timezone.utc).date() + timedelta(days=3))
    else:
        future = datetime.now(timezone.utc) + timedelta(days=31)
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return future.astimezone(tz) if tz else future.replace(tzinfo=None)
        monkeypatch.setattr('src.services.foundation_evidence.datetime', Clock)
    assert 'target_review_needed' in get(client, 'venture_identity').get_json()['relations'][0]['issues']
    assert row(client)['customer_success_review']['acceptance_state'] == 'reported_accepted' and snapshot() == before


def test_customer_care_never_runs_platform_operations_or_mutates_existing_state(client, monkeypatch):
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
        Notification(user_id=91, kind='synthetic_prior_notice', title='Existing founder notice', dedupe_key='prior-care-test', data={'keep': True}),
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
        raise AssertionError('A venture customer record must not execute platform operations or contact external services')
    import requests
    monkeypatch.setattr(requests.sessions.Session, 'request', forbidden)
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
    proposed = item(privacy_state='reported_completed', privacy_request_kind='both', privacy_on='2026-01-11',
        privacy_observation='Reported external export and deletion', offboarding_state='reported_completed',
        offboarding_on='2026-01-11', offboarding_observation='Reported external offboarding',
        issue_state='reported_resolved', issue_on='2026-01-11', issue_observation='Reported service recovery')
    assert compose(client, proposed).status_code == 200
    assert write(client, proposed, 'record').status_code == 200
    assert row(client)['customer_success_review']['privacy_state'] == 'reported_completed'
    assert {table.name: list(db.session.execute(text('SELECT * FROM "' + table.name + '"'))) for table in tables} == before
    assert row(client)['customer_success_review']['privacy_deletion_executed'] is False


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
        compose(client, item(privacy_state='executed')), client.put(PATH, json={'base_version': 1, 'inputs': {}})]
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (None, None, {'error': 'Unauthorized'}, 401))
    responses.append(client.get('/api/v1/venture-builder/components'))
    assert [response.status_code for response in responses] == [200, 200, 400, 409, 401]
    assert all(response.headers['Cache-Control'] == 'private, no-store' and response.headers['Referrer-Policy'] == 'no-referrer' for response in responses)


@pytest.mark.parametrize('change', ['source', 'agreement', 'payment', 'current_state'])
def test_sales_reports_do_not_establish_customer_acceptance_and_changes_propagate(client, change):
    from tests.test_venture_sales import current_item as sales_item, compose as sales_compose
    evidence, sale = sales_item(client)
    assert sales_compose(client, sale).status_code == 200
    _, proposed = current_item(client, acceptance_state='unknown', acceptance_on='')
    assert compose(client, proposed).status_code == 200
    connect(client, target='sales_operations')
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200
    assert row(client)['dependency_review']['items'][0]['status'] == 'current'
    before = snapshot()
    if change == 'source':
        evidence.description = 'Changed upstream sales evidence'
        db.session.commit()
    elif change == 'current_state':
        values = dict(catalogue(client, 'sales_operations')['draft_inputs'])
        values['current_state'] = 'Changed upstream commercial scope'
        assert versioned_put(client, '/api/v1/venture-builder/components/sales_operations', json={'inputs': values}).status_code == 200
    else:
        sale[change + '_state'] = 'disputed'
        assert sales_compose(client, sale).status_code == 200
    current = row(client)
    assert current['dependency_review']['items'][0]['status'] == 'needs_review'
    assert current['customer_success_review']['acceptance_state'] == 'unknown' and current['evidence_status'] == 'current'
    assert snapshot() == before


@pytest.mark.parametrize('status', ['restricted', 'withdrawn'])
def test_acceptance_restrictions_prioritize_review_without_changing_other_axes(status):
    restricted = item(id='z-restricted', acceptance_state=status)
    result = evaluate_discovery({**COMMON, 'customer_success_register': {'items': [process_item(id='a-plan'), restricted]}}, 'customer_success')
    assert result['discovery_review']['next_item_id'] == 'z-restricted'
    current = result['discovery_review']['items'][1]['customer_success_review']
    assert current['acceptance_state'] == status and current['activation_state'] == 'reported_active'
    assert 'restriction' in result['decision'] and all(current[key] is False for key in FLAGS)
