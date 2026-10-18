"""Supplier reports never place orders, grant access or certify sourcing."""
from types import SimpleNamespace
import pytest
from src.data.discovery_fields import TEXT_FIELDS, SUPPLY_CHAIN_AREA_FIELDS, SUPPLY_CHAIN_EVIDENCE_FIELDS
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register
from tests.test_venture_discovery import COMMON
from tests.venture_builder_client import versioned_post

ORIGINAL = ('sourcing_strategy', 'supplier_selection', 'procurement', 'purchasing', 'supplier_contracts', 'partner_contracts',
    'vendor_onboarding', 'supplier_performance', 'materials', 'inventory', 'warehousing', 'transportation', 'distribution',
    'reverse_logistics', 'ethical_sourcing', 'supplier_concentration', 'third_party_risk', 'partner_dependencies',
    'service_providers', 'outsourcing', 'partner_onboarding_and_offboarding', 'supply_chain_resilience')
PATH = '/api/v1/venture-builder/components/supply_chain'

def review_for(**answers):
    result = evaluate_discovery({**COMMON, 'supply_chain_register': {'items': [{'id': 'draft', **answers}]}},
                                'supply_chain', today=__import__('datetime').date(2026, 9, 22))
    return result['discovery_review']['items'][0]

@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))

def test_twenty_two_original_topics_are_distinct():
    assert len(ORIGINAL) == 22 and set(ORIGINAL) <= TEXT_FIELDS.get('supply_chain', set())

def test_partial_supplier_relationship_is_not_purchase_or_access(client):
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'supply_chain_register': {'items': [{'id': 'draft'}]}}})
    assert response.status_code == 200
    review = response.get_json()['discovery_review']['items'][0]['supply_chain_review']
    assert review['purchase_executed'] is review['account_access_changed'] is False

def test_context_source_does_not_attest_each_supply_chain_axis():
    result = evaluate_discovery({**COMMON, 'supply_chain_register': {'items': [{
        'id': 'draft', 'contract_state': 'reported_agreed', 'ethical_claim': 'Reported ethical sourcing'}]}}, 'supply_chain')
    review = result['discovery_review']['items'][0]['supply_chain_review']
    assert review['areas']['contract']['evidence_status'] != 'current'
    assert review['areas']['ethical']['evidence_status'] != 'current'
    assert review['certification_granted'] is False

def test_supplier_selection_and_agreement_can_precede_operational_period():
    row = review_for(title='Supplier decision', accountable_party='Founder', counterparty='Supplier',
        work_scope='Component supply', intended_output='Materials', recipient='Venture',
        record_type='sourcing_arrangement', selection_state='reported_selected',
        selection_observation='Supplier chosen after comparison.', selection_on='2026-01-02',
        contract_state='reported_agreed', contract_observation='Terms reported agreed.', contract_on='2026-01-10',
        starts_on='2026-02-01', review_on='2026-10-01')
    assert 'supply_chain_observation_before_start' not in row['issues']
    assert not row['field_errors']

def test_contract_expiry_before_later_exit_report_is_not_rejected_as_impossible():
    row = review_for(record_type='partner_relationship', contract_state='terminated',
        contract_observation='The parties later reported ending work.', contract_on='2026-08-20',
        contract_until='2026-06-30', review_on='2026-10-01')
    assert 'contract_until' not in row['field_errors']
    assert row['supply_chain_review']['contract_expired'] is True

def test_reported_acceptance_requires_a_dated_delivery_that_precedes_it():
    before = review_for(record_type='delivery_case', delivery_state='reported_delivered',
        delivery_observation='Parcel reported delivered.', delivery_on='2026-05-03',
        acceptance_state='reported_accepted', acceptance_observation='Recipient reports acceptance.',
        acceptance_on='2026-05-02', review_on='2026-10-01')
    assert 'supply_chain_acceptance_delivery_review' in before['issues']
    missing_delivery_date = review_for(record_type='delivery_case', delivery_state='reported_delivered',
        delivery_observation='Parcel reported delivered.', acceptance_state='reported_accepted',
        acceptance_observation='Recipient reports acceptance.', acceptance_on='2026-05-04', review_on='2026-10-01')
    assert 'supply_chain_acceptance_delivery_review' in missing_delivery_date['issues']
    ordered = review_for(record_type='delivery_case', delivery_state='reported_delivered',
        delivery_observation='Parcel reported delivered.', delivery_on='2026-05-03',
        acceptance_state='reported_accepted', acceptance_observation='Recipient reports acceptance.',
        acceptance_on='2026-05-04', review_on='2026-10-01')
    assert 'supply_chain_acceptance_delivery_review' not in ordered['issues']

def test_reported_recovery_needs_an_actual_prior_disruption_not_a_rehearsal():
    rehearsal = review_for(record_type='partner_relationship', recovery_state='reported_recovered',
        recovery_observation='Continuity exercise described as recovery.', recovery_on='2026-05-03',
        disruption_state='not_observed', disruption_observation='No disruption reported.',
        disruption_on='2026-05-01', review_on='2026-10-01')
    assert 'supply_chain_recovery_disruption_review' in rehearsal['issues']
    reversed_dates = review_for(record_type='partner_relationship', recovery_state='reported_recovered',
        recovery_observation='Recovery after disruption.', recovery_on='2026-05-01',
        disruption_state='observed', disruption_observation='Disruption reported.', disruption_on='2026-05-02',
        review_on='2026-10-01')
    assert 'supply_chain_recovery_disruption_review' in reversed_dates['issues']
    ordered = review_for(record_type='partner_relationship', recovery_state='reported_recovered',
        recovery_observation='Recovery after disruption.', recovery_on='2026-05-03',
        disruption_state='observed', disruption_observation='Disruption reported.', disruption_on='2026-05-02',
        review_on='2026-10-01')
    assert 'supply_chain_recovery_disruption_review' not in ordered['issues']

def test_review_date_cannot_precede_reported_event_and_future_event_is_field_error():
    before = review_for(record_type='delivery_case', delivery_state='reported_delivered',
        delivery_observation='Delivered.', delivery_on='2026-05-03', review_on='2026-05-02')
    assert 'supply_chain_review_before_event' in before['issues']
    future = review_for(record_type='delivery_case', delivery_state='reported_delivered',
        delivery_observation='Delivered.', delivery_on='2026-10-03', review_on='2026-10-04')
    assert 'delivery_on' in future['field_errors']

def test_no_supply_chain_report_authorizes_external_or_inventory_effects():
    data = review_for(record_type='partner_relationship')['supply_chain_review']
    assert {key: value for key, value in data.items() if key.endswith(('_executed','_changed','_updated','_granted','_authorized','_revoked'))} == {
        'purchase_executed': False, 'payment_executed': False, 'inventory_updated': False,
        'account_access_changed': False, 'credentials_revoked': False,
        'certification_granted': False, 'launch_authorized': False}

def test_scoped_sources_enforce_per_scope_and_total_occurrence_limits_without_trimming():
    refs = [{'id': 1, 'basis': 'a' * 64}, {'id': 2, 'basis': 'b' * 64}]
    exactly_1000 = []
    for index in range(50):
        item = {'id': f'partner-{index}'}
        for field in SUPPLY_CHAIN_EVIDENCE_FIELDS[:10]:
            item[field] = refs
        exactly_1000.append(item)
    validated = validate_register({'items': exactly_1000}, 'supply_chain')
    assert sum(len(item[field]) for item in validated['items'] for field in SUPPLY_CHAIN_EVIDENCE_FIELDS) == 1000
    over_cap = [{**item, SUPPLY_CHAIN_EVIDENCE_FIELDS[10]: refs} for item in exactly_1000]
    with pytest.raises(DiscoveryRegisterError, match='1000'):
        validate_register({'items': over_cap}, 'supply_chain')

    exactly_20 = {'id': 'one', SUPPLY_CHAIN_EVIDENCE_FIELDS[0]: [
        {'id': index + 1, 'basis': f'{index + 1:064x}'} for index in range(20)]}
    assert len(validate_register({'items': [exactly_20]}, 'supply_chain')['items'][0][SUPPLY_CHAIN_EVIDENCE_FIELDS[0]]) == 20
    too_many = {**exactly_20, SUPPLY_CHAIN_EVIDENCE_FIELDS[0]: [
        {'id': index + 1, 'basis': f'{index + 1:064x}'} for index in range(21)]}
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [too_many]}, 'supply_chain')
