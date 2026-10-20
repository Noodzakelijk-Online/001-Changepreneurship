from decimal import Decimal
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord
from tests.venture_builder_client import versioned_post, versioned_put


ROUTE = '/api/v1/venture-builder/components/assumptions_evidence'
COMMON = {'current_state': 'Test completed', 'desired_state': 'Decide the next test',
          'accountable_owner': 'Founder', 'key_assumption': 'At least half take the desired action'}
EXPERIMENT = {'experiment_total': '100', 'experiment_successes': '80',
              'experiment_target_percent': '50', 'experiment_source': 'Synthetic test register 1',
              'experiment_scope': 'One response per sampled participant; success is completed signup.',
              'experiment_design': 'fixed_random_independent'}


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token',
                        lambda: (SimpleNamespace(id=91), None, None, 200))


def compose(client, **changes):
    response = versioned_post(client, ROUTE + '/compose',
                              json={'inputs': {**COMMON, **EXPERIMENT, **changes}})
    assert response.status_code == 200
    return response.get_json()


@pytest.mark.parametrize('successes,total,low,high,outcome', [
    ('80', '100', '71.117', '86.663', 'above_target'),
    ('20', '100', '13.337', '28.883', 'below_target'),
    ('50', '100', '40.383', '59.617', 'inconclusive'),
    ('1', '1', '20.655', '100', 'inconclusive'),
    ('0', '1', '0', '79.345', 'inconclusive'),
])
def test_private_interval_changes_action_without_promoting_confidence(client, successes, total, low, high, outcome):
    data = compose(client, experiment_successes=successes, experiment_total=total)
    assert data['experiment_outcome'] == outcome
    assert data['status'] == 'needs_review'
    metrics = data['calculated_metrics']
    assert abs(Decimal(metrics['plausible_lower_percent']) - Decimal(low)) < Decimal('.002')
    assert abs(Decimal(metrics['plausible_upper_percent']) - Decimal(high)) < Decimal('.002')
    assert data['record']['confidence_level'] == 'low'
    assert data['record']['applicability'] == 'unknown'
    assert 'not independently verified' in ' '.join(data['analysis_notes'])
    assert 'Wilson' not in str(data)


def test_exploratory_sample_never_receives_population_interval(client):
    data = compose(client, experiment_design='exploratory', experiment_successes='100')
    assert data['experiment_outcome'] == 'design_review_required'
    assert data['calculated_metrics']['observed_success_percent'] == '100'
    assert data['calculated_metrics']['plausible_lower_percent'] is None
    assert data['calculated_metrics']['plausible_upper_percent'] is None
    assert 'sampling' in data['action_card']['title'].lower()


@pytest.mark.parametrize('field,value', [
    *[('experiment_total', value) for value in ['', '0', '-1', '1.5', '1e3', '1000001', True, {}]],
    *[('experiment_successes', value) for value in ['', '-1', '101', 'NaN', [], True]],
    *[('experiment_target_percent', value) for value in ['', '0', '100', 'Infinity', '1,5', '0.0000001']],
    ('experiment_design', ''), ('experiment_design', 'trusted'),
    ('experiment_source', ''), ('experiment_source', 'x' * 2001),
    ('experiment_scope', ''), ('experiment_scope', 'x' * 2001),
])
def test_invalid_input_replaces_old_metrics_without_claiming_execution(client, field, value):
    compose(client)
    data = compose(client, **{field: value})
    assert data['status'] == 'needs_input'
    assert data['action_card']['status'] == 'blocked'
    assert field in data['field_errors']
    assert data['calculated_metrics'] == {}
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id='assumptions_evidence').one()
    assert record.get_section('brain_context', {})['applied_concepts'] == []
    assert record.get_section('outputs', {})['last_result']['calculated_metrics'] == {}


def test_optional_empty_group_preserves_non_numeric_assumption_work(client):
    data = versioned_post(client, ROUTE + '/compose', json={'inputs': COMMON}).get_json()
    assert data['status'] == 'ready_for_review'
    assert 'experiment_outcome' not in data
    assert data.get('calculated_metrics', {}) == {}


def test_persisted_results_and_private_provenance_are_invalidated_by_edits(client):
    versioned_put(client, ROUTE, json={'outputs': {'owner_note': 'Keep this note'}})
    data = compose(client)
    db.session.remove()
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id='assumptions_evidence').one()
    context = record.get_section('brain_context', {})
    assert context['applied_concepts'] == ['sample', 'confidence_interval']
    assert all(item['source_references'] for item in context['applied_knowledge'])
    assert 'applied_knowledge' not in str(data)
    catalogue = client.get('/api/v1/venture-builder/components').get_json()
    item = next(item for item in catalogue['components'] if item['id'] == 'assumptions_evidence')
    assert item['draft_inputs']['experiment_total'] == '100'
    assert item['last_result']['experiment_outcome'] == 'above_target'
    data = versioned_put(client, ROUTE, json={'inputs': {**COMMON, **EXPERIMENT, 'experiment_successes': '1'}}).get_json()
    assert data['record']['outputs']['owner_note'] == 'Keep this note'
    assert data['record']['outputs']['last_result']
    assert data['record']['outputs']['analysis_review']['status'] == 'needs_review'


def test_experiment_requires_the_current_component_version(client):
    compose(client)
    response = client.post(ROUTE + '/compose', json={'base_version': 1, 'inputs': {**COMMON, **EXPERIMENT}})
    assert response.status_code == 409


def test_partial_optional_test_is_blocked_not_a_ready_generic_action(client):
    data = versioned_post(client, ROUTE + '/compose', json={'inputs': {**COMMON, 'experiment_total': '5'}}).get_json()
    assert data['status'] == 'needs_input'
    assert data['action_card']['status'] == 'blocked'
    assert 'test details' in data['decision']
    assert data['record']['actions'][-1]['status'] == 'blocked'


def test_range_decision_uses_unrounded_limits(client):
    assert compose(client, experiment_target_percent='71.117')['experiment_outcome'] == 'above_target'
    assert compose(client, experiment_target_percent='71.118')['experiment_outcome'] == 'inconclusive'


def test_displayed_interval_is_readable_and_rounded_outward(client):
    metrics = compose(client)['calculated_metrics']
    assert metrics['plausible_lower_percent'] == '71.117'
    assert metrics['plausible_upper_percent'] == '86.664'


def test_changed_experiment_invalidates_foundation_report_without_deleting_it(client):
    route = '/api/v1/venture-builder/foundations'
    def foundation():
        return next(item for item in client.get(route).get_json()['criteria'] if item['id'] == 'evidence_feedback')

    compose(client)
    item = foundation()
    today = datetime.now(timezone.utc).date()
    claim = {'statement': 'Owner reviewed the test observations.',
             'evidence_summary': 'Synthetic test register reviewed for this example.',
             'source_reference': 'Synthetic test register 1', 'assessment': 'supporting',
             'observed_on': today.isoformat(), 'review_on': (today + timedelta(days=30)).isoformat()}
    response = client.put(route + '/evidence_feedback', json={'base_version': item['base_version'], 'basis': item['basis'], 'claim': claim})
    assert response.status_code == 200
    original = foundation()
    assert original['status'] == 'documented'
    compose(client)
    assert foundation()['status'] == 'documented'
    compose(client, experiment_successes='20')
    changed = foundation()
    assert changed['status'] == 'needs_review'
    assert 'facts_changed' in changed['reasons']
    assert changed['claim'] == original['claim']
    cleared = versioned_post(client, ROUTE + '/compose', json={'inputs': COMMON}).get_json()
    assert 'experiment_outcome' not in cleared
    assert 'experiment_outcome' not in cleared['record']['outputs']['last_result']
    assert cleared['record']['outputs']['calculated_metrics'] == {}
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id='assumptions_evidence').one()
    context = record.get_section('brain_context', {})
    assert context.get('applied_concepts', []) == []
    assert context.get('applied_knowledge', []) == []
    assert foundation()['claim'] == original['claim']
    assert foundation()['status'] == 'needs_review'


def test_clearing_numeric_details_preserves_qualitative_evidence(client):
    versioned_put(client, ROUTE, json={'evidence': [{'source': 'Interview notes', 'summary': 'Qualitative context'}],
                                      'outputs': {'owner_note': 'Revisit the interviews'}})
    compose(client)
    data = versioned_post(client, ROUTE + '/compose', json={'inputs': {**COMMON, **{key: '' for key in EXPERIMENT}}}).get_json()
    assert data['record']['evidence'] == [{'source': 'Interview notes', 'summary': 'Qualitative context'}]
    assert data['record']['outputs']['owner_note'] == 'Revisit the interviews'
    assert data['record']['outputs']['calculated_metrics'] == {}
    assert 'experiment_outcome' not in data['record']['outputs']['last_result']


def test_knowledge_units_have_individual_sources_and_keep_index_identity():
    from src.data.venture_knowledge_catalog import DOCUMENTED_KNOWLEDGE
    for name in ('sample', 'sampling_bias', 'confidence_interval'):
        entry = DOCUMENTED_KNOWLEDGE[name]
        assert entry['definition'] and entry['diagnostic_question'] and entry['example']
        assert entry['formula_scope'] and entry['source_references'] and entry['source_index_ids']
        assert entry['content_version'] == 1
    assert DOCUMENTED_KNOWLEDGE['sample']['formula_status'] == 'not_applicable'
    assert DOCUMENTED_KNOWLEDGE['confidence_interval']['formula_status'] == 'applicable'
