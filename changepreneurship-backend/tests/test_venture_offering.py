"""Offering scope, declared lifecycle checks and owner-scoped promise review."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import SECTIONS, TEXT_FIELDS, OFFERING_TOPICS
from src.models.assessment import db
from src.models.venture import Venture
from src.models.mvp_logic import VentureComponentRecord
from src.services.venture_discovery import evaluate_discovery, validate_register, value_basis, customer_basis
from src.services.venture_architecture_service import VentureArchitectureService as Service
from tests.venture_builder_client import versioned_post, versioned_put
from tests.test_venture_discovery import COMMON, source
from tests.test_venture_value import customer_chain, compose as compose_value, catalogue


PATH = '/api/v1/venture-builder/components/offering_portfolio'
# Independently transcribed from original component 17, not generated from schema.
ORIGINAL = ('products', 'services', 'platforms', 'experiences', 'content', 'marketplaces',
    'memberships', 'licences', 'data_products', 'physical_products', 'digital_products',
    'hybrid_offerings', 'product_variants', 'service_packages', 'features', 'capabilities',
    'deliverables', 'skus', 'bundles', 'service_levels', 'warranties', 'guarantees',
    'documentation', 'accessibility', 'localisation', 'product_lifecycle', 'product_roadmap',
    'versioning', 'deprecation_and_retirement')


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token',
        lambda: (SimpleNamespace(id=91), None, None, 200))


def item(**changes):
    now = datetime.now(timezone.utc)
    return {**{key: 'Declared ' + key for key in ORIGINAL}, 'id': 'repair-service',
        'title': 'Repair scheduling service', 'lifecycle_stage': 'active',
        'release_version': '1.0', 'acceptance_criteria': 'Owner inspects scheduling result',
        'delivery_constraints': 'Available in staffed hours, subject to capacity',
        'support_plan': 'Named support route, limits and escalation remain subject to review',
        'transition_plan': 'Notify affected users and preserve needed information',
        'finding': 'supports', 'finding_reason': 'Founder interpretation, not independent approval',
        'observed_on': (now - timedelta(days=1)).date().isoformat(),
        'review_on': (now + timedelta(days=14)).date().isoformat(),
        'evidence_links': [], 'value_links': [], **changes}


def compose(client, proposed=None):
    return versioned_post(client, PATH + '/compose', json={'inputs': {
        **COMMON, 'offering_register': {'items': [proposed or item()]}}})


def saved():
    return VentureComponentRecord.query.filter_by(user_id=91, venture_id=None,
        component_id='offering_portfolio').one()


def options(client):
    return next(field for field in catalogue(client, 'offering_portfolio')['inputs']
        if field['key'] == 'offering_register')['value_options']


def test_all_29_original_topics_are_distinct_persisted_public_fields(client):
    assert tuple(keys[0] for _name, keys in OFFERING_TOPICS) == ORIGINAL
    assert set(ORIGINAL) <= TEXT_FIELDS.get('offering', set())
    assert len(SECTIONS['offering']) == 5
    response = compose(client)
    assert response.status_code == 200
    stored = saved().get_section('inputs', {})['offering_register']['items'][0]
    assert all(stored[key] == item()[key] for key in ORIGINAL)
    schema = next(field for field in catalogue(client, 'offering_portfolio')['inputs']
        if field['key'] == 'offering_register')
    assert schema['register_type'] == 'offering'
    assert schema['kind'] == 'discovery_register'
    assert {field['key'] for section in schema['sections'] for field in section['fields']} == TEXT_FIELDS['offering'] - {'id'}


def test_partial_offering_draft_is_saved_without_launch_or_maturity_promotion(client):
    response = compose(client, {'id': 'draft', 'title': 'An unfinished service'})
    assert response.status_code == 200
    assert 'discovery_review' in response.get_json()
    assert response.get_json()['discovery_review']['launch_authorized'] is False
    assert saved().confidence_level == 'low'
    assert saved().maturity_level == 'unknown'


def chain(client):
    problem_source, promise = customer_chain(client)
    _customer_source, customer_evidence = source(client)
    customer = catalogue(client, 'customer_system')['draft_inputs']
    customer['customer_register']['items'][0]['evidence_links'] = customer_evidence
    assert versioned_put(client, '/api/v1/venture-builder/components/customer_system', json={'inputs': customer}).status_code == 200
    customer_option = next(field for field in catalogue(client, 'value_proposition')['inputs']
        if field['key'] == 'value_register')['customer_options'][0]
    value_source, value_evidence = source(client)
    promise.update(evidence_links=value_evidence, customer_links=[{'id': customer_option['id'], 'basis': customer_option['basis']}])
    assert compose_value(client, promise).status_code == 200
    option = options(client)[0]
    assert option['status'] == 'current'
    offering_source, offering_evidence = source(client)
    proposed = item(evidence_links=offering_evidence, value_links=[{'id': option['id'], 'basis': option['basis']}])
    return problem_source, value_source, offering_source, proposed


def row(client):
    return catalogue(client, 'offering_portfolio')['last_result']['discovery_review']['items'][0]


def test_current_offering_uses_four_private_bounded_concepts_without_approval(client):
    _, _, _, proposed = chain(client)
    response = compose(client, proposed)
    assert response.status_code == 200
    result = response.get_json()
    assert row(client)['issues'] == []
    assert row(client)['value_status'] == row(client)['evidence_status'] == 'current'
    assert result['status'] == 'needs_review' and result['calculated_metrics'] == {}
    assert set(saved().get_section('brain_context', {})['applied_concepts']) == {
        'product_line', 'product_portfolio', 'product_lifecycle', 'product_roadmap'}
    assert 'applied_concepts' not in str(result) and 'applied_knowledge' not in str(result)
    assert all(binding['source_references'] for binding in saved().get_section('brain_context', {})['applied_knowledge'])
    assert not result['discovery_review']['launch_authorized']


@pytest.mark.parametrize('write', ['compose', 'record'])
def test_omitted_offering_register_preserves_original_answers(client, write):
    assert compose(client, {'id': 'draft', 'title': 'Keep this'}).status_code == 200
    original = saved().get_section('inputs', {})['offering_register']
    response = (versioned_post(client, PATH + '/compose', json={'inputs': {'current_state': 'Changed common fact'}})
        if write == 'compose' else versioned_put(client, PATH, json={'inputs': {'current_state': 'Changed common fact'}}))
    assert response.status_code == 200
    assert saved().get_section('inputs', {})['offering_register'] == original


@pytest.mark.parametrize('shape', ['products', 'services'])
def test_product_or_service_only_does_not_require_irrelevant_offering_types(shape):
    proposed = item(**{key: '' for key in ORIGINAL[:12]})
    proposed[shape] = 'Only this offering form is relevant'
    result = evaluate_discovery({'offering_register': {'items': [proposed]}}, 'offering')
    assert not result['field_errors']
    assert 'offering_shape_missing' not in result['discovery_review']['items'][0]['issues']
    normalized = validate_register({'items': [proposed]}, 'offering')['items'][0]
    assert all(not normalized[key] for key in ORIGINAL[:12] if key != shape)


@pytest.mark.parametrize('patch,issue', [
    ({**{key: '' for key in ORIGINAL[:12]}}, 'offering_shape_missing'),
    ({'deliverables': ''}, 'offering_output_missing'),
    ({'acceptance_criteria': ''}, 'acceptance_criteria_missing'),
    ({'delivery_constraints': ''}, 'delivery_conditions_missing'),
    ({'service_levels': ''}, 'delivery_conditions_missing'),
    ({'support_plan': ''}, 'support_conditions_missing'),
    ({'support_plan': ''}, 'warranty_guarantee_needs_review'),
    ({'documentation': ''}, 'documentation_missing'),
    ({'accessibility': ''}, 'accessibility_not_described'),
    ({'localisation': ''}, 'localisation_not_described'),
    ({'product_roadmap': ''}, 'roadmap_release_needs_review'),
    ({'lifecycle_stage': 'planned'}, 'roadmap_release_needs_review'),
    ({'lifecycle_stage': 'unknown'}, 'lifecycle_stage_unknown'),
    ({'release_version': ''}, 'versioning_missing'),
    ({'versioning': ''}, 'versioning_missing'),
    ({'lifecycle_stage': 'deprecating', 'transition_plan': ''}, 'transition_plan_missing'),
    ({'lifecycle_stage': 'retired'}, 'retirement_date_missing'),
    ({'lifecycle_stage': 'deprecating', 'retirement_on': '2020-01-01'}, 'retirement_date_due'),
    ({'lifecycle_stage': 'retired', 'retirement_on': '2099-01-01'}, 'retirement_date_future'),
])
def test_bounded_declared_structure_and_lifecycle_conditions(patch, issue):
    result = evaluate_discovery({'offering_register': {'items': [item(**patch)]}}, 'offering')
    assert issue in result['discovery_review']['items'][0]['issues']
    assert not result['discovery_review']['launch_authorized'] and result['calculated_metrics'] == {}


@pytest.mark.parametrize('finding,issue', [('mixed', 'mixed_findings'), ('contradicts', 'contradiction_reported')])
def test_declared_contradiction_remains_first_even_in_incomplete_draft(client, finding, issue):
    response = compose(client, {'id': 'disputed', 'finding': finding})
    assert response.status_code == 200
    assert row(client)['issues'][0] == issue
    assert Service.catalogue(91)['summary']['next_focus'] == 'offering_portfolio'


@pytest.mark.parametrize('stage', ['unknown', 'planned', 'pilot', 'active', 'deprecating', 'retired'])
def test_reported_lifecycle_does_not_transition_delete_or_execute_other_records(client, stage):
    _, _, _, proposed = chain(client)
    before = {record.id: (record.version, record.inputs_json, record.version_history_json)
        for record in VentureComponentRecord.query.filter(VentureComponentRecord.component_id != 'offering_portfolio').all()}
    proposed.update(lifecycle_stage=stage, retirement_on='2020-01-01')
    assert compose(client, proposed).status_code == 200
    # Existing compose semantics mark a complete description defined, regardless
    # of the reported lifecycle. It is never a validated/operational promotion.
    assert saved().applicability == 'unknown' and saved().maturity_level == 'defined'
    assert saved().confidence_level == 'low'
    for record in VentureComponentRecord.query.filter(VentureComponentRecord.component_id != 'offering_portfolio').all():
        assert (record.version, record.inputs_json, record.version_history_json) == before[record.id]


@pytest.mark.parametrize('change', ['content', 'expiry'])
def test_problem_only_source_condition_propagates_through_current_customer_value_and_offering(client, change):
    problem_source, _, _, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    original = options(client)[0]
    before = {record.id: (record.version, record.inputs_json, record.version_history_json) for record in VentureComponentRecord.query.all()}
    if change == 'content':
        problem_source.description = 'Underlying problem observation changed'
    else:
        problem_source.stale_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.session.commit()
    current = options(client)[0]
    assert current['basis'] == original['basis']
    assert current['preview']['evidence_status'] == 'current'
    assert current['preview']['customer_status'] == 'needs_review'
    assert row(client)['evidence_status'] == 'current' and row(client)['value_status'] == 'needs_review'
    assert 'value_link_needs_review' in row(client)['issues']
    assert Service.catalogue(91)['summary']['next_focus'] == 'offering_portfolio'
    for record in VentureComponentRecord.query.all():
        assert (record.version, record.inputs_json, record.version_history_json) == before[record.id]


@pytest.mark.parametrize('field', ['current_state', 'desired_state', 'accountable_owner', 'key_assumption', 'applicability'])
def test_value_common_context_changes_require_explicit_review_not_rebase(client, field):
    _, _, _, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    old = options(client)[0]
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    values = catalogue(client, 'value_proposition')['draft_inputs']
    values[field] = 'Changed ' + field
    body = {'applicability': 'not_applicable', 'current_state': 'Explicitly excluded'} if field == 'applicability' else {'inputs': values}
    assert versioned_put(client, '/api/v1/venture-builder/components/value_proposition', json=body).status_code == 200
    current = options(client)[0]
    assert current['basis'] != old['basis']
    assert row(client)['value_status'] == 'changed'
    response = compose(client, proposed)
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'linked_evidence'
    assert (saved().inputs_json, saved().version, saved().version_history_json) == before
    proposed['value_links'] = [{'id': current['id'], 'basis': current['basis']}]
    assert compose(client, proposed).status_code == 200
    assert row(client)['value_status'] == ('needs_review' if field == 'applicability' else 'current')


@pytest.mark.parametrize('malformed', [None, 'legacy', {'items': []}, {'items': [{'id': 'same'}, {'id': 'same'}]}])
def test_malformed_or_missing_value_target_fails_closed_preserving_both_records(client, malformed):
    _, _, _, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    target = VentureComponentRecord.query.filter_by(component_id='value_proposition').one()
    values = target.get_section('inputs', {})
    values['value_register'] = malformed
    target.set_section('inputs', values)
    db.session.commit()
    before = (target.inputs_json, saved().inputs_json, saved().version_history_json)
    assert options(client) == []
    assert row(client)['value_status'] == 'unavailable'
    assert compose(client, proposed).status_code == 400
    assert (target.inputs_json, saved().inputs_json, saved().version_history_json) == before


@pytest.mark.parametrize('malformed', [None, [], {}, {'items': [{'id': 'same'}, {'id': 'same'}]}])
def test_malformed_offering_omission_does_not_repair_or_replace_original(client, malformed):
    assert compose(client, {'id': 'draft'}).status_code == 200
    record = saved()
    values = record.get_section('inputs', {})
    values['offering_register'] = malformed
    record.set_section('inputs', values)
    db.session.commit()
    before = (record.inputs_json, record.version, record.version_history_json)
    assert catalogue(client, 'offering_portfolio')['last_result']['discovery_review']['malformed']
    for path in (PATH, PATH + '/compose'):
        response = (versioned_post(client, path, json={'inputs': {'current_state': 'New'}}) if path.endswith('compose')
            else versioned_put(client, path, json={'inputs': {'current_state': 'New'}}))
        assert response.status_code == 400
        assert (record.inputs_json, record.version, record.version_history_json) == before


@pytest.mark.parametrize('patch', [
    {'lifecycle_stage': 'growth'}, {'lifecycle_stage': ''}, {'retirement_on': '2026-02-30'},
    {'retirement_on': '2026-1-2'}, {'services': 42}, {'title': 'x' * 2001},
    {'id': True}, {'brain_context': 'private'}, {'value_links': [{'id': 'one', 'basis': 'x' * 64}]},
    {'value_links': [{'id': 'one', 'basis': 'a' * 64, 'extra': True}]},
])
def test_invalid_shape_rejected_atomically_for_both_write_paths(client, patch):
    assert compose(client, {'id': 'original'}).status_code == 200
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    body = {'inputs': {**COMMON, 'offering_register': {'items': [item(**patch)]}}}
    for response in (versioned_post(client, PATH + '/compose', json=body), versioned_put(client, PATH, json=body)):
        assert response.status_code == 400
        assert (saved().inputs_json, saved().version, saved().version_history_json) == before


def test_owner_scope_and_value_namespace_fail_closed(client, monkeypatch):
    _, _, _, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    original = saved()
    before = (original.inputs_json, original.version, original.version_history_json)
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=92), None, None, 200))
    assert options(client) == []
    proposed['evidence_links'] = []
    assert compose(client, proposed).status_code == 400
    db.session.refresh(original)
    assert (original.inputs_json, original.version, original.version_history_json) == before


def test_value_fingerprint_is_bound_to_type_owner_venture_and_common_context():
    inputs = {'item': {'id': 'same'}, 'user_id': 91, 'venture_id': None,
        'component_context': COMMON, 'applicability': 'unknown'}
    digest = value_basis(**inputs)
    assert digest != customer_basis(**inputs)
    for key, value in [('user_id', 92), ('venture_id', 4), ('component_context', {**COMMON, 'key_assumption': 'Different'}),
                       ('applicability', 'not_applicable')]:
        assert digest != value_basis(**{**inputs, key: value})


def test_source_version_conflict_distinct_from_snapshot_conflict(client):
    assert compose(client, {'id': 'first'}).status_code == 200
    before = saved().inputs_json
    response = client.post(PATH + '/compose', json={'base_version': 1, 'inputs': {'offering_register': {'items': [{'id': 'overwrite'}]}}})
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'component'
    assert saved().inputs_json == before


def test_snapshot_only_includes_allowlisted_reviewable_business_fields(client):
    chain(client)
    target = VentureComponentRecord.query.filter_by(component_id='value_proposition').one()
    values = target.get_section('inputs', {})
    values['brain_context'] = {'secret': 'private-routing'}
    target.set_section('inputs', values)
    db.session.commit()
    option = options(client)[0]
    assert set(TEXT_FIELDS['value']) <= set(option['preview'])
    assert option['preview']['component_context'] == COMMON
    assert 'private-routing' not in str(option)
    values['value_register']['items'][0]['brain_context'] = 'unsafe'
    target.set_section('inputs', values)
    db.session.commit()
    assert options(client) == []


def test_live_offering_conditions_propagate_into_component_connections(client):
    _, _, evidence, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    path = '/api/v1/venture-builder/components/venture_identity/connections'
    snapshot = client.get(path).get_json()
    target = next(option for option in snapshot['targets'] if option['component_id'] == 'offering_portfolio')
    relation = {'id': 'offering', 'type': 'depends_on', 'target_component_id': 'offering_portfolio',
        'rationale': 'Depends on this offering', 'review_on': '', 'reviewed_basis': target['basis']}
    assert client.put(path, json={'base_version': snapshot['base_version'], 'relations': [relation]}).status_code == 200
    assert client.get(path).get_json()['relations'][0]['issues'] == []
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    evidence.stale_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.session.commit()
    assert 'target_review_needed' in client.get(path).get_json()['relations'][0]['issues']
    assert (saved().inputs_json, saved().version, saved().version_history_json) == before


@pytest.mark.parametrize('field', ['product_variants', 'service_packages', 'bundles'])
def test_product_line_shape_requires_delivery_and_acceptance_context(field):
    proposed = item(**{key: '' for key in ('product_variants', 'service_packages', 'bundles',
        'features', 'capabilities', 'skus', 'deliverables', 'acceptance_criteria')})
    proposed[field] = 'A declared package requiring an outcome and acceptance rule'
    result = evaluate_discovery({'offering_register': {'items': [proposed]}}, 'offering')
    assert {'offering_output_missing', 'acceptance_criteria_missing'} <= set(result['discovery_review']['items'][0]['issues'])
    assert result['applied_concepts'] == []


@pytest.mark.parametrize('write', ['compose', 'record'])
def test_changed_own_source_and_value_snapshot_fail_atomically_on_all_writes(client, write):
    _, _, evidence, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    evidence.description = 'Changed direct offering source'
    db.session.commit()
    body = {'inputs': {**COMMON, 'offering_register': {'items': [proposed]}}}
    response = (versioned_post(client, PATH + '/compose', json=body) if write == 'compose'
        else versioned_put(client, PATH, json=body))
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'linked_evidence'
    assert (saved().inputs_json, saved().version, saved().version_history_json) == before


def test_owned_and_foreign_venture_sources_cannot_be_reused(client):
    _, _, _, proposed = chain(client)
    owned = Venture(user_id=91, venture_name='Separate offering scope')
    foreign = Venture(user_id=92, venture_name='Foreign offering scope')
    db.session.add_all([owned, foreign])
    db.session.commit()
    assert next(field for field in catalogue(client, 'offering_portfolio', owned.id)['inputs']
        if field['key'] == 'offering_register')['value_options'] == []
    proposed['evidence_links'] = []
    body = {'venture_id': owned.id, 'inputs': {**COMMON, 'offering_register': {'items': [proposed]}}}
    assert versioned_post(client, PATH + '/compose', json=body).status_code == 400
    body.update(venture_id=foreign.id, base_version=1)
    assert client.post(PATH + '/compose', json=body).status_code == 404


def test_bounded_register_and_duplicate_identity_are_rejected_before_mutation(client):
    assert compose(client, {'id': 'keep'}).status_code == 200
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    for rows in ([{'id': 'duplicate'}, {'id': 'duplicate'}], [{'id': str(index)} for index in range(51)]):
        body = {'inputs': {'offering_register': {'items': rows}}}
        assert versioned_post(client, PATH + '/compose', json=body).status_code == 400
        assert (saved().inputs_json, saved().version, saved().version_history_json) == before


def test_changed_value_item_then_explicit_review_does_not_claim_fit_or_rewrite_upstream(client):
    _, _, _, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    promise = catalogue(client, 'value_proposition')['draft_inputs']
    promise['value_register']['items'][0]['value_promise'] = 'A materially different promised outcome'
    assert versioned_put(client, '/api/v1/venture-builder/components/value_proposition', json={'inputs': promise}).status_code == 200
    upstream = VentureComponentRecord.query.filter_by(component_id='value_proposition').one()
    before = (upstream.inputs_json, upstream.version, upstream.version_history_json)
    assert compose(client, proposed).status_code == 409
    option = options(client)[0]
    proposed['value_links'] = [{'id': option['id'], 'basis': option['basis']}]
    response = versioned_put(client, PATH, json={'inputs': {**COMMON, 'offering_register': {'items': [proposed]}}})
    assert response.status_code == 200 and row(client)['value_status'] == 'current'
    assert row(client)['status'] == 'needs_review'
    assert (upstream.inputs_json, upstream.version, upstream.version_history_json) == before


def test_date_observation_checks_do_not_accept_future_or_reversed_report_dates():
    result = evaluate_discovery({'offering_register': {'items': [item(observed_on='2099-01-01', review_on='2020-01-01')]}}, 'offering')
    errors = result['discovery_review']['items'][0]['field_errors']
    assert {'observed_on', 'review_on'} <= set(errors)
    assert result['applied_concepts'] == []


def test_due_retirement_is_prioritized_without_execution():
    current = item(id='a-current', lifecycle_stage='active')
    due = item(id='z-due', lifecycle_stage='deprecating', retirement_on='2020-01-01')
    linked = {'id': 'promise', 'basis': 'a' * 64}
    for proposed in (current, due):
        proposed['value_links'] = [linked]
    result = evaluate_discovery({'offering_register': {'items': [current, due]}}, 'offering',
        value_options=[{**linked, 'status': 'current'}])
    assert result['discovery_review']['next_item_id'] == 'z-due'
    assert 'retirement' in result['decision']
    assert not result['discovery_review']['launch_authorized']


@pytest.mark.parametrize('component', ['customer_system', 'problem_opportunity'])
@pytest.mark.parametrize('field', ['current_state', 'desired_state', 'accountable_owner', 'key_assumption', 'applicability'])
def test_intermediate_context_changes_propagate_without_rewriting_offering_or_promise(client, component, field):
    _, _, _, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    original_option = options(client)[0]
    protected = VentureComponentRecord.query.filter(VentureComponentRecord.component_id.in_(
        ['offering_portfolio', 'value_proposition'])).all()
    before = {record.id: (record.inputs_json, record.version, record.version_history_json) for record in protected}
    values = catalogue(client, component)['draft_inputs']
    values[field] = 'Changed upstream common context'
    body = {'applicability': 'not_applicable', 'current_state': 'Explicit exclusion'} if field == 'applicability' else {'inputs': values}
    assert versioned_put(client, '/api/v1/venture-builder/components/' + component, json=body).status_code == 200
    current = options(client)[0]
    assert current['basis'] == original_option['basis']
    assert current['preview']['evidence_status'] == 'current'
    assert current['preview']['customer_status'] in {'changed', 'needs_review'}
    assert row(client)['value_status'] == 'needs_review' and row(client)['evidence_status'] == 'current'
    for record in protected:
        assert (record.inputs_json, record.version, record.version_history_json) == before[record.id]


def test_customer_only_source_expiry_propagates_through_current_value_and_offering(client):
    chain_sources = chain(client)
    proposed = chain_sources[3]
    assert compose(client, proposed).status_code == 200
    from src.models.ecosystem import EvidenceLedgerEntry
    customer = catalogue(client, 'customer_system')['draft_inputs']['customer_register']['items'][0]
    customer_source = db.session.get(EvidenceLedgerEntry, customer['evidence_links'][0]['id'])
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    original = options(client)[0]
    customer_source.stale_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.session.commit()
    current = options(client)[0]
    assert current['basis'] == original['basis'] and current['status'] == 'needs_review'
    assert current['preview']['evidence_status'] == 'current'
    assert row(client)['value_status'] == 'needs_review' and row(client)['evidence_status'] == 'current'
    assert (saved().inputs_json, saved().version, saved().version_history_json) == before


def test_same_promise_identity_in_owned_ventures_and_wrong_kind_basis_are_rejected(client):
    _, _, _, proposed = chain(client)
    original = options(client)[0]
    second = Venture(user_id=91, venture_name='Second owned context')
    db.session.add(second)
    db.session.commit()
    Service.catalogue(91, second.id)
    original_record = VentureComponentRecord.query.filter_by(component_id='value_proposition', venture_id=None).one()
    second_record = VentureComponentRecord.query.filter_by(component_id='value_proposition', venture_id=second.id).one()
    second_record.inputs_json = original_record.inputs_json
    db.session.commit()
    separate = next(field for field in catalogue(client, 'offering_portfolio', second.id)['inputs']
        if field['key'] == 'offering_register')['value_options'][0]
    assert separate['id'] == original['id'] and separate['basis'] != original['basis']
    proposed['evidence_links'] = []
    body = {'venture_id': second.id, 'inputs': {**COMMON, 'offering_register': {'items': [proposed]}}}
    response = versioned_post(client, PATH + '/compose', json=body)
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'linked_evidence'
    normalized = validate_register(original_record.get_section('inputs', {})['value_register'], 'value')['items'][0]
    wrong_kind = customer_basis(normalized, user_id=91, venture_id=None,
        component_context=COMMON, applicability=original_record.applicability)
    proposed['value_links'] = [{'id': original['id'], 'basis': wrong_kind}]
    response = compose(client, proposed)
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'linked_evidence'


def test_unauthenticated_offering_writes_and_scope_reads_return_private_errors(client, monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token',
        lambda: (None, None, {'error': 'Authentication required'}, 401))
    for response in (client.post(PATH + '/compose', json={}), client.put(PATH, json={}),
                     client.get('/api/v1/venture-builder/components')):
        assert response.status_code == 401
        assert 'private' in response.headers.get('Cache-Control', '')
        assert 'no-store' in response.headers.get('Cache-Control', '')
        assert response.headers.get('Referrer-Policy') == 'no-referrer'
