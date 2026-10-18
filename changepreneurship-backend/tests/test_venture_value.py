"""Value promises: original scope, bounded evaluation and real scoped writes."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import hashlib
import json

import pytest

from src.data.discovery_fields import VALUE_TOPICS, TEXT_FIELDS
from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord
from src.models.venture import Venture
from src.services.venture_architecture_service import VentureArchitectureService as Service
from src.services.venture_discovery import evaluate_discovery, validate_register
from tests.venture_builder_client import versioned_post, versioned_put
from tests.test_venture_discovery import COMMON, PROBLEM, CUSTOMER, source


PATH = '/api/v1/venture-builder/components/value_proposition'
# Independently transcribed original component 16, goal-objective.md 3046-3073.
ORIGINAL = (
    ('Target stakeholder', 'target_stakeholder'),
    ('Stakeholder job or desired outcome', 'stakeholder_job'),
    ('Value promise', 'value_promise'),
    ('Functional benefits', 'functional_benefits'), ('Economic benefits', 'economic_benefits'),
    ('Emotional benefits', 'emotional_benefits'), ('Social benefits', 'social_benefits'),
    ('Impact benefits', 'impact_benefits'), ('Pain relievers', 'pain_relievers'),
    ('Gain creators', 'gain_creators'), ('Differentiators', 'differentiators'),
    ('Points of parity', 'points_of_parity'), ('Points of difference', 'points_of_difference'),
    ('Reason to believe', 'reason_to_believe'), ('Supporting proof', 'supporting_proof'),
    ('Positioning statement', 'positioning_statement'), ('Category position', 'category_position'),
    ('Brand promise', 'brand_promise'), ('Claims', 'claims'),
    ('Claim substantiation', 'claim_substantiation'), ('Value-proposition tests', 'value_proposition_tests'),
)


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token',
                        lambda: (SimpleNamespace(id=91), None, None, 200))


def catalogue(client, component='value_proposition', venture_id=None):
    response = client.get('/api/v1/venture-builder/components',
                          query_string={} if venture_id is None else {'venture_id': venture_id})
    assert response.status_code == 200
    return next(item for item in response.get_json()['components'] if item['id'] == component)


def customer_options(client, venture_id=None):
    return next(field for field in catalogue(client, venture_id=venture_id)['inputs']
                if field['key'] == 'value_register')['customer_options']


def item(**changes):
    now = datetime.now(timezone.utc)
    return {**{key: 'Declared ' + name.lower() for name, key in ORIGINAL},
            'id': 'repair-promise', 'title': 'Reliable repair access',
            'alternative_context': 'Compare with waiting or replacing equipment in independent workshops',
            'test_stage': 'observed', 'test_hypothesis': 'Operators can schedule a repair without repeated calls',
            'test_method': 'Observe a bounded synthetic scheduling trial',
            'test_measure': 'Record elapsed scheduling time and unsuccessful attempts',
            'test_decision_rule': 'Review the promise if operators cannot complete the scheduling task',
            'observed_result': 'Synthetic observed completion; no commercial demand inference',
            'finding': 'supports', 'finding_reason': 'Founder interpretation of the bounded synthetic observation',
            'observed_on': (now - timedelta(days=1)).date().isoformat(),
            'review_on': (now + timedelta(days=14)).date().isoformat(),
            'evidence_links': [], 'customer_links': [], **changes}


def compose(client, proposal=None, *, common=None, venture_id=None, version=None):
    body = {'inputs': {**(COMMON if common is None else common),
                       'value_register': {'items': [proposal if proposal is not None else item()]}}}
    if venture_id is not None:
        body['venture_id'] = venture_id
    if version is None:
        return versioned_post(client, PATH + '/compose', json=body)
    return client.post(PATH + '/compose', json={**body, 'base_version': version})


def customer_chain(client):
    evidence, links = source(client)
    observed = {key: item()[key] for key in ('finding', 'finding_reason', 'observed_on', 'review_on')}
    problem = {**deepcopy(PROBLEM), **observed, 'evidence_links': links}
    response = versioned_post(client, '/api/v1/venture-builder/components/problem_opportunity/compose',
        json={'inputs': {**COMMON, 'problem_register': {'items': [problem]}}})
    assert response.status_code == 200
    options = next(field for field in catalogue(client, 'customer_system')['inputs'] if field['key'] == 'customer_register')['problem_options']
    customer = {**deepcopy(CUSTOMER), **observed, 'needs': 'Reliable access', 'pains': 'Repeated calls',
                'gains': 'Clear scheduling', 'evidence_links': links,
                'problem_links': [{'id': options[0]['id'], 'basis': options[0]['basis']}]}
    response = versioned_post(client, '/api/v1/venture-builder/components/customer_system/compose',
        json={'inputs': {**COMMON, 'customer_register': {'items': [customer]}}})
    assert response.status_code == 200
    option = customer_options(client)[0]
    assert option['status'] == 'current'
    return evidence, item(evidence_links=links, customer_links=[{'id': option['id'], 'basis': option['basis']}])


def saved_record():
    return VentureComponentRecord.query.filter_by(user_id=91, venture_id=None, component_id='value_proposition').one()


def review(client):
    return catalogue(client)['last_result']['discovery_review']['items'][0]


def test_all_original_21_topics_have_distinct_public_persisted_fields(client):
    assert tuple((name, keys[0]) for name, keys in VALUE_TOPICS) == ORIGINAL
    response = compose(client)
    assert response.status_code == 200
    stored = saved_record().get_section('inputs', {})['value_register']['items'][0]
    assert all(stored[key] == item()[key] for _, key in ORIGINAL)
    metadata = next(field for field in catalogue(client)['inputs'] if field['key'] == 'value_register')
    assert metadata['kind'] == 'discovery_register' and metadata['register_type'] == 'value'
    assert len(metadata['sections']) == 5
    fields = {field['key'] for section in metadata['sections'] for field in section['fields']}
    assert fields == TEXT_FIELDS['value'] - {'id'}
    assert {key for _, key in ORIGINAL} <= fields


@pytest.mark.parametrize('write', ['compose', 'record'])
def test_partial_draft_and_distinct_beneficiary_outcome_roundtrip_without_promotion(client, write):
    proposed = {'id': 'public-benefit', 'title': 'Access for beneficiaries',
                'target_stakeholder': 'Residents, including people who do not pay',
                'stakeholder_job': 'Access essential support without an online account',
                'impact_benefits': 'A proposed inclusion benefit, not yet verified'}
    response = (compose(client, proposed, common={}) if write == 'compose' else versioned_put(
        client, PATH, json={'inputs': {'value_register': {'items': [proposed]}}}))
    assert response.status_code == 200
    stored = saved_record()
    proposal = stored.get_section('inputs', {})['value_register']['items'][0]
    assert proposal['impact_benefits'] == proposed['impact_benefits']
    assert proposal['finding'] == proposal['test_stage'] == 'unknown'
    assert proposal['customer_links'] == proposal['evidence_links'] == []
    assert stored.confidence_level == 'low' and stored.maturity_level == 'unknown'
    assert stored.applicability == 'unknown'
    assert not catalogue(client)['last_result']['discovery_review']['launch_authorized']


def test_full_current_report_uses_six_private_concepts_without_asserting_fit_or_legal_validity(client):
    _, proposed = customer_chain(client)
    response = compose(client, proposed)
    assert response.status_code == 200
    data = response.get_json()
    row = data['discovery_review']['items'][0]
    assert row['issues'] == [] and row['customer_status'] == row['evidence_status'] == 'current'
    assert row['status'] == data['status'] == 'needs_review'
    assert data['discovery_review']['launch_authorized'] is False
    assert data['calculated_metrics'] == {}
    record = saved_record()
    assert record.confidence_level == 'low'
    assert set(record.get_section('brain_context', {})['applied_concepts']) == {
        'value_proposition', 'value_proposition_canvas', 'positioning', 'points_of_parity', 'points_of_difference', 'assumption_testing'}
    assert all(entry['source_references'] for entry in record.get_section('brain_context', {})['applied_knowledge'])
    assert 'applied_concepts' not in str(data) and 'Value Proposition Canvas' not in str(data)
    assert any('advertising legality' in note for note in data['analysis_notes'])


@pytest.mark.parametrize('write', ['compose', 'record'])
def test_omitted_register_preserves_existing_answers(client, write):
    assert compose(client, {'id': 'one', 'title': 'Keep this draft'}).status_code == 200
    before = saved_record().get_section('inputs', {})['value_register']
    response = (versioned_post(client, PATH + '/compose', json={'inputs': {'current_state': 'Only this changed'}})
                if write == 'compose' else versioned_put(client, PATH, json={'inputs': {'current_state': 'Only this changed'}}))
    assert response.status_code == 200
    assert saved_record().get_section('inputs', {})['value_register'] == before


@pytest.mark.parametrize('field', ['title', 'target_stakeholder', 'stakeholder_job', 'value_promise'])
def test_each_core_promise_field_is_checked_without_claiming_narrative_truth(field):
    result = evaluate_discovery({'value_register': {'items': [item(**{field: ''})]}}, 'value')
    assert field in result['discovery_review']['items'][0]['field_errors']
    assert result['status'] == 'needs_input' and result['applied_concepts'] == []


@pytest.mark.parametrize('finding,issue', [('contradicts', 'contradiction_reported'), ('mixed', 'mixed_findings')])
def test_reported_contradiction_or_mixed_findings_outrank_partial_draft_gaps(client, finding, issue):
    response = compose(client, {'id': 'disputed', 'finding': finding}, common={})
    assert response.status_code == 200
    data = response.get_json()
    assert data['status'] == 'needs_input'
    assert data['discovery_review']['items'][0]['issues'][0] == issue
    assert ('contradiction' if finding == 'contradicts' else 'mixed') in data['decision']
    assert data['discovery_review']['next_item_id'] == 'disputed'
    assert Service.catalogue(91)['summary']['next_focus'] == 'value_proposition'


@pytest.mark.parametrize('patch,issue', [
    ({'functional_benefits': '', 'economic_benefits': '', 'emotional_benefits': '', 'social_benefits': '', 'impact_benefits': ''}, 'benefits_not_described'),
    ({'reason_to_believe': ''}, 'proof_not_described'), ({'supporting_proof': ''}, 'proof_not_described'),
    ({'claim_substantiation': ''}, 'claim_substantiation_missing'),
    ({'alternative_context': ''}, 'positioning_context_missing'),
    ({'category_position': ''}, 'positioning_context_missing'),
    ({'positioning_statement': ''}, 'positioning_context_missing'),
    ({'points_of_parity': ''}, 'parity_difference_need_review'),
    ({'points_of_difference': ''}, 'parity_difference_need_review'),
])
def test_bounded_proof_and_comparison_context_checks(patch, issue):
    result = evaluate_discovery({'value_register': {'items': [item(**patch)]}}, 'value')
    assert issue in result['discovery_review']['items'][0]['issues']
    assert result['calculated_metrics'] == {} and not result['discovery_review']['launch_authorized']


def test_pain_and_gain_checks_use_declared_current_customer_context_not_text_similarity():
    proposed = item(customer_links=[{'id': 'segment', 'basis': 'a' * 64}])
    option = {'id': 'segment', 'basis': 'a' * 64, 'status': 'current', 'preview': {'pains': '', 'gains': ''}}
    result = evaluate_discovery({'value_register': {'items': [proposed]}}, 'value', customer_options=[option])
    assert {'pain_relief_context_missing', 'gain_creation_context_missing'} <= set(result['discovery_review']['items'][0]['issues'])
    option['preview'] = {'pains': 'A different narrative cannot prove alignment', 'gains': 'Another narrative'}
    result = evaluate_discovery({'value_register': {'items': [proposed]}}, 'value', customer_options=[option])
    assert not {'pain_relief_context_missing', 'gain_creation_context_missing'}.intersection(result['discovery_review']['items'][0]['issues'])
    assert result['calculated_metrics'] == {} and result['status'] == 'needs_review'
    option['basis'] = 'b' * 64
    result = evaluate_discovery({'value_register': {'items': [proposed]}}, 'value', customer_options=[option])
    assert {'pain_relief_context_missing', 'gain_creation_context_missing', 'customer_link_needs_review'} <= set(result['discovery_review']['items'][0]['issues'])


@pytest.mark.parametrize('stage', ['unknown', 'planned', 'running'])
def test_unobserved_test_cannot_be_counted_as_reported_support(stage):
    result = evaluate_discovery({'value_register': {'items': [item(test_stage=stage)]}}, 'value')
    review_row = result['discovery_review']['items'][0]
    assert 'test_not_observed' in review_row['issues']
    assert 'test_stage' in review_row['field_errors']
    assert 'claims_need_evidence' in review_row['issues']
    assert result['applied_concepts'] == []


@pytest.mark.parametrize('field', ['test_hypothesis', 'test_method', 'test_measure', 'test_decision_rule', 'observed_result', 'observed_on'])
def test_observed_test_requires_declared_design_result_and_date(field):
    result = evaluate_discovery({'value_register': {'items': [item(**{field: ''})]}}, 'value')
    assert field in result['discovery_review']['items'][0]['field_errors']
    assert result['applied_concepts'] == []


def test_unknown_observed_finding_due_review_and_future_date_remain_visible():
    now = datetime.now(timezone.utc).date()
    result = evaluate_discovery({'value_register': {'items': [item(finding='unknown',
        observed_on=(now + timedelta(days=1)).isoformat(), review_on=now.isoformat())]}}, 'value')
    row = result['discovery_review']['items'][0]
    assert {'finding_not_established', 'test_finding_missing', 'review_due'} <= set(row['issues'])
    assert {'observed_on', 'review_on'} <= set(row['field_errors'])


@pytest.mark.parametrize('patch', [
    {'test_stage': ''}, {'test_stage': 'completed'}, {'test_stage': True}, {'claims': {}},
    {'observed_on': '2026-02-30'}, {'customer_links': None}, {'customer_links': [{'id': 'segment', 'basis': 'a'}]},
    {'customer_links': [{'id': True, 'basis': 'a' * 64}]},
    {'customer_links': [{'id': 'segment', 'basis': 'a' * 64}] * 2},
    {'brain_context': {'secret': 'not-a-public-field'}}, {'id': 'bad id'},
])
@pytest.mark.parametrize('write', ['compose', 'record'])
def test_invalid_shapes_rejected_atomically_on_both_write_paths(client, patch, write):
    assert compose(client, {'id': 'keep', 'title': 'Keep original'}).status_code == 200
    record = saved_record()
    before = (record.inputs_json, record.version, record.version_history_json)
    proposed = item(**patch)
    response = (compose(client, proposed) if write == 'compose' else
                versioned_put(client, PATH, json={'inputs': {**COMMON, 'value_register': {'items': [proposed]}}}))
    assert response.status_code == 400 and response.get_json()['error_code'] == 'INVALID_DISCOVERY_REGISTER'
    db.session.refresh(record)
    assert (record.inputs_json, record.version, record.version_history_json) == before


@pytest.mark.parametrize('write', ['compose', 'record'])
def test_stale_customer_link_preserves_value_draft_then_requires_explicit_new_snapshot(client, write):
    _, proposed = customer_chain(client)
    assert compose(client, proposed).status_code == 200
    record = saved_record()
    before = (record.inputs_json, record.version, record.version_history_json)
    customer = catalogue(client, 'customer_system')['draft_inputs']
    customer['customer_register']['items'][0]['title'] = 'Changed customer definition'
    assert versioned_put(client, '/api/v1/venture-builder/components/customer_system', json={'inputs': customer}).status_code == 200
    response = (compose(client, proposed) if write == 'compose' else
                versioned_put(client, PATH, json={'inputs': {**COMMON, 'value_register': {'items': [proposed]}}}))
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'linked_evidence'
    db.session.refresh(record)
    assert (record.inputs_json, record.version, record.version_history_json) == before
    assert review(client)['customer_status'] == 'changed'
    option = customer_options(client)[0]
    proposed['customer_links'] = [{'id': option['id'], 'basis': option['basis']}]
    assert compose(client, proposed).status_code == 200
    assert review(client)['customer_status'] == 'current'


@pytest.mark.parametrize('field', ['current_state', 'desired_state', 'accountable_owner', 'key_assumption'])
def test_customer_common_context_is_reviewable_and_part_of_snapshot(client, field):
    _, proposed = customer_chain(client)
    assert compose(client, proposed).status_code == 200
    original = customer_options(client)[0]
    values = catalogue(client, 'customer_system')['draft_inputs']
    values[field] = 'Meaningfully changed ' + field
    assert versioned_put(client, '/api/v1/venture-builder/components/customer_system', json={'inputs': values}).status_code == 200
    refreshed = customer_options(client)[0]
    assert refreshed['basis'] != original['basis']
    assert refreshed['preview']['component_context'][field] == values[field]
    assert compose(client, proposed).status_code == 409


def test_live_problem_and_source_changes_propagate_without_rewriting_value_or_customers(client):
    evidence, proposed = customer_chain(client)
    assert compose(client, proposed).status_code == 200
    before = {record.component_id: (record.inputs_json, record.version, record.version_history_json)
              for record in VentureComponentRecord.query.all()}
    value_basis = proposed['customer_links'][0]['basis']
    evidence.description = 'Changed synthetic source'
    db.session.commit()
    assert customer_options(client)[0]['basis'] == value_basis
    row = review(client)
    assert row['customer_status'] == 'needs_review' and row['evidence_status'] == 'changed'
    assert {'customer_link_needs_review', 'needs_evidence'} <= set(row['issues'])
    for record in VentureComponentRecord.query.all():
        assert (record.inputs_json, record.version, record.version_history_json) == before[record.component_id]
    assert compose(client, proposed).status_code == 409


def test_changed_problem_then_customer_acknowledgment_does_not_silently_rebase_value(client):
    _, proposed = customer_chain(client)
    assert compose(client, proposed).status_code == 200
    problem_values = catalogue(client, 'problem_opportunity')['draft_inputs']
    problem_values['problem_register']['items'][0]['problem_statement'] = 'Different repair constraint'
    assert versioned_put(client, '/api/v1/venture-builder/components/problem_opportunity', json={'inputs': problem_values}).status_code == 200
    assert review(client)['customer_status'] == 'needs_review'
    customer_values = catalogue(client, 'customer_system')['draft_inputs']
    problem_options = next(field for field in catalogue(client, 'customer_system')['inputs'] if field['key'] == 'customer_register')['problem_options']
    customer_values['customer_register']['items'][0]['problem_links'] = [{'id': problem_options[0]['id'], 'basis': problem_options[0]['basis']}]
    assert versioned_put(client, '/api/v1/venture-builder/components/customer_system', json={'inputs': customer_values}).status_code == 200
    assert review(client)['customer_status'] == 'changed'
    assert compose(client, proposed).status_code == 409


@pytest.mark.parametrize('malformed', [None, 'legacy', {'items': []}, {'items': [{'id': 'same'}, {'id': 'same'}]}])
def test_unavailable_or_malformed_customer_register_never_silently_selects_a_row(client, malformed):
    _, proposed = customer_chain(client)
    assert compose(client, proposed).status_code == 200
    customer = VentureComponentRecord.query.filter_by(component_id='customer_system').one()
    values = customer.get_section('inputs', {})
    values['customer_register'] = malformed
    customer.set_section('inputs', values)
    db.session.commit()
    before = customer.inputs_json
    assert customer_options(client) == []
    assert review(client)['customer_status'] == 'unavailable'
    assert compose(client, proposed).status_code == 400
    assert customer.inputs_json == before


def test_scope_and_link_namespace_are_bound_to_customer_snapshot(client):
    _, proposed = customer_chain(client)
    owned = Venture(user_id=91, venture_name='Other venture')
    foreign = Venture(user_id=92, venture_name='Other owner')
    db.session.add_all([owned, foreign])
    db.session.commit()
    assert customer_options(client, owned.id) == []
    assert compose(client, proposed, venture_id=owned.id).status_code == 400
    assert compose(client, proposed, venture_id=foreign.id, version=1).status_code == 404
    problem = next(field for field in catalogue(client, 'customer_system')['inputs'] if field['key'] == 'customer_register')['problem_options'][0]
    proposed['customer_links'][0]['basis'] = problem['basis']
    assert compose(client, proposed).status_code == 409


def test_stale_value_component_version_has_component_conflict_discriminator(client):
    assert compose(client, {'id': 'one'}).status_code == 200
    response = compose(client, {'id': 'one', 'title': 'A stale overwrite'}, version=1)
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'component'
    assert saved_record().get_section('inputs', {})['value_register']['items'][0]['title'] == ''


def test_typed_connection_attention_observes_live_value_review(client):
    evidence, proposed = customer_chain(client)
    assert compose(client, proposed).status_code == 200
    connection_path = '/api/v1/venture-builder/components/venture_identity/connections'
    snapshot = client.get(connection_path).get_json()
    target = next(option for option in snapshot['targets'] if option['component_id'] == 'value_proposition')
    relation = {'id': 'value', 'type': 'depends_on', 'target_component_id': 'value_proposition',
                'rationale': 'The venture depends on the declared promise', 'review_on': '', 'reviewed_basis': target['basis']}
    assert client.put(connection_path, json={'base_version': snapshot['base_version'], 'relations': [relation]}).status_code == 200
    assert client.get(connection_path).get_json()['relations'][0]['issues'] == []
    value = saved_record()
    before = (value.version, value.inputs_json, value.version_history_json)
    evidence.stale_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.session.commit()
    assert 'target_review_needed' in client.get(connection_path).get_json()['relations'][0]['issues']
    assert (value.version, value.inputs_json, value.version_history_json) == before


def test_customer_snapshot_must_not_leak_private_unknown_legacy_fields(client):
    customer_chain(client)
    customer = VentureComponentRecord.query.filter_by(component_id='customer_system').one()
    values = customer.get_section('inputs', {})
    values['brain_context'] = {'secret': 'private-routing'}
    customer.set_section('inputs', values)
    db.session.commit()
    assert 'private-routing' not in str(customer_options(client))
    values['customer_register']['items'][0]['brain_context'] = 'private-row-routing'
    customer.set_section('inputs', values)
    db.session.commit()
    assert customer_options(client) == []


def test_default_scope_other_owner_cannot_read_or_reuse_customer_snapshots(client, monkeypatch):
    _, proposed = customer_chain(client)
    assert compose(client, proposed).status_code == 200
    original = saved_record()
    before = (original.version, original.inputs_json, original.version_history_json)
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token',
                        lambda: (SimpleNamespace(id=92), None, None, 200))
    assert customer_options(client) == []
    assert catalogue(client)['draft_inputs'] == {}
    proposed['evidence_links'] = []  # Isolate customer authorization from ledger authorization.
    response = compose(client, proposed)
    assert response.status_code == 400 and response.get_json()['error_code'] == 'INVALID_DISCOVERY_REGISTER'
    db.session.refresh(original)
    assert (original.version, original.inputs_json, original.version_history_json) == before


@pytest.mark.parametrize('change', ['content', 'expiry'])
def test_problem_only_evidence_change_propagates_with_separate_current_customer_and_value_sources(client, change):
    problem_source, proposed = customer_chain(client)
    _customer_source, customer_links = source(client)
    _value_source, value_links = source(client)
    customer = catalogue(client, 'customer_system')['draft_inputs']
    customer['customer_register']['items'][0]['evidence_links'] = customer_links
    assert versioned_put(client, '/api/v1/venture-builder/components/customer_system', json={'inputs': customer}).status_code == 200
    option = customer_options(client)[0]
    proposed.update(evidence_links=value_links, customer_links=[{'id': option['id'], 'basis': option['basis']}])
    assert compose(client, proposed).status_code == 200
    assert review(client)['issues'] == []
    before = {record.component_id: (record.version, record.inputs_json, record.version_history_json)
              for record in VentureComponentRecord.query.all()}
    if change == 'content':
        problem_source.description = 'Only the underlying problem observation changed'
    else:
        problem_source.stale_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.session.commit()
    current = customer_options(client)[0]
    assert current['basis'] == option['basis']
    assert current['preview']['evidence_status'] == 'current'
    assert current['preview']['problem_status'] == 'needs_review'
    value = review(client)
    assert value['evidence_status'] == 'current' and value['customer_status'] == 'needs_review'
    assert 'customer_link_needs_review' in value['issues'] and 'needs_evidence' not in value['issues']
    for record in VentureComponentRecord.query.all():
        assert (record.version, record.inputs_json, record.version_history_json) == before[record.component_id]


def test_identical_customer_item_ids_in_two_owned_ventures_have_distinct_reviewed_basis(client):
    _, proposed = customer_chain(client)
    second = Venture(user_id=91, venture_name='A separate venture')
    db.session.add(second)
    db.session.commit()
    Service.catalogue(91, second.id)
    target = VentureComponentRecord.query.filter_by(user_id=91, venture_id=second.id, component_id='customer_system').one()
    # Same normalized business item and context, only the scope differs.
    original = VentureComponentRecord.query.filter_by(user_id=91, venture_id=None, component_id='customer_system').one()
    target.inputs_json = original.inputs_json
    db.session.commit()
    other_option = customer_options(client, second.id)[0]
    default_option = customer_options(client)[0]
    assert other_option['id'] == default_option['id'] and other_option['basis'] != default_option['basis']
    proposed['evidence_links'] = []
    assert compose(client, proposed, venture_id=second.id).status_code == 409


@pytest.mark.parametrize('malformed', [None, [], {}, {'items': [{'id': 'same'}, {'id': 'same'}]}])
def test_malformed_value_register_is_visible_and_omission_does_not_repair_or_replace_it(client, malformed):
    assert compose(client, {'id': 'original'}).status_code == 200
    record = saved_record()
    values = record.get_section('inputs', {})
    values['value_register'] = malformed
    record.set_section('inputs', values)
    db.session.commit()
    before = (record.inputs_json, record.version, record.version_history_json)
    result = catalogue(client)['last_result']
    assert result['discovery_review']['malformed']
    assert result['status'] == 'needs_input'
    for write in ('compose', 'record'):
        response = (versioned_post(client, PATH + '/compose', json={'inputs': {'current_state': 'Unrelated input'}})
                    if write == 'compose' else versioned_put(client, PATH, json={'inputs': {'current_state': 'Unrelated input'}}))
        assert response.status_code == 400
        db.session.refresh(record)
        assert (record.inputs_json, record.version, record.version_history_json) == before


@pytest.mark.parametrize('field', ['current_state', 'desired_state', 'accountable_owner', 'key_assumption', 'applicability'])
def test_problem_common_context_and_arrangement_changes_require_explicit_review_through_full_value_chain(client, field):
    _, proposed = customer_chain(client)
    assert compose(client, proposed).status_code == 200
    original_problem_options = next(question for question in catalogue(client, 'customer_system')['inputs']
                                    if question['key'] == 'customer_register')['problem_options']
    before = {record.component_id: (record.version, record.inputs_json, record.version_history_json)
              for record in VentureComponentRecord.query.filter(VentureComponentRecord.component_id.in_(
                  ['customer_system', 'value_proposition'])).all()}
    if field == 'applicability':
        body = {'applicability': 'not_applicable', 'current_state': 'This former problem is explicitly excluded'}
    else:
        values = catalogue(client, 'problem_opportunity')['draft_inputs']
        values[field] = 'Different problem context: ' + field
        body = {'inputs': values}
    assert versioned_put(client, '/api/v1/venture-builder/components/problem_opportunity', json=body).status_code == 200
    options = next(question for question in catalogue(client, 'customer_system')['inputs']
                   if question['key'] == 'customer_register')['problem_options']
    assert options[0]['basis'] != original_problem_options[0]['basis']
    if field == 'applicability':
        assert options[0]['preview']['applicability'] == 'not_applicable'
    else:
        assert options[0]['preview']['component_context'][field] == body['inputs'][field]
    assert review(client)['customer_status'] == 'needs_review'
    assert review(client)['evidence_status'] == 'current'
    for record in VentureComponentRecord.query.filter(VentureComponentRecord.component_id.in_(before)).all():
        assert (record.version, record.inputs_json, record.version_history_json) == before[record.component_id]
    customer_values = catalogue(client, 'customer_system')['draft_inputs']
    customer_values['customer_register']['items'][0]['problem_links'] = [{'id': options[0]['id'], 'basis': options[0]['basis']}]
    assert versioned_put(client, '/api/v1/venture-builder/components/customer_system', json={'inputs': customer_values}).status_code == 200
    assert review(client)['customer_status'] == 'changed'
    assert compose(client, proposed).status_code == 409
    refreshed = customer_options(client)[0]
    proposed['customer_links'] = [{'id': refreshed['id'], 'basis': refreshed['basis']}]
    assert compose(client, proposed).status_code == 200
    assert review(client)['customer_status'] == ('needs_review' if field == 'applicability' else 'current')
    assert not catalogue(client)['last_result']['discovery_review']['launch_authorized']


def test_legacy_item_only_problem_acknowledgment_is_retained_but_requires_explicit_review(client):
    customer_chain(client)
    problem = VentureComponentRecord.query.filter_by(component_id='problem_opportunity').one()
    problem_item = validate_register(problem.get_section('inputs', {})['problem_register'], 'problem')['items'][0]
    legacy = hashlib.sha256(json.dumps({'user_id': 91, 'venture_id': None, 'item': problem_item},
        sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')).hexdigest()
    customer = VentureComponentRecord.query.filter_by(component_id='customer_system').one()
    values = customer.get_section('inputs', {})
    values['customer_register']['items'][0]['problem_links'][0]['basis'] = legacy
    customer.set_section('inputs', values)
    db.session.commit()
    before = (customer.inputs_json, customer.version, customer.version_history_json)
    option = customer_options(client)[0]
    assert option['status'] == 'needs_review' and option['preview']['problem_status'] == 'changed'
    assert option['preview']['problem_links'][0]['basis'] == legacy
    assert (customer.inputs_json, customer.version, customer.version_history_json) == before
    response = versioned_post(client, '/api/v1/venture-builder/components/customer_system/compose', json={'inputs': values})
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'linked_evidence'
    assert (customer.inputs_json, customer.version, customer.version_history_json) == before
