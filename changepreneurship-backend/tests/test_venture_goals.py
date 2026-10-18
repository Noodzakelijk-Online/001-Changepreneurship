"""Goal decisions through the existing versioned, owner-scoped component API."""
from copy import deepcopy
from types import SimpleNamespace
from datetime import date, datetime, timedelta, timezone

import pytest

from tests.venture_builder_client import versioned_post, versioned_put
from src.models.assessment import db
from src.models.ecosystem import EvidenceLedgerEntry

ROUTE = '/api/v1/venture-builder/components/goals_outcomes'
COMMON = {'current_state': 'Pilot running', 'desired_state': 'Reliable repair service',
          'accountable_owner': 'Founder', 'key_assumption': 'Repeat repairs can be reduced'}
GOAL = {'id': 'repair-quality', 'title': 'Reliable first-time repairs',
        'category': 'customer', 'horizon': 'next_stage', 'priority': 'high',
        'owner': 'Workshop lead', 'kind': 'metric', 'target_date': '2099-12-31',
        'review_on': '2099-12-01', 'success_criteria': 'Complete 30-day follow-up',
        'failure_criteria': 'Repeat repairs prevent safe delivery',
        'continue_when': 'Quality is sustained', 'pivot_when': 'Training does not help',
        'stop_when': 'Unsafe repairs recur', 'decision_signal': 'none',
        'signal_reason': '', 'dependencies': [], 'components': ['quality_management'],
        'unit': 'percent', 'direction': 'at_least', 'baseline': '80', 'target': '90',
        'actual': '85', 'observed_on': '2020-01-01',
        'measurement_scope': 'Eligible repairs with 30-day follow-up',
        'source_reference': 'Synthetic workshop register', 'evidence_links': []}


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token',
                        lambda: (SimpleNamespace(id=91), None, None, 200))


def compose(client, goals=None, **changes):
    goal = {**deepcopy(GOAL), **changes}
    return versioned_post(client, ROUTE + '/compose', json={'inputs': {
        **COMMON, 'goal_register': {'trade_off_rule': 'Safety before growth',
                                   'goals': [goal] if goals is None else goals}}})


def test_goal_register_persists_and_distinguishes_gap_from_verified_success(client):
    response = compose(client)
    assert response.status_code == 200
    data = response.get_json()
    assert data['goal_review']['goals'][0]['deviation'] == '-5'
    assert data['goal_review']['goals'][0]['deviation_unit'] == 'percentage points'
    assert data['goal_review']['goals'][0]['state'] == 'needs_evidence'
    assert data['goal_review']['launch_authorized'] is False
    assert data['record']['confidence_level'] == 'low'
    catalogue = client.get('/api/v1/venture-builder/components').get_json()
    saved = next(item for item in catalogue['components'] if item['id'] == 'goals_outcomes')
    assert saved['draft_inputs']['goal_register']['goals'][0]['target'] == '90'
    assert saved['last_result']['goal_review']['goals'][0]['deviation'] == '-5'
    assert saved['state']['version'] == data['component']['state']['version']


def sources(client, **changes):
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    row = EvidenceLedgerEntry(**{'user_id': 91, 'venture_id': None, 'evidence_type': 'document_upload',
                                'strength': 'DIRECT', 'description': 'Synthetic goal observation',
                                'collected_at': now.date(), 'stale_at': now + timedelta(days=30), **changes})
    db.session.add(row)
    db.session.commit()
    choices = client.get('/api/v1/venture-builder/foundations').get_json()['evidence_options']
    return row, [{'id': item['id'], 'basis': item['basis']} for item in choices if item['id'] == row.id]


def saved(client):
    data = client.get('/api/v1/venture-builder/components').get_json()
    return next(item for item in data['components'] if item['id'] == 'goals_outcomes')


@pytest.mark.parametrize('direction,target,actual,reached,gap', [
    ('at_least', '90', '85', False, '-5'), ('at_least', '90', '90', True, '0'),
    ('at_most', '5', '4', True, '-1'), ('at_most', '0', '0', True, '0'),
    ('at_least', '-5', '-4.5', True, '0.5'),
    ('at_least', '999999999999999999.999999', '-999999999999999999.999999', False, '-1999999999999999999.999998'),
])
def test_declared_direction_drives_comparison_without_automatic_approval(client, direction, target, actual, reached, gap):
    _, links = sources(client)
    data = compose(client, direction=direction, target=target, actual=actual, evidence_links=links).get_json()
    goal = data['goal_review']['goals'][0]
    assert goal['reported_target_reached'] is reached
    assert goal['deviation'] == gap
    assert goal['state'] == ('reported_target_reached' if reached else 'in_progress')
    assert data['record']['applicability'] == 'unknown'
    assert data['goal_review']['launch_authorized'] is False


@pytest.mark.parametrize('changes,issue', [
    ({'review_on': '2020-01-02'}, 'review_due'),
    ({'target_date': '2020-01-02'}, 'overdue'),
    ({'actual': ''}, 'needs_evidence'),
    ({'actual': 'NaN'}, 'needs_input'),
    ({'baseline': '1e9'}, 'needs_input'),
    ({'observed_on': '2099-01-01'}, 'needs_input'),
    ({'target_date': '2026-02-30'}, 'needs_input'),
    ({'kind': 'milestone', 'milestone_status': 'done', 'completed_on': '2099-01-01'}, 'needs_input'),
    ({'decision_signal': 'stop', 'signal_reason': ''}, 'needs_input'),
])
def test_incomplete_stale_and_overdue_goals_have_explicit_reasons(client, changes, issue):
    data = compose(client, **changes).get_json()
    assert issue in data['goal_review']['goals'][0]['issues']
    if issue == 'needs_input':
        assert data['status'] == 'needs_input'
        assert data['goal_review']['goals'][0]['deviation'] is None


def test_milestone_completion_requires_a_dated_event_and_sources(client):
    _, links = sources(client)
    data = compose(client, kind='milestone', milestone_status='done',
                   completed_on='2020-01-01', evidence_links=links).get_json()
    assert data['goal_review']['goals'][0]['state'] == 'reported_target_reached'
    assert data['goal_review']['goals'][0]['deviation'] is None


def test_current_read_rechecks_source_and_clock_without_rewriting_history(client, monkeypatch):
    row, links = sources(client)
    compose(client, actual='95', evidence_links=links, review_on='2026-10-01')
    before = saved(client)
    row.description = 'Observation corrected'
    db.session.commit()
    monkeypatch.setattr('src.services.venture_goals.utc_today', lambda: date(2026, 10, 2))
    after = saved(client)
    goal = after['last_result']['goal_review']['goals'][0]
    assert 'review_due' in goal['issues']
    assert 'needs_evidence' in goal['issues']
    assert goal['evidence_status'] == 'changed'
    assert after['state']['version'] == before['state']['version']
    assert after['draft_inputs'] == before['draft_inputs']


def test_dependency_readiness_propagates_regardless_of_order(client):
    _, links = sources(client)
    first = {**deepcopy(GOAL), 'id': 'first', 'actual': '95', 'evidence_links': links}
    second = {**first, 'id': 'second', 'dependencies': ['first']}
    third = {**first, 'id': 'third', 'dependencies': ['second']}
    data = compose(client, goals=[third, second, first]).get_json()
    assert all(goal['blocked_by'] == [] for goal in data['goal_review']['goals'])
    first['actual'] = '85'
    data = compose(client, goals=[third, second, first]).get_json()
    assert data['goal_review']['goals'][0]['blocked_by'] == ['second']
    assert data['goal_review']['goals'][1]['blocked_by'] == ['first']


@pytest.mark.parametrize('goals', [None, 'text', [None], [{**GOAL, 'id': ''}], [GOAL, GOAL],
    [{**GOAL, 'dependencies': ['missing']}], [{**GOAL, 'dependencies': ['repair-quality']}],
    [{**GOAL, 'components': ['private-client-id']}], [{**GOAL, 'actual': True}],
    [{**GOAL, 'evidence_links': [{'id': True, 'basis': 'a' * 64}]}],
    [{**GOAL, 'unrecognized': 'ignore me'}],
])
def test_invalid_register_rejected_on_both_writes_without_changing_saved_goals(client, goals):
    compose(client)
    before = saved(client)
    register = {'goals': goals, 'trade_off_rule': 'Safety first'}
    for response in (
        versioned_post(client, ROUTE + '/compose', json={'inputs': {**COMMON, 'goal_register': register}}),
        versioned_put(client, ROUTE, json={'inputs': {**COMMON, 'goal_register': register}}),
    ):
        assert response.status_code == 400
        assert response.get_json()['error_code'] == 'INVALID_GOAL_REGISTER'
    assert saved(client)['draft_inputs'] == before['draft_inputs']


def test_changed_source_rejects_stale_write_and_preserves_draft_version(client):
    row, links = sources(client)
    compose(client, evidence_links=links)
    version = saved(client)['state']['version']
    row.description = 'Corrected source'
    db.session.commit()
    assert compose(client, evidence_links=links).status_code == 409
    response = versioned_put(client, ROUTE, json={'inputs': {**COMMON, 'goal_register': {
        'goals': [{**GOAL, 'evidence_links': links}], 'trade_off_rule': 'Safety'}}})
    assert response.status_code == 409
    assert saved(client)['state']['version'] == version


def test_stop_signal_becomes_next_focus_but_does_not_execute_shutdown(client):
    data = compose(client, decision_signal='stop', signal_reason='Unsafe repairs recur').get_json()
    assert data['goal_review']['goals'][0]['decision_signal'] == 'stop'
    assert data['next_focus'] == 'goals_outcomes'
    assert data['record']['applicability'] == 'unknown'
    assert data['goal_review']['launch_authorized'] is False


def test_goal_updates_require_current_version(client):
    compose(client)
    response = client.post(ROUTE + '/compose', json={'base_version': 1, 'inputs': COMMON})
    assert response.status_code == 409


def test_read_does_not_promote_complete_goal_with_missing_common_context(client):
    data = versioned_post(client, ROUTE + '/compose', json={'inputs': {
        'goal_register': {'goals': [GOAL], 'trade_off_rule': 'Safety'}}}).get_json()
    assert data['status'] == 'needs_input'
    assert data['component']['last_result']['status'] == 'needs_input'
    assert saved(client)['last_result']['action_card']['status'] == 'blocked'


def test_generic_update_returns_fresh_goal_review_after_invalidating_old_result(client):
    compose(client)
    result = versioned_put(client, ROUTE, json={'inputs': {**COMMON, 'goal_register': {
        'goals': [{**GOAL, 'actual': '75'}], 'trade_off_rule': 'Safety'}}}).get_json()
    assert result['component']['last_result']['goal_review']['goals'][0]['deviation'] == '-15'
    assert saved(client)['last_result']['goal_review']['goals'][0]['deviation'] == '-15'


@pytest.mark.parametrize('register', [None, {}])
def test_legacy_goal_without_register_cannot_keep_a_stale_ready_result(client, register):
    from src.models.mvp_logic import VentureComponentRecord
    compose(client)
    row = VentureComponentRecord.query.filter_by(user_id=91, component_id='goals_outcomes').one()
    values = dict(COMMON)
    if register is not None:
        values['goal_register'] = register
    row.set_section('inputs', values)
    row.set_section('outputs', {'last_result': {'status': 'ready', 'action_card': {'status': 'ready'}}})
    db.session.commit()
    version = row.version
    result = saved(client)
    assert result['last_result']['status'] == 'needs_input'
    assert result['last_result']['action_card']['status'] == 'blocked'
    assert result['last_result']['goal_review']['launch_authorized'] is False
    assert result['state']['version'] == version
    assert result['draft_inputs'] == values


def test_goal_analysis_has_private_source_backed_concept_bindings(client):
    from src.models.mvp_logic import VentureComponentRecord
    from src.data.venture_knowledge_catalog import VentureKnowledgeCatalog
    data = compose(client).get_json()
    context = VentureComponentRecord.query.filter_by(user_id=91, component_id='goals_outcomes').one().get_section('brain_context', {})
    assert set(context['applied_concepts']) == {'goal', 'objective', 'target', 'key_performance_indicator', 'baseline', 'variance_analysis', 'management_control'}
    assert all(item['source_references'] and item['application_scope'] for item in context['applied_knowledge'])
    assert 'applied_knowledge' not in str(data)
    assert 'variance_analysis' not in str(data)


def test_declared_priority_changes_next_goal_within_the_same_urgency(client):
    data = compose(client, goals=[{**GOAL, 'id': 'low', 'priority': 'low'},
                                  {**GOAL, 'id': 'high', 'priority': 'high'}]).get_json()
    assert data['goal_review']['next_goal_id'] == 'high'


def test_late_reported_completion_does_not_silently_satisfy_a_dated_milestone(client):
    _, links = sources(client)
    data = compose(client, kind='milestone', milestone_status='done', target_date='2019-12-30',
                   completed_on='2020-01-01', evidence_links=links).get_json()
    assert 'timing_review' in data['goal_review']['goals'][0]['issues']
    assert data['next_focus'] == 'goals_outcomes'
