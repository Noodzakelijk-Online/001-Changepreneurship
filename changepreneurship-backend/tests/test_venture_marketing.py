"""Per-activity plans and observations never grant contact rights or execute outreach."""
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

PATH = '/api/v1/venture-builder/components/marketing_demand'
ORIGINAL = ('market_research', 'segmentation', 'targeting', 'campaigns', 'content', 'search_and_discovery', 'advertising',
    'public_relations', 'events', 'community_marketing', 'partnerships', 'referral_marketing', 'lifecycle_marketing',
    'acquisition_funnel', 'lead_generation', 'lead_nurturing', 'conversion', 'attribution', 'marketing_budget',
    'marketing_operations', 'consent_management', 'marketing_performance')


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def item(**changes):
    return {**{key: 'Declared ' + key for key in ORIGINAL}, 'id': 'marketing-one', 'title': 'One bounded reported activity',
        'activity_state': 'reported_completed', 'accountable_party': 'Founder', 'audience_context': 'One declared audience',
        'objective': 'A bounded intended outcome', 'message': 'A reported message, not automatically published',
        'channel_context': 'An explicitly reported channel', 'starts_on': '2026-01-01', 'ends_on': '2026-01-10',
        'reported_result': 'Founder-reported observations', 'observation_period': 'Reported observation window',
        'measurement_method': 'Declared measurement procedure', 'event_definition': 'What a reported event means',
        'attribution_rule': 'Declared credit rule, not causal proof', 'planned_budget': 'A proposed resource amount',
        'reported_spend': 'Separately reported resource use', 'budget_scope': 'Declared units, currency, period and limitations',
        'communication_mode': 'direct_contact', 'contact_status': 'reported_basis', 'contact_basis': 'A reported basis only',
        'contact_scope': 'A specific activity, audience and channel', 'contact_origin': 'A reported origin, not verified authority',
        'contact_until': (datetime.now(timezone.utc) + timedelta(days=45)).date().isoformat(),
        'stop_condition': 'A stated condition requiring human review', 'stop_state': 'unknown', 'stop_observation': '',
        'stop_observed_on': '', 'response_plan': 'Human review before any response', 'response_owner': 'Founder',
        'observation_limits': 'Synthetic and incomplete context', 'finding': 'supports', 'finding_reason': 'Reported interpretation',
        'observed_on': '2026-01-11', 'review_on': (datetime.now(timezone.utc) + timedelta(days=30)).date().isoformat(),
        'evidence_links': [], 'dependency_relation_ids': [], **changes}


def compose(client, proposed=None):
    return versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'marketing_register': {'items': [item() if proposed is None else proposed]}}})


def saved():
    return VentureComponentRecord.query.filter_by(user_id=91, venture_id=None, component_id='marketing_demand').one()


def test_original_twenty_two_topics_are_independently_available_and_persisted(client):
    assert len(ORIGINAL) == 22 and set(ORIGINAL) <= TEXT_FIELDS.get('marketing', set())
    assert compose(client).status_code == 200
    current = saved().get_section('inputs', {})['marketing_register']['items'][0]
    assert all(current[key] == item()[key] for key in ORIGINAL)


def test_reported_contact_basis_never_grants_execution(client):
    result = compose(client).get_json()
    review = result['discovery_review']['items'][0]['marketing_review']
    assert review['send_authorized'] is False and review['monitoring_active'] is False and review['budget_executed'] is False
    assert result['calculated_metrics'] == {} and result['record']['confidence_level'] == 'low'


def test_partial_activity_stays_saveable_without_invented_states(client):
    response = compose(client, {'id': 'draft'})
    assert response.status_code == 200
    assert response.get_json()['discovery_review']['items'][0]['status'] == 'needs_input'
    current = saved().get_section('inputs', {})['marketing_register']['items'][0]
    assert current['activity_state'] == current['communication_mode'] == current['contact_status'] == current['stop_state'] == 'unknown'


def evaluate(proposed, **kwargs):
    return evaluate_discovery({**COMMON, 'marketing_register': {'items': [proposed]}}, 'marketing', **kwargs)


def row(client):
    return catalogue(client, 'marketing_demand')['last_result']['discovery_review']['items'][0]


def snapshot():
    record = saved()
    return record.inputs_json, record.dependencies_json, record.outputs_json, record.version, record.version_history_json


def write(client, proposed, operation):
    body = {'inputs': {**COMMON, 'marketing_register': {'items': [proposed]}}}
    return versioned_post(client, PATH + '/compose', json=body) if operation == 'compose' else versioned_put(client, PATH, json=body)


def current_item(client, **changes):
    evidence, links = source(client)
    return evidence, item(evidence_links=links, **changes)


@pytest.mark.parametrize('state', ['unknown', 'planned', 'in_progress', 'reported_completed', 'paused', 'cancelled'])
def test_declared_activity_states_are_preserved_without_execution(client, state):
    assert compose(client, item(activity_state=state)).status_code == 200
    current = row(client)['marketing_review']
    assert current['activity_state'] == state
    assert current['send_authorized'] is current['monitoring_active'] is current['budget_executed'] is False
    assert saved().confidence_level == 'low'


@pytest.mark.parametrize('mode', ['unknown', 'public_audience', 'direct_contact', 'mixed'])
@pytest.mark.parametrize('status', ['unknown', 'reported_basis', 'restricted', 'withdrawn', 'not_applicable'])
def test_contact_modes_and_states_never_infer_a_right_to_contact(mode, status):
    current = evaluate(item(communication_mode=mode, contact_status=status))['discovery_review']['items'][0]
    assert current['marketing_review']['communication_mode'] == mode and current['marketing_review']['contact_status'] == status
    assert current['marketing_review']['send_authorized'] is False
    assert ('marketing_contact_status_incompatible' in current['issues']) is (mode in {'direct_contact', 'mixed'} and status == 'not_applicable')
    if status in {'restricted', 'withdrawn'}:
        assert 'marketing_contact_' + status in current['issues'] and 'no contact' in current['next_action']


@pytest.mark.parametrize('field,issue', [
    ('starts_on', 'marketing_window_missing'), ('ends_on', 'marketing_window_missing'),
    ('contact_basis', 'marketing_contact_context_missing'), ('contact_scope', 'marketing_contact_context_missing'),
    ('contact_origin', 'marketing_contact_context_missing'), ('observation_limits', 'marketing_contact_context_missing'),
    ('observation_period', 'marketing_measurement_context_missing'), ('measurement_method', 'marketing_measurement_context_missing'),
    ('event_definition', 'marketing_measurement_context_missing'), ('attribution_rule', 'marketing_measurement_context_missing'),
    ('reported_result', 'marketing_result_missing'), ('observed_on', 'marketing_result_date_missing'),
    ('budget_scope', 'marketing_budget_context_missing'), ('planned_budget', 'marketing_budget_plan_missing'),
    ('stop_condition', 'marketing_review_plan_missing'), ('review_on', 'marketing_review_plan_missing'),
    ('response_plan', 'marketing_response_context_missing'), ('response_owner', 'marketing_response_context_missing')])
def test_context_checks_execute_without_parsing_numbers_or_guessing_causes(field, issue):
    result = evaluate(item(**{field: ''}))
    assert issue in result['discovery_review']['items'][0]['issues']
    assert result['calculated_metrics'] == {} and result['discovery_review']['launch_authorized'] is False


@pytest.mark.parametrize('field', ['lead_generation', 'lead_nurturing', 'referral_marketing', 'lifecycle_marketing'])
@pytest.mark.parametrize('mode', ['unknown', 'public_audience'])
def test_lead_or_referral_text_requires_explicit_scope_without_assuming_direct_contact(field, mode):
    proposed = {'id': 'plan', 'title': 'Activity', 'accountable_party': 'Founder', 'audience_context': 'Public audience',
        'objective': 'A goal', 'message': 'A message', 'channel_context': 'An event', 'communication_mode': mode,
        'contact_status': 'not_applicable', field: 'A declared approach'}
    current = evaluate(proposed)['discovery_review']['items'][0]
    assert 'marketing_contact_scope_unresolved' in current['issues']
    assert current['marketing_review']['communication_mode'] == mode and current['marketing_review']['send_authorized'] is False
    assert 'marketing_contact_status_incompatible' not in current['issues']


def test_public_audience_requires_no_invented_individual_consent_but_grants_no_send_right():
    proposed = {'id': 'plan', 'title': 'Public activity', 'accountable_party': 'Founder', 'audience_context': 'Public audience',
        'objective': 'A goal', 'message': 'A message', 'channel_context': 'Public display', 'communication_mode': 'public_audience',
        'contact_status': 'not_applicable', 'activity_state': 'planned'}
    current = evaluate(proposed)['discovery_review']['items'][0]
    assert not {'marketing_contact_context_missing', 'marketing_contact_status_incompatible', 'marketing_contact_basis_unconfirmed'} & set(current['issues'])
    assert not current['marketing_review']['send_authorized']


def test_targeting_and_attribution_bind_only_executed_checks():
    proposed = {'id': 'plan', 'title': 'Plan', 'accountable_party': 'Founder', 'audience_context': 'Declared audience',
        'objective': 'A goal', 'message': 'A message', 'channel_context': 'Public display', 'activity_state': 'planned'}
    assert evaluate(proposed)['applied_concepts'] == ['targeting']
    proposed['attribution'] = 'A declared credit rule to investigate'
    assert set(evaluate(proposed)['applied_concepts']) == {'targeting', 'marketing_attribution'}


def test_complete_activity_is_reviewable_not_verified_and_private_bindings_do_not_leak(client):
    _, proposed = current_item(client)
    response = compose(client, proposed)
    assert response.status_code == 200
    current = row(client)
    assert current['issues'] == [] and current['status'] == 'needs_review'
    assert set(saved().get_section('brain_context', {})['applied_concepts']) == {'targeting', 'marketing_attribution'}
    assert not any(key in str(response.get_json()) for key in ('applied_concepts', 'applied_knowledge', 'source_references', 'marketing_attribution'))


@pytest.mark.parametrize('offset,expired', [(-1, True), (0, True), (1, False)])
def test_contact_expiry_is_inclusive_and_does_not_change_reported_status(offset, expired):
    today = datetime(2026, 9, 20).date()
    current = evaluate(item(contact_until=(today + timedelta(days=offset)).isoformat()), today=today)['discovery_review']['items'][0]
    assert current['marketing_review']['contact_expired'] is expired
    assert ('marketing_contact_expired' in current['issues']) is expired
    assert current['marketing_review']['contact_status'] == 'reported_basis'


@pytest.mark.parametrize('state', ['unknown', 'not_observed', 'observed', 'mixed'])
def test_stop_and_review_dates_never_pause_or_cancel_activity(state):
    current = evaluate(item(stop_state=state, stop_observation='Reported observation', stop_observed_on='2026-09-19',
        review_on='2026-09-20'), today=datetime(2026, 9, 20).date())['discovery_review']['items'][0]
    assert current['marketing_review']['activity_state'] == 'reported_completed'
    assert current['marketing_review']['stop_state'] == state and current['marketing_review']['review_due'] is True
    assert ('marketing_stop_observed_reported' in current['issues']) is (state == 'observed')
    assert ('marketing_stop_mixed_reported' in current['issues']) is (state == 'mixed')
    assert current['marketing_review']['monitoring_active'] is False


@pytest.mark.parametrize('state', ['not_observed', 'observed', 'mixed'])
def test_known_stop_report_requires_its_own_observation_date_and_source(state):
    current = evaluate(item(stop_state=state))['discovery_review']['items'][0]
    assert {'marketing_stop_observation_missing', 'marketing_stop_needs_evidence'} <= set(current['issues'])


@pytest.mark.parametrize('patch,field,issue', [
    ({'starts_on': '2026-02-01', 'ends_on': '2026-01-01'}, 'ends_on', 'marketing_window_reversed'),
    ({'stop_observed_on': '2099-01-01'}, 'stop_observed_on', 'marketing_stop_observation_future'),
    ({'stop_observed_on': '2026-02-01', 'review_on': '2026-01-01'}, 'review_on', 'marketing_stop_review_before_observation')])
def test_invalid_temporal_meaning_is_a_saved_blocked_draft(client, patch, field, issue):
    assert compose(client, item(**patch)).status_code == 200
    current = row(client)
    assert field in current['field_errors'] and issue in current['issues'] and current['status'] == 'needs_input'


def test_future_result_observation_is_not_reported_as_current(client):
    assert compose(client, item(observed_on='2099-01-01')).status_code == 200
    assert 'observed_on' in row(client)['field_errors'] and row(client)['status'] == 'needs_input'


def test_withdrawn_contact_conditions_outrank_an_unrelated_partial_plan():
    result = evaluate_discovery({**COMMON, 'marketing_register': {'items': [{'id': 'a-first'}, item(id='z-withdrawn', title='', contact_status='withdrawn')]}}, 'marketing')
    assert result['discovery_review']['next_item_id'] == 'z-withdrawn'
    assert 'withdrawal' in result['decision'] and result['action_card']['status'] == 'blocked'


def test_source_and_contact_basis_stay_record_local(client):
    _, first = current_item(client)
    second = item(id='independent', contact_status='unknown', contact_basis='', contact_scope='', contact_origin='', evidence_links=[])
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON, 'marketing_register': {'items': [first, second]}}})
    assert response.status_code == 200
    a, b = response.get_json()['discovery_review']['items']
    assert a['evidence_status'] == 'current' and a['issues'] == []
    assert b['evidence_status'] != 'current'
    assert {'marketing_contact_context_missing', 'marketing_contact_basis_unconfirmed', 'marketing_result_needs_evidence'} <= set(b['issues'])


@pytest.mark.parametrize('strength,status', [('DIRECT', 'current'), ('BEHAVIORAL', 'current'), ('DESK_RESEARCH', 'weak'),
    ('AI_RESEARCH', 'weak'), ('INDIRECT', 'weak')])
def test_sources_keep_observation_quality_policy(client, strength, status):
    _, links = source(client, strength=strength)
    assert compose(client, item(evidence_links=links)).status_code == 200
    assert row(client)['evidence_status'] == status
    assert ('marketing_result_needs_evidence' in row(client)['issues']) is (status != 'current')


@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_source_changes_conflict_atomically_and_refresh_is_explicit(client, operation):
    evidence, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    before = snapshot()
    evidence.description = 'Changed marketing observation or contact source'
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
    {'finding': ''}, {'finding': 'verified'}, {'observed_on': '20260201'}, {'contact_until': '2026-W01-1'},
    {'contact_until': '2026-02-30'}, {'stop_observed_on': '0000-01-01'}, {'evidence_links': None},
    {'evidence_links': [{'id': True, 'basis': '0' * 64}]}, {'evidence_links': [{'id': 2147483648, 'basis': '0' * 64}]},
    {'dependency_relation_ids': None}, {'dependency_relation_ids': [True]}, {'dependency_relation_ids': ['a', 'a']},
    {'dependency_relation_ids': ['a b']}, {'dependency_relation_ids': [str(i) for i in range(51)]},
    {'activity_state': ''}, {'activity_state': 'executed'}, {'activity_state': None}, {'communication_mode': 'email'},
    {'communication_mode': ''}, {'communication_mode': True}, {'contact_status': 'approved'}, {'contact_status': ''},
    {'contact_status': True}, {'stop_state': 'detected'}, {'stop_state': ''}])
def test_strict_marketing_schema_never_coerces_invalid_states_dates_or_references(patch):
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [item(**patch)]}, 'marketing')


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('raw', ['invalid JSON', 'null', '[]', '"legacy"'])
def test_malformed_outer_inputs_block_read_success_and_both_writes(client, operation, raw):
    assert compose(client).status_code == 200
    saved().inputs_json = raw
    db.session.commit()
    before = snapshot()
    assert catalogue(client, 'marketing_demand')['last_result']['discovery_review']['malformed']
    assert write(client, item(), operation).status_code == 400 and snapshot() == before


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('bad', [None, {'items': [{'id': 'same'}, {'id': 'same'}]}, {'items': [item(contact_status='approved')]}])
def test_malformed_saved_register_survives_omitted_writes_unchanged(client, operation, bad):
    assert compose(client).status_code == 200
    saved().set_section('inputs', {**COMMON, 'marketing_register': bad})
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
    prior_register = saved().get_section('inputs', {})['marketing_register']
    values = dict(catalogue(client, 'marketing_demand')['draft_inputs']) if mode != 'omitted' else dict(COMMON)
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
    assert current['marketing_register'] == prior_register
    for key, value in extras.items():
        assert current[key] == value and type(current[key]) is type(value)
    assert all(not set(extras) & set(inputs) for inputs in captured)


def connect(client, target='venture_identity', source_id='marketing_demand', identifier='context-one', kind='informed_by', venture_id=None):
    from tests.test_component_relations import relation, put
    proposed = relation(client, target=target, source=source_id, identifier=identifier, kind=kind, venture_id=venture_id)
    response = put(client, [proposed], source_id, venture_id=venture_id)
    assert response.status_code == 200, response.get_json()
    return proposed


@pytest.mark.parametrize('kind', ['informed_by', 'depends_on'])
def test_marketing_brand_cycles_terminate_without_acknowledgment_pingpong(client, monkeypatch, kind):
    from tests.test_venture_brand import current_item as brand_item, compose as compose_brand
    from tests.test_component_relations import get
    _, brand = brand_item(client)
    _, marketing = current_item(client)
    assert compose_brand(client, brand).status_code == compose(client, marketing).status_code == 200
    connect(client, 'brand_narrative', kind=kind)
    marketing['dependency_relation_ids'] = ['context-one']
    assert compose(client, marketing).status_code == 200
    connect(client, 'marketing_demand', 'brand_narrative', identifier='back-link', kind=kind)
    brand['dependency_relation_ids'] = ['back-link']
    assert compose_brand(client, brand).status_code == 200
    connect(client, 'brand_narrative', kind=kind)
    connect(client, 'marketing_demand', 'brand_narrative', identifier='back-link', kind=kind)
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
    bases = {key: get(client, key).get_json()['relations'][0]['current_basis'] for key in ('brand_narrative', 'marketing_demand')}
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
    marketing = Service._component_dependency_snapshot(91, None, 'marketing_demand')['dependency_options'][0]
    brand = Service._component_dependency_snapshot(91, None, 'brand_narrative')['dependency_options'][0]
    assert marketing['target_component_id'] == 'purpose_mission_vision' and brand['target_component_id'] == 'venture_identity'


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
    schema = next(field for field in catalogue(client, 'marketing_demand')['inputs'] if field['key'] == 'marketing_register')
    assert schema['dependency_options'] == []
    assert compose(client, item(dependency_relation_ids=['other-scope'])).status_code == 400


def test_deleted_canonical_connection_remains_visible_until_explicit_repair(client):
    from tests.test_component_relations import put
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client)
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200
    assert put(client, [], 'marketing_demand').status_code == 200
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
    result = Service._discovery_evaluation(91, None, 'marketing_demand', {**COMMON,
        'marketing_register': {'items': [item(dependency_relation_ids=['missing'])]}}, include_dependencies=False)
    assert 'dependency_unavailable' in result['discovery_review']['items'][0]['issues']


@pytest.mark.parametrize('change', ['contact_clock', 'source_clock'])
def test_live_expiry_reaches_acknowledged_dependents_without_record_mutation(client, monkeypatch, change):
    from tests.test_component_relations import get
    evidence, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    assert versioned_post(client, '/api/v1/venture-builder/components/venture_identity/compose', json={'inputs': COMMON}).status_code == 200
    connect(client, target='marketing_demand', source_id='venture_identity')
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
    assert current['marketing_review']['contact_status'] == 'reported_basis'
    assert ('marketing_contact_expired' in current['issues']) if change == 'contact_clock' else current['evidence_status'] == 'stale'
    connection = get(client, 'venture_identity').get_json()['relations'][0]
    assert connection['current_basis'] == basis and 'target_review_needed' in connection['issues']
    assert {record.id: (record.inputs_json, record.dependencies_json, record.version, record.version_history_json)
            for record in VentureComponentRecord.query.all()} == before


@pytest.mark.parametrize('change', ['withdrawn', 'clock', 'source'])
def test_linked_brand_permission_and_evidence_conditions_propagate_without_rewriting_marketing(client, monkeypatch, change):
    from tests.test_venture_brand import current_item as brand_item, compose as compose_brand
    evidence, brand = brand_item(client, permission_until=(datetime.now(timezone.utc) + timedelta(days=2)).date().isoformat())
    assert compose_brand(client, brand).status_code == 200
    _, marketing = current_item(client)
    assert compose(client, marketing).status_code == 200
    connect(client, target='brand_narrative')
    marketing['dependency_relation_ids'] = ['context-one']
    assert compose(client, marketing).status_code == 200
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
    assert snapshot() == before and current['marketing_review']['send_authorized'] is False


@pytest.mark.parametrize('component', ['customer_system', 'problem_opportunity'])
def test_customer_and_deeper_problem_facts_propagate_without_marketing_rewrite(client, component):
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


def test_connection_edit_fences_older_marketing_draft(client):
    assert compose(client).status_code == 200
    old = saved().version
    connect(client)
    before = snapshot()
    for response in (client.post(PATH + '/compose', json={'base_version': old, 'inputs': COMMON}),
                     client.put(PATH, json={'base_version': old, 'inputs': COMMON})):
        assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'component'
        assert snapshot() == before


def test_marketing_does_not_touch_existing_consents_actions_connections_ledger_or_smtp(client, monkeypatch):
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
        raise AssertionError('A marketing record must not execute, grant consent or contact an external service')
    import requests
    monkeypatch.setattr(requests.sessions.Session, 'request', forbidden)
    monkeypatch.setattr(EmailSmtpExecutor, 'execute', forbidden)
    monkeypatch.setattr(ActionExecutionPolicyService, 'evaluate', forbidden)
    monkeypatch.setattr('src.models.data_consent_log.record_consent', forbidden)
    monkeypatch.setattr(ExternalConnection, 'activate', forbidden)
    monkeypatch.setattr(ExternalConnection, 'revoke', forbidden)
    monkeypatch.setattr(UserAction, 'transition', forbidden)
    assert compose(client, item(stop_state='observed', stop_observation='Reported condition', stop_observed_on='2026-01-11')).status_code == 200
    assert {table.name: list(db.session.execute(text('SELECT * FROM "' + table.name + '"'))) for table in tables} == before
    assert row(client)['marketing_review']['send_authorized'] is False


def test_budget_and_attribution_prose_never_rewrites_exact_economic_scenario(client):
    from tests.test_venture_economic_register import SCENARIO
    route = '/api/v1/venture-builder/components/economic_model'
    assert versioned_post(client, route + '/compose', json={'inputs': {**COMMON, **SCENARIO}}).status_code == 200
    economic = VentureComponentRecord.query.filter_by(user_id=91, component_id='economic_model', venture_id=None).one()
    before = economic.inputs_json, economic.outputs_json, economic.version, economic.version_history_json
    result = compose(client, item(planned_budget='USD 999999999999', reported_spend='EUR 12000', attribution='100% of revenue from this campaign',
        conversion='100/0', marketing_performance='Guaranteed causality')).get_json()
    assert result['calculated_metrics'] == {} and 'causal' in ' '.join(result['analysis_notes'])
    assert (economic.inputs_json, economic.outputs_json, economic.version, economic.version_history_json) == before
    assert catalogue(client, 'economic_model')['last_result']['calculated_metrics']['monthly_operating_result'] == '200'


def test_progressive_schema_has_five_groups_and_all_original_fields(client):
    schema = next(field for field in catalogue(client, 'marketing_demand')['inputs'] if field['key'] == 'marketing_register')
    assert schema['register_type'] == 'marketing' and len(schema['sections']) == 5
    keys = [field['key'] for section in schema['sections'] for field in section['fields']]
    assert len(keys) == len(set(keys)) and set(ORIGINAL) <= set(keys)
    assert schema['dependency_options'] == [] and schema['dependency_connections_writable'] is True


def test_private_headers_cover_success_validation_conflict_and_unauthorized(client, monkeypatch):
    responses = [compose(client), client.get('/api/v1/venture-builder/components'),
        compose(client, item(contact_status='approved')), client.put(PATH, json={'base_version': 1, 'inputs': {}})]
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (None, None, {'error': 'Unauthorized'}, 401))
    responses.append(client.get('/api/v1/venture-builder/components'))
    assert [response.status_code for response in responses] == [200, 200, 400, 409, 401]
    for response in responses:
        assert response.headers['Cache-Control'] == 'private, no-store' and response.headers['Referrer-Policy'] == 'no-referrer'


@pytest.mark.parametrize('state,observed,start,end,expected', [
    ('reported_completed', '2026-01-11', '2099-01-01', '2099-01-02', {'marketing_result_before_start', 'marketing_completion_before_end'}),
    ('reported_completed', '2026-01-11', '2026-01-01', '2099-01-02', {'marketing_completion_before_end'}),
    ('reported_completed', '2026-01-11', '2026-01-11', '2026-01-11', set()),
    ('in_progress', '2026-01-11', '2099-01-01', '2099-01-02', {'marketing_result_before_start'}),
    ('planned', '', '2099-01-01', '2099-01-02', set()),
])
def test_reported_dates_are_reconciled_with_plan_without_rewriting_or_blocking_drafts(client, state, observed, start, end, expected):
    proposed = item(activity_state=state, observed_on=observed, starts_on=start, ends_on=end)
    if not observed:
        proposed.update(reported_result='', reported_spend='', finding='unknown')
    response = compose(client, proposed)
    assert response.status_code == 200
    result = response.get_json()
    current = result['discovery_review']['items'][0]
    timing_codes = {'marketing_result_before_start', 'marketing_completion_before_end'}
    assert timing_codes.intersection(current['issues']) == expected
    assert result.get('field_errors', {}) == {}
    stored = saved().get_section('inputs', {})['marketing_register']['items'][0]
    assert all(stored[key] == proposed[key] for key in ('activity_state', 'observed_on', 'starts_on', 'ends_on'))
    assert current['marketing_review']['send_authorized'] is False
    if expected:
        assert 'Reconcile' in current['next_action']


@pytest.mark.parametrize('component', ['brand_narrative', 'marketing_demand'])
@pytest.mark.parametrize('field', ['current_state', 'desired_state', 'accountable_owner', 'key_assumption'])
def test_acknowledged_brand_or_marketing_target_with_missing_common_context_still_requires_review(client, component, field):
    from tests.test_component_relations import get
    from tests.test_venture_brand import current_item as brand_item, compose as compose_brand
    _, proposed = brand_item(client) if component == 'brand_narrative' else current_item(client)
    assert (compose_brand(client, proposed) if component == 'brand_narrative' else compose(client, proposed)).status_code == 200
    values = dict(catalogue(client, component)['draft_inputs'])
    values[field] = ''
    assert versioned_put(client, '/api/v1/venture-builder/components/' + component, json={'inputs': values}).status_code == 200
    review = catalogue(client, component)['last_result']
    assert review['status'] == 'needs_input' and review['missing_inputs']
    assert review['discovery_review']['items'][0]['issues'] == []
    connect(client, source_id='venture_identity', target=component)
    before = {record.id: (record.inputs_json, record.dependencies_json, record.outputs_json, record.version, record.version_history_json)
              for record in VentureComponentRecord.query.all()}
    connection = get(client, 'venture_identity').get_json()['relations'][0]
    assert connection['reviewed_basis'] == connection['current_basis']
    assert 'target_changed' not in connection['issues'] and 'target_review_needed' in connection['issues']
    assert {record.id: (record.inputs_json, record.dependencies_json, record.outputs_json, record.version, record.version_history_json)
            for record in VentureComponentRecord.query.all()} == before
