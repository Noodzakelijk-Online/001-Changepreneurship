"""Original business-model topics, descriptive exchanges and scoped offering review."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import TEXT_FIELDS, BUSINESS_MODEL_TOPICS
from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord
from src.models.venture import Venture
from src.services.venture_architecture_service import VentureArchitectureService as Service
from src.services.venture_discovery import evaluate_discovery, validate_register, offering_basis, value_basis
from tests.venture_builder_client import versioned_post, versioned_put
from tests.test_venture_discovery import COMMON, source
from tests.test_venture_value import catalogue
from tests.test_venture_offering import chain as offering_chain, compose as compose_offering

PATH = '/api/v1/venture-builder/components/business_model'
# Independently transcribed original component18, not inferred from implementation.
ORIGINAL = ('value_creation_logic', 'value_delivery_logic', 'value_capture_logic',
    'customer_relationships', 'key_activities', 'key_resources', 'key_partners', 'channels',
    'cost_structure', 'revenue_or_funding_streams', 'platform_sides', 'network_effects',
    'cross_subsidisation', 'marketplace_mechanics', 'partner_incentives', 'transaction_structure',
    'resource_flows', 'information_flows', 'money_flows', 'risk_allocation', 'business_model_dependencies')


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token',
        lambda: (SimpleNamespace(id=91), None, None, 200))


def flow(**changes):
    return {'id': 'service-exchange', 'kind': 'resource', 'from_party': 'Repair provider',
        'to_party': 'Workshop', 'description': 'A booked repair slot',
        'condition': 'Subject to staffed capacity and agreed scope', 'risk_owner': 'Named provider lead', **changes}


def item(**changes):
    now = datetime.now(timezone.utc)
    return {**{key: 'Declared ' + key for key in ORIGINAL}, 'id': 'service-model',
        'title': 'Repair coordination model', 'funding_model': 'commercial',
        'transaction_parties': 'Workshop, repair provider and coordinating venture',
        'delivery_responsibility': 'Repair provider delivers within the agreed scope',
        'funding_conditions': 'Payments contingent on agreed service conditions',
        'dependency_fallback': 'Discuss alternative delivery if a key provider is unavailable',
        'finding': 'supports', 'finding_reason': 'Founder-reported observations, not verified viability',
        'observed_on': (now - timedelta(days=1)).date().isoformat(),
        'review_on': (now + timedelta(days=14)).date().isoformat(),
        'evidence_links': [], 'offering_links': [], 'exchange_flows': [flow()], **changes}


def compose(client, proposed=None):
    return versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'business_model_register': {'items': [proposed or item()]}}})


def saved():
    return VentureComponentRecord.query.filter_by(user_id=91, venture_id=None, component_id='business_model').one()


def options(client, venture_id=None):
    return next(question for question in catalogue(client, 'business_model', venture_id)['inputs']
        if question['key'] == 'business_model_register')['offering_options']


def test_original_21_topics_and_structured_exchanges_have_public_persisted_fields(client):
    assert tuple(keys[0] for _label, keys in BUSINESS_MODEL_TOPICS) == ORIGINAL
    assert set(ORIGINAL) <= TEXT_FIELDS.get('business_model', set())
    response = compose(client)
    assert response.status_code == 200
    stored = saved().get_section('inputs', {})['business_model_register']['items'][0]
    assert all(stored[key] == item()[key] for key in ORIGINAL)
    assert stored['exchange_flows'] == [flow()]
    schema = next(question for question in catalogue(client, 'business_model')['inputs']
        if question['key'] == 'business_model_register')
    assert schema['register_type'] == 'business_model' and len(schema['sections']) == 5
    assert {field['key'] for section in schema['sections'] for field in section['fields']} == (
        TEXT_FIELDS['business_model'] - {'id'}) | {'exchange_flows'}


def test_partial_model_draft_is_evaluated_without_execution_or_launch_permission(client):
    response = compose(client, {'id': 'draft', 'exchange_flows': [{'id': 'unfinished'}]})
    assert response.status_code == 200
    assert 'discovery_review' in response.get_json()
    assert not response.get_json()['discovery_review']['launch_authorized']
    normalized = saved().get_section('inputs', {})['business_model_register']['items'][0]
    assert normalized['funding_model'] == 'unknown'
    assert normalized['exchange_flows'][0] == flow(id='unfinished', kind='unknown', from_party='', to_party='',
        description='', condition='', risk_owner='')
    assert saved().maturity_level == 'unknown' and saved().confidence_level == 'low'


def chain(client):
    problem_source, promise_source, offering_source, offering = offering_chain(client)
    assert compose_offering(client, offering).status_code == 200
    target = options(client)[0]
    assert target['status'] == 'current'
    own_source, evidence_links = source(client)
    proposed = item(evidence_links=evidence_links, offering_links=[{'id': target['id'], 'basis': target['basis']}])
    return problem_source, promise_source, offering_source, own_source, proposed


def row(client):
    return catalogue(client, 'business_model')['last_result']['discovery_review']['items'][0]


def test_full_current_model_binds_seven_bounded_methods_without_viability_or_execution(client):
    *_, proposed = chain(client)
    response = compose(client, proposed)
    assert response.status_code == 200
    data = response.get_json()
    assert row(client)['issues'] == []
    assert row(client)['offering_status'] == row(client)['evidence_status'] == 'current'
    assert row(client)['exchange_review'] == [{'id': 'service-exchange', 'kind': 'resource', 'issues': []}]
    assert set(saved().get_section('brain_context', {})['applied_concepts']) == {
        'value_creation', 'value_delivery', 'value_capture', 'business_model_canvas', 'revenue_model',
        'multi_sided_platform', 'network_effects'}
    assert all(binding['source_references'] for binding in saved().get_section('brain_context', {})['applied_knowledge'])
    assert 'applied_concepts' not in str(data) and 'applied_knowledge' not in str(data)
    assert data['status'] == 'needs_review' and data['calculated_metrics'] == {}
    assert saved().confidence_level == 'low' and saved().maturity_level == 'defined'
    assert not data['discovery_review']['launch_authorized']


@pytest.mark.parametrize('funding', ['commercial', 'noncommercial', 'mixed'])
def test_funding_models_do_not_force_platforms_or_any_exchange_kind(funding):
    proposed = item(funding_model=funding, platform_sides='', marketplace_mechanics='', network_effects='',
        cross_subsidisation='', exchange_flows=[], money_flows='')
    result = evaluate_discovery({'business_model_register': {'items': [proposed]}}, 'business_model')
    assert not result['field_errors']
    issues = result['discovery_review']['items'][0]['issues']
    assert not any(issue.startswith(('flow_', 'platform_', 'network_')) for issue in issues)
    assert 'multi_sided_platform' not in result['applied_concepts'] and 'network_effects' not in result['applied_concepts']
    assert result['calculated_metrics'] == {} and not result['discovery_review']['launch_authorized']


@pytest.mark.parametrize('key', ['title', 'value_creation_logic', 'value_delivery_logic', 'value_capture_logic',
                                'cost_structure', 'revenue_or_funding_streams'])
def test_each_core_model_topic_is_individually_checked(key):
    result = evaluate_discovery({'business_model_register': {'items': [item(**{key: ''})]}}, 'business_model')
    assert key in result['discovery_review']['items'][0]['field_errors']
    assert result['applied_concepts'] == []


@pytest.mark.parametrize('patch,issue', [
    ({'delivery_responsibility': ''}, 'delivery_responsibility_missing'),
    ({'key_activities': ''}, 'operating_inputs_missing'), ({'key_resources': ''}, 'operating_inputs_missing'),
    ({'channels': ''}, 'operating_inputs_missing'), ({'customer_relationships': ''}, 'operating_inputs_missing'),
    ({'funding_conditions': ''}, 'funding_conditions_missing'),
    ({'transaction_parties': ''}, 'transaction_parties_missing'),
    ({'transaction_structure': ''}, 'transaction_structure_missing'),
    ({'partner_incentives': ''}, 'partner_incentives_missing'),
    ({'platform_sides': ''}, 'platform_context_incomplete'),
    ({'platform_sides': ''}, 'network_effect_context_missing'),
    ({'funding_conditions': ''}, 'cross_subsidy_context_missing'),
    ({'risk_allocation': ''}, 'risk_allocation_missing'),
    ({'dependency_fallback': ''}, 'dependency_fallback_missing'),
])
def test_declared_business_arrangement_checks_are_bounded(patch, issue):
    result = evaluate_discovery({'business_model_register': {'items': [item(**patch)]}}, 'business_model')
    assert issue in result['discovery_review']['items'][0]['issues']
    assert not result['discovery_review']['launch_authorized']


@pytest.mark.parametrize('patch,issue', [
    ({'kind': 'unknown'}, 'flow_kind_unknown'), ({'from_party': ''}, 'flow_party_missing'),
    ({'to_party': ''}, 'flow_party_missing'), ({'description': ''}, 'flow_description_missing'),
    ({'condition': ''}, 'flow_condition_missing'), ({'risk_owner': ''}, 'flow_risk_owner_missing'),
    ({'to_party': ' REPAIR PROVIDER '}, 'flow_same_party_needs_review'),
])
def test_partial_and_same_party_exchanges_are_saved_and_reviewed_not_executed(client, patch, issue):
    proposed = item(exchange_flows=[flow(**patch)])
    assert compose(client, proposed).status_code == 200
    review = row(client)
    assert issue in review['issues'] and issue in review['exchange_review'][0]['issues']
    assert saved().get_section('inputs', {})['business_model_register']['items'][0]['exchange_flows'][0]['id'] == 'service-exchange'
    assert saved().confidence_level == 'low'


@pytest.mark.parametrize('kind', ['resource', 'information', 'money'])
def test_each_flow_kind_is_descriptive_and_keeps_narrative_topics_separate(client, kind):
    *_, proposed = chain(client)
    proposed['exchange_flows'] = [flow(kind=kind)]
    before = {record.id: (record.inputs_json, record.version, record.version_history_json)
        for record in VentureComponentRecord.query.filter(VentureComponentRecord.component_id != 'business_model').all()}
    assert compose(client, proposed).status_code == 200
    stored = saved().get_section('inputs', {})['business_model_register']['items'][0]
    assert stored['exchange_flows'][0]['kind'] == kind
    assert all(stored[key] == proposed[key] for key in ('resource_flows', 'information_flows', 'money_flows'))
    for record in VentureComponentRecord.query.filter(VentureComponentRecord.component_id != 'business_model').all():
        assert (record.inputs_json, record.version, record.version_history_json) == before[record.id]
    result = catalogue(client, 'business_model')['last_result']
    assert result['calculated_metrics'] == {} and not result['discovery_review']['launch_authorized']


@pytest.mark.parametrize('bad', [None, {}, 'legacy', [None], [{'id': True}], [{'id': 'invalid id'}],
    [{'id': 'one', 'kind': 'payment'}], [{'id': 'one', 'kind': ''}], [{'id': 'one', 'kind': 2}],
    [{'id': 'one', 'description': 2}], [{'id': 'one', 'description': 'x' * 2001}],
    [{'id': 'one', 'brain_context': 'private'}], [{'id': 'same'}, {'id': 'same'}],
    [{'id': str(index)} for index in range(51)]])
def test_malformed_exchange_flows_rejected_atomically_in_both_write_paths(client, bad):
    assert compose(client, {'id': 'keep'}).status_code == 200
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    body = {'inputs': {**COMMON, 'business_model_register': {'items': [item(exchange_flows=bad)]}}}
    for response in (versioned_post(client, PATH + '/compose', json=body), versioned_put(client, PATH, json=body)):
        assert response.status_code == 400
        assert (saved().inputs_json, saved().version, saved().version_history_json) == before


@pytest.mark.parametrize('write', ['compose', 'record'])
def test_whole_register_omission_preserves_nested_flows_and_item_replacement_is_explicit(client, write):
    assert compose(client).status_code == 200
    original = saved().get_section('inputs', {})['business_model_register']
    body = {'inputs': {'current_state': 'A changed common fact'}}
    response = versioned_post(client, PATH + '/compose', json=body) if write == 'compose' else versioned_put(client, PATH, json=body)
    assert response.status_code == 200
    assert saved().get_section('inputs', {})['business_model_register'] == original
    body = {'inputs': {'business_model_register': {'items': [{'id': 'service-model', 'title': 'Explicit replacement draft'}]}}}
    response = versioned_post(client, PATH + '/compose', json=body) if write == 'compose' else versioned_put(client, PATH, json=body)
    assert response.status_code == 200
    assert saved().get_section('inputs', {})['business_model_register']['items'][0]['exchange_flows'] == []


@pytest.mark.parametrize('malformed', [None, [], {}, {'items': [{'id': 'one', 'exchange_flows': [{'id': 'x'}, {'id': 'x'}]}]}])
def test_malformed_stored_register_is_not_repaired_by_reads_or_omitted_writes(client, malformed):
    assert compose(client, {'id': 'original'}).status_code == 200
    record = saved()
    values = record.get_section('inputs', {})
    values['business_model_register'] = malformed
    record.set_section('inputs', values)
    db.session.commit()
    before = (record.inputs_json, record.version, record.version_history_json)
    assert catalogue(client, 'business_model')['last_result']['discovery_review']['malformed']
    for response in (versioned_post(client, PATH + '/compose', json={'inputs': {'current_state': 'Other'}}),
                     versioned_put(client, PATH, json={'inputs': {'current_state': 'Other'}})):
        assert response.status_code == 400
        assert (record.inputs_json, record.version, record.version_history_json) == before


@pytest.mark.parametrize('field', ['current_state', 'desired_state', 'accountable_owner', 'key_assumption', 'applicability'])
def test_offering_context_change_requires_explicit_review_and_preserves_model_on_conflict(client, field):
    *_, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    initial = options(client)[0]
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    values = catalogue(client, 'offering_portfolio')['draft_inputs']
    values[field] = 'Changed offering fact'
    body = {'applicability': 'not_applicable', 'current_state': 'Excluded offering'} if field == 'applicability' else {'inputs': values}
    assert versioned_put(client, '/api/v1/venture-builder/components/offering_portfolio', json=body).status_code == 200
    refreshed = options(client)[0]
    assert refreshed['basis'] != initial['basis']
    assert row(client)['offering_status'] == 'changed'
    response = compose(client, proposed)
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'linked_evidence'
    assert (saved().inputs_json, saved().version, saved().version_history_json) == before
    proposed['offering_links'] = [{'id': refreshed['id'], 'basis': refreshed['basis']}]
    assert compose(client, proposed).status_code == 200
    assert row(client)['offering_status'] == ('needs_review' if field == 'applicability' else 'current')


@pytest.mark.parametrize('stage', ['deprecating', 'retired'])
def test_complete_deprecating_or_retired_offering_still_requires_model_review(client, stage):
    *_, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    values = catalogue(client, 'offering_portfolio')['draft_inputs']
    values['offering_register']['items'][0].update(lifecycle_stage=stage, retirement_on=(
        datetime.now(timezone.utc) + timedelta(days=7 if stage == 'deprecating' else -7)).date().isoformat())
    assert versioned_put(client, '/api/v1/venture-builder/components/offering_portfolio', json={'inputs': values}).status_code == 200
    option = options(client)[0]
    assert option['status'] == 'needs_review'
    proposed['offering_links'] = [{'id': option['id'], 'basis': option['basis']}]
    assert compose(client, proposed).status_code == 200
    assert row(client)['offering_status'] == 'needs_review'
    assert 'offering_lifecycle_needs_review' in row(client)['issues']
    assert saved().maturity_level == 'defined' and saved().confidence_level == 'low'
    assert Service.catalogue(91)['summary']['next_focus'] == 'business_model'


@pytest.mark.parametrize('layer', ['problem', 'customer', 'value', 'offering'])
@pytest.mark.parametrize('change', ['content', 'expiry'])
def test_independent_upstream_source_changes_propagate_while_model_own_evidence_stays_current(client, layer, change):
    problem_source, value_source, offering_source, _, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    if layer == 'customer':
        from src.models.ecosystem import EvidenceLedgerEntry
        customer = catalogue(client, 'customer_system')['draft_inputs']['customer_register']['items'][0]
        target = db.session.get(EvidenceLedgerEntry, customer['evidence_links'][0]['id'])
    else:
        target = {'problem': problem_source, 'value': value_source, 'offering': offering_source}[layer]
    original = options(client)[0]
    before = {record.id: (record.inputs_json, record.version, record.version_history_json) for record in VentureComponentRecord.query.all()}
    if change == 'content':
        target.description = 'Changed only this upstream observation'
    else:
        target.stale_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.session.commit()
    current = options(client)[0]
    assert current['basis'] == original['basis'] and current['status'] == 'needs_review'
    assert row(client)['evidence_status'] == 'current' and row(client)['offering_status'] == 'needs_review'
    for record in VentureComponentRecord.query.all():
        assert (record.inputs_json, record.version, record.version_history_json) == before[record.id]


@pytest.mark.parametrize('component', ['problem_opportunity', 'customer_system', 'value_proposition'])
@pytest.mark.parametrize('field', ['key_assumption', 'applicability'])
def test_intermediate_common_context_and_exclusion_propagate_without_downstream_rewrite(client, component, field):
    *_, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    protected = VentureComponentRecord.query.filter(VentureComponentRecord.component_id.in_(['offering_portfolio', 'business_model'])).all()
    before = {record.id: (record.inputs_json, record.version, record.version_history_json) for record in protected}
    values = catalogue(client, component)['draft_inputs']
    values[field] = 'Changed intermediary context'
    body = {'applicability': 'not_applicable', 'current_state': 'Excluded intermediary'} if field == 'applicability' else {'inputs': values}
    assert versioned_put(client, '/api/v1/venture-builder/components/' + component, json=body).status_code == 200
    assert row(client)['offering_status'] == 'needs_review' and row(client)['evidence_status'] == 'current'
    for record in protected:
        assert (record.inputs_json, record.version, record.version_history_json) == before[record.id]


@pytest.mark.parametrize('bad', [None, 'legacy', {'items': []}, {'items': [{'id': 'same'}, {'id': 'same'}]}])
def test_missing_or_malformed_offering_target_fails_closed_without_repair(client, bad):
    *_, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    target = VentureComponentRecord.query.filter_by(component_id='offering_portfolio').one()
    values = target.get_section('inputs', {})
    values['offering_register'] = bad
    target.set_section('inputs', values)
    db.session.commit()
    before = (target.inputs_json, saved().inputs_json, saved().version_history_json)
    assert options(client) == [] and row(client)['offering_status'] == 'unavailable'
    assert compose(client, proposed).status_code == 400
    assert (target.inputs_json, saved().inputs_json, saved().version_history_json) == before


def test_owner_venture_and_kind_scope_cannot_reuse_offering_acknowledgments(client, monkeypatch):
    *_, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    original = options(client)[0]
    second = Venture(user_id=91, venture_name='Separate model')
    foreign = Venture(user_id=92, venture_name='Foreign model')
    db.session.add_all([second, foreign])
    db.session.commit()
    assert options(client, second.id) == []
    target = VentureComponentRecord.query.filter_by(component_id='offering_portfolio', venture_id=None).one()
    scoped_target = VentureComponentRecord.query.filter_by(component_id='offering_portfolio', venture_id=second.id).one()
    scoped_target.inputs_json = target.inputs_json
    db.session.commit()
    assert options(client, second.id)[0]['id'] == original['id']
    assert options(client, second.id)[0]['basis'] != original['basis']
    proposed['evidence_links'] = []
    body = {'venture_id': second.id, 'inputs': {**COMMON, 'business_model_register': {'items': [proposed]}}}
    assert versioned_post(client, PATH + '/compose', json=body).status_code == 409
    body.update(venture_id=foreign.id, base_version=1)
    assert client.post(PATH + '/compose', json=body).status_code == 404
    normalized = validate_register(target.get_section('inputs', {})['offering_register'], 'offering')['items'][0]
    proposed['offering_links'][0]['basis'] = value_basis(normalized, user_id=91, venture_id=None,
        component_context=COMMON, applicability=target.applicability)
    assert compose(client, proposed).status_code == 409
    original_record = saved()
    before = (original_record.inputs_json, original_record.version, original_record.version_history_json)
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=92), None, None, 200))
    assert options(client) == [] and compose(client, proposed).status_code == 400
    db.session.refresh(original_record)
    assert (original_record.inputs_json, original_record.version, original_record.version_history_json) == before


def test_model_version_conflict_not_misreported_as_link_conflict(client):
    assert compose(client, {'id': 'keep'}).status_code == 200
    before = saved().inputs_json
    response = client.post(PATH + '/compose', json={'base_version': 1, 'inputs': {'business_model_register': {'items': [{'id': 'overwrite'}]}}})
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'component'
    assert saved().inputs_json == before


@pytest.mark.parametrize('write', ['compose', 'record'])
def test_changed_model_source_fails_atomically_in_both_write_paths(client, write):
    *_, own_source, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    own_source.description = 'New source contents'
    db.session.commit()
    body = {'inputs': {**COMMON, 'business_model_register': {'items': [proposed]}}}
    response = versioned_post(client, PATH + '/compose', json=body) if write == 'compose' else versioned_put(client, PATH, json=body)
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'linked_evidence'
    assert (saved().inputs_json, saved().version, saved().version_history_json) == before


@pytest.mark.parametrize('finding,issue', [('mixed', 'mixed_findings'), ('contradicts', 'contradiction_reported')])
def test_reported_findings_remain_first_in_partial_drafts(client, finding, issue):
    response = compose(client, {'id': 'disputed', 'finding': finding})
    assert response.status_code == 200 and row(client)['issues'][0] == issue
    assert Service.catalogue(91)['summary']['next_focus'] == 'business_model'


def test_unknown_private_offering_fields_are_not_exported_through_preview(client):
    chain(client)
    target = VentureComponentRecord.query.filter_by(component_id='offering_portfolio').one()
    values = target.get_section('inputs', {})
    values['brain_context'] = 'Private source method'
    target.set_section('inputs', values)
    db.session.commit()
    preview = options(client)[0]['preview']
    assert set(TEXT_FIELDS['offering']) <= set(preview)
    assert preview['component_context'] == COMMON
    assert 'Private source method' not in str(preview)
    values['offering_register']['items'][0]['brain_context'] = 'Private source method'
    target.set_section('inputs', values)
    db.session.commit()
    assert options(client) == []


def test_authentication_and_private_headers_cover_model_writes_and_catalogue(client, monkeypatch):
    for response in (compose(client), client.get('/api/v1/venture-builder/components'),
                     versioned_put(client, PATH, json={'inputs': {'business_model_register': None}})):
        assert response.status_code in {200, 400}
        assert response.headers['Cache-Control'] == 'private, no-store'
        assert response.headers['Referrer-Policy'] == 'no-referrer'
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (None, None, {'error': 'Authentication required'}, 401))
    for response in (client.post(PATH + '/compose', json={}), client.put(PATH, json={})):
        assert response.status_code == 401 and response.headers['Cache-Control'] == 'private, no-store'


def test_model_live_attention_propagates_to_component_connection_without_writing_model(client):
    *_, evidence, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    path = '/api/v1/venture-builder/components/venture_identity/connections'
    snapshot = client.get(path).get_json()
    target = next(option for option in snapshot['targets'] if option['component_id'] == 'business_model')
    relation = {'id': 'model', 'type': 'depends_on', 'target_component_id': 'business_model',
        'rationale': 'Depends on these exchanges', 'review_on': '', 'reviewed_basis': target['basis']}
    assert client.put(path, json={'base_version': snapshot['base_version'], 'relations': [relation]}).status_code == 200
    assert client.get(path).get_json()['relations'][0]['issues'] == []
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    evidence.stale_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.session.commit()
    assert 'target_review_needed' in client.get(path).get_json()['relations'][0]['issues']
    assert (saved().inputs_json, saved().version, saved().version_history_json) == before


@pytest.mark.parametrize('raw', ['unparseable legacy input', 'null', '[]', '"legacy text"'])
@pytest.mark.parametrize('write', ['compose', 'record'])
def test_malformed_raw_input_container_cannot_be_replaced_through_an_unrelated_write(client, raw, write):
    assert compose(client, {'id': 'original'}).status_code == 200
    record = saved()
    record.inputs_json = raw
    db.session.commit()
    before = (record.inputs_json, record.version, record.version_history_json)
    body = {'base_version': record.version, 'inputs': {'current_state': 'Unrelated update'}}
    response = client.post(PATH + '/compose', json=body) if write == 'compose' else client.put(PATH, json=body)
    assert response.status_code == 400
    assert response.get_json()['error_code'] == 'INVALID_DISCOVERY_REGISTER'
    db.session.refresh(record)
    assert (record.inputs_json, record.version, record.version_history_json) == before


@pytest.mark.parametrize('raw', ['unparseable legacy input', 'null', '[]', '"legacy text"'])
def test_malformed_raw_input_reads_block_prior_success_and_common_field_write_cannot_repair_it(client, raw):
    *_, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    record = saved()
    record.inputs_json = raw
    db.session.commit()
    before = (record.inputs_json, record.version, record.version_history_json)
    component = catalogue(client, 'business_model')
    assert component['last_result']['status'] == 'needs_input'
    assert component['last_result']['discovery_review']['malformed']
    assert component['last_result']['action_card']['status'] == 'blocked'
    assert component['last_result']['calculated_metrics'] == {}
    assert Service.catalogue(91)['summary']['next_focus'] == 'business_model'
    assert 'business_model' in Service._relation_live_attention(91, None, VentureComponentRecord.query.all())
    response = client.put(PATH, json={'base_version': record.version, 'current_state': 'Unrelated top-level update'})
    assert response.status_code == 400 and response.get_json()['error_code'] == 'INVALID_DISCOVERY_REGISTER'
    db.session.refresh(record)
    assert (record.inputs_json, record.version, record.version_history_json) == before


def test_valid_empty_input_container_remains_writable_new_draft(client):
    catalogue(client, 'business_model')
    assert saved().inputs_json == '{}'
    assert compose(client, {'id': 'first'}).status_code == 200
