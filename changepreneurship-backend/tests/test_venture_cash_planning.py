from tests.venture_builder_client import versioned_post, versioned_put
from types import SimpleNamespace
from datetime import datetime, timedelta, timezone

import pytest

from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord


ROUTE = '/api/v1/venture-builder/components/finance_capital'
INPUTS = {
    'current_state': 'Cash receipts remain assumptions.',
    'desired_state': 'Maintain a reserve while testing the offering.',
    'accountable_owner': 'Founder', 'key_assumption': 'Receipts arrive on time.',
    'currency': 'EUR', 'opening_cash': '1000', 'monthly_cash_receipts': '100',
    'monthly_cash_payments': '300', 'one_off_payment': '0',
    'minimum_cash_reserve': '200', 'planning_months': '4',
}


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


@pytest.mark.parametrize('changes,initial,ending,breach,gap,funded,status', [
    ({}, '1000', '200', None, '0', '4', 'ready_for_review'),
    ({'planning_months': '5'}, '1000', '0', '5', '200', '4', 'needs_review'),
    ({'opening_cash': '150', 'one_off_payment': '200', 'monthly_cash_receipts': '200', 'monthly_cash_payments': '100', 'minimum_cash_reserve': '100', 'planning_months': '3'}, '-50', '250', '0', '150', '0', 'needs_review'),
    ({'opening_cash': '100', 'monthly_cash_payments': '100', 'minimum_cash_reserve': '100'}, '100', '100', None, '0', '4', 'ready_for_review'),
    ({'opening_cash': '0.30', 'monthly_cash_receipts': '0.10', 'monthly_cash_payments': '0.20', 'minimum_cash_reserve': '0.10', 'planning_months': '2'}, '0.3', '0.1', None, '0', '2', 'ready_for_review'),
    ({'opening_cash': '1000000000000', 'monthly_cash_receipts': '0', 'monthly_cash_payments': '0.000001', 'minimum_cash_reserve': '0', 'planning_months': '60'}, '1000000000000', '999999999999.99994', None, '0', '60', 'ready_for_review'),
])
def test_cash_decision_detects_shortfalls_at_start_and_month_ends(client, changes, initial, ending, breach, gap, funded, status):
    response = versioned_post(client, ROUTE + '/compose', json={'inputs': {**INPUTS, **changes}})
    assert response.status_code == 200
    data = response.get_json()
    metrics = data['calculated_metrics']
    assert metrics['cash_after_initial_payment'] == initial
    assert metrics['ending_cash'] == ending
    assert metrics['first_month_below_reserve'] == breach
    assert metrics['peak_reserve_shortfall'] == gap
    assert metrics['funded_whole_months_in_plan'] == funded
    assert data['status'] == status
    assert data['record']['confidence_level'] == 'low'
    assert data['record']['maturity_level'] == 'defined'
    assert 'payment dates' in ' '.join(data['analysis_notes'])


@pytest.mark.parametrize('field,value', [
    *[('monthly_cash_receipts', value) for value in ['', '-1', 'NaN', 'Infinity', '1e6', '1,000', '0.0000001', '1000000000001', True, [], {}]],
    *[('planning_months', value) for value in ['', '0', '61', '1.5', '1e1', True]],
    ('currency', 'EURO'), ('currency', '€'),
])
def test_invalid_cash_replaces_old_calculations_with_field_errors(client, field, value):
    versioned_post(client, ROUTE + '/compose', json={'inputs': INPUTS})
    data = versioned_post(client, ROUTE + '/compose', json={'inputs': {**INPUTS, field: value}}).get_json()
    assert data['status'] == 'needs_input'
    assert field in data['field_errors']
    assert data['calculated_metrics'] == {}
    assert data['record']['outputs']['last_result']['calculated_metrics'] == {}


def test_cash_reloads_with_private_methods_and_preserves_manual_records(client):
    versioned_put(client, ROUTE, json={'outputs': {'owner_note': 'Do not lose my note'}})
    data = versioned_post(client, ROUTE + '/compose', json={'inputs': INPUTS}).get_json()
    db.session.remove()
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id='finance_capital').one()
    assert record.get_section('brain_context', {})['applied_concepts'] == ['cash_budget', 'burn_rate', 'runway']
    assert 'applied_concepts' not in str(data)
    catalog = client.get('/api/v1/venture-builder/components').get_json()
    item = next(item for item in catalog['components'] if item['id'] == 'finance_capital')
    assert 'opening_cash' in [field['key'] for field in item['inputs']]
    assert item['draft_inputs']['opening_cash'] == '1000'
    assert item['last_result']['calculated_metrics']['ending_cash'] == '200'
    assert item['last_result']['metric_notes']['first_month_below_reserve']
    previous_result = item['last_result']
    updated = versioned_put(client, ROUTE, json={'inputs': {**INPUTS, 'opening_cash': '50'}}).get_json()
    assert updated['record']['outputs']['owner_note'] == 'Do not lose my note'
    assert updated['record']['outputs']['last_result'] == previous_result
    assert updated['record']['outputs']['analysis_review']['status'] == 'needs_review'
    assert updated['record']['outputs']['analysis_review']['changed_fields'] == ['opening_cash']
    assert 'calculated_metrics' not in updated['record']['outputs']


def test_changed_cash_assumptions_require_new_sustainability_review(client):
    foundations = '/api/v1/venture-builder/foundations'

    def sustainability():
        return next(item for item in client.get(foundations).get_json()['criteria'] if item['id'] == 'sustainability')

    versioned_post(client, ROUTE + '/compose', json={'inputs': INPUTS})
    item = sustainability()
    today = datetime.now(timezone.utc).date()
    claim = {
        'statement': 'The recorded cash assumptions support our planned reserve.',
        'evidence_summary': 'Founder compared the planned receipts and payments.',
        'source_reference': 'Dated founder cash plan', 'assessment': 'supporting',
        'observed_on': today.isoformat(), 'review_on': (today + timedelta(days=30)).isoformat(),
    }
    assert versioned_put(client, foundations + '/sustainability', json={'basis': item['basis'], 'base_version': item['base_version'], 'claim': claim}).status_code == 200
    original = sustainability()
    assert original['status'] == 'documented'
    versioned_post(client, ROUTE + '/compose', json={'inputs': INPUTS})
    unchanged = sustainability()
    assert unchanged['basis'] == original['basis']
    assert unchanged['status'] == 'documented'
    versioned_post(client, ROUTE + '/compose', json={'inputs': {**INPUTS, 'opening_cash': '50'}})
    changed = sustainability()
    assert changed['status'] == 'needs_review'
    assert 'facts_changed' in changed['reasons']
    assert changed['basis'] != original['basis']
    assert changed['claim'] == original['claim']
