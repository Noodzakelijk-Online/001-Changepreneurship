from tests.venture_builder_client import versioned_post, versioned_put
import json
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.data.venture_knowledge_catalog import MBA_MASTER_CONCEPTS, VentureKnowledgeCatalog
from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord


def raw_index():
    return json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8'))


def test_financial_concepts_are_individually_documented_without_replacing_the_index():
    original = raw_index()
    assert [(row['id'], row['concept'], row['discipline'], row['subdiscipline']) for row in MBA_MASTER_CONCEPTS] == [(row['id'], row['concept'], row['discipline'], row['subdiscipline']) for row in original]
    assert len(MBA_MASTER_CONCEPTS) == 2454
    for row in MBA_MASTER_CONCEPTS:
        if row['knowledge_status'] == 'source_checked':
            for field in ('definition', 'diagnostic_question', 'venture_phase', 'example', 'formula_scope'):
                assert isinstance(row.get(field), str) and row[field].strip(), (row['id'], field)
            assert row['source_references'], row['id']
            assert row['formula_status'] in {'applicable', 'not_applicable'}, row['id']
            assert bool(row['formula']) == (row['formula_status'] == 'applicable'), row['id']
        else:
            assert row['knowledge_status'] == 'index_only', row['id']
            assert row['definition'] is None, row['id']
    assert VentureKnowledgeCatalog.documented_coverage()['unique_names_case_sensitive'] == 2269
    assert VentureKnowledgeCatalog.documented_coverage()['unique_names_case_insensitive'] == 2268
    assert all(row['definition'] is None for row in original)


def test_financial_definitions_distinguish_unsupported_formulas_and_scope():
    by_name = {row['concept']: row for row in MBA_MASTER_CONCEPTS}
    assert by_name['Expense']['formula'] is None
    assert by_name['Expense']['formula_status'] == 'not_applicable'
    assert 'cash' in by_name['Profit']['formula_scope'].lower()
    assert 'positive' in by_name['Runway']['formula_scope'].lower()
    assert 'zero' in by_name['Operating leverage']['formula_scope'].lower()
    assert by_name['Working capital']['formula'] == 'working_capital = current_assets - current_liabilities'


def test_documented_context_is_component_scoped_and_detached():
    context = VentureKnowledgeCatalog.context_for('finance_capital', 'viability', {})
    assert 'cash_budget' in [row['knowledge_id'] for row in context['documented_concepts']]
    context['documented_concepts'][0]['source_references'][0]['url'] = 'corrupted'
    fresh = VentureKnowledgeCatalog.context_for('finance_capital', 'viability', {})
    assert 'corrupted' not in str(fresh)
    other = VentureKnowledgeCatalog.context_for('physical_footprint', 'enablers', {})
    assert {row['knowledge_id'] for row in other['documented_concepts']} == {
        'venture_physical_scope_and_place',
        'venture_facility_layout_context',
        'venture_scope_1_boundary_context',
        'venture_scope_2_boundary_context',
        'venture_scope_3_boundary_context',
        'venture_physical_resource_and_emissions_scope',
    }
    assert all(row['components'] == ['physical_footprint'] for row in other['documented_concepts'])


def test_duplicate_discipline_entries_keep_all_their_source_index_provenance():
    context = VentureKnowledgeCatalog.context_for('economic_model', 'value', {})
    contribution = next(row for row in context['documented_concepts'] if row['knowledge_id'] == 'contribution_margin')
    assert set(contribution['source_index_ids']) == {
        'managerial_accounting_and_management_control__contribution_margin',
        'entrepreneurship_and_venture_building__contribution_margin',
    }
    from src.services.venture_architecture_service import VentureArchitectureService
    valid_components = {row[0] for row in VentureArchitectureService.SPECS}
    for row in MBA_MASTER_CONCEPTS:
        if row['knowledge_status'] == 'source_checked':
            assert set(row['components']) <= valid_components


@pytest.mark.parametrize('mutation', ['unknown_concept', 'missing_source', 'dangling_relation', 'formula_without_scope', 'unknown_component', 'identity_override', 'unknown_field'])
def test_enrichment_rejects_broken_knowledge_before_it_can_be_used(mutation):
    from src.data.financial_concept_details import FINANCIAL_CONCEPT_DETAILS, enrich_master_concepts
    details = deepcopy(FINANCIAL_CONCEPT_DETAILS)
    if mutation == 'unknown_concept':
        details[0]['concept'] = 'Unknown invented concept'
    elif mutation == 'missing_source':
        details[0]['source_ids'] = ['not_a_source']
    elif mutation == 'dangling_relation':
        details[0]['related_concepts'] = ['Unknown invented relation']
    elif mutation == 'unknown_component':
        details[0]['components'] = ['not_a_venture_component']
    elif mutation == 'identity_override':
        details[0]['id'] = 'replacement-source-id'
        details[0]['discipline'] = 'replacement-source-discipline'
    elif mutation == 'unknown_field':
        details[0]['ignored_or_misspelled_field'] = 'not allowed'
    else:
        details[0]['formula_scope'] = ''
    with pytest.raises(RuntimeError):
        enrich_master_concepts(raw_index(), details=details)


@pytest.mark.parametrize('component,scenario,expected_ids', [
    ('economic_model', {'unit_label': 'session', 'currency': 'EUR', 'price_per_unit': '20', 'variable_cost_per_unit': '8', 'monthly_fixed_cost': '1000', 'monthly_sales_units': '100'}, {'contribution_margin', 'break_even_point', 'cost_volume_profit_analysis', 'revenue', 'fixed_cost', 'variable_cost'}),
    ('finance_capital', {'currency': 'EUR', 'opening_cash': '1000', 'monthly_cash_receipts': '100', 'monthly_cash_payments': '300', 'one_off_payment': '0', 'minimum_cash_reserve': '200', 'planning_months': '4'}, {'cash_budget', 'burn_rate', 'runway'}),
])
def test_executed_analysis_persists_versioned_provenance_without_public_leak(client, monkeypatch, component, scenario, expected_ids):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))
    inputs = {'current_state': 'Planning', 'desired_state': 'Test assumptions', 'accountable_owner': 'Founder', 'key_assumption': 'Customers pay on time', **scenario}
    route = '/api/v1/venture-builder/components/' + component + '/compose'
    response = versioned_post(client, route, json={'inputs': inputs})
    assert response.status_code == 200
    db.session.remove()
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id=component).one()
    private = record.get_section('brain_context', {})
    applied = private['applied_knowledge']
    assert {entry['knowledge_id'] for entry in applied} == expected_ids
    assert all(entry['content_version'] == 1 and entry['source_references'] and entry['application_scope'] for entry in applied)
    public = str(response.get_json()) + str(client.get('/api/v1/venture-builder/components').get_json())
    for term in ('applied_knowledge', 'source_references', 'formula_scope', 'documented_concepts', 'openstax.org'):
        assert term not in public
    invalid = versioned_post(client, route, json={'inputs': {**inputs, 'currency': '!'}})
    assert invalid.status_code == 200
    db.session.remove()
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id=component).one()
    assert record.get_section('brain_context', {})['applied_knowledge'] == []


def test_missing_knowledge_binding_fails_without_overwriting_prior_results(client, monkeypatch):
    from src.data.venture_knowledge_catalog import DOCUMENTED_KNOWLEDGE
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))
    route = '/api/v1/venture-builder/components/economic_model/compose'
    inputs = {'current_state': 'Planning', 'desired_state': 'Check costs', 'accountable_owner': 'Founder', 'key_assumption': 'Sales', 'unit_label': 'session', 'currency': 'EUR', 'price_per_unit': '20', 'variable_cost_per_unit': '8', 'monthly_fixed_cost': '1000', 'monthly_sales_units': '100'}
    prior = versioned_post(client, route, json={'inputs': inputs}).get_json()['record']
    monkeypatch.delitem(DOCUMENTED_KNOWLEDGE, 'contribution_margin')
    failed = versioned_post(client, route, json={'inputs': {**inputs, 'price_per_unit': '7'}})
    assert failed.status_code == 500
    assert failed.get_json()['error_code'] == 'VENTURE_BUILDER_OPERATION_FAILED'
    assert 'knowledge' not in str(failed.get_json())
    db.session.remove()
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id='economic_model').one()
    assert record.to_dict() == prior


def test_missing_common_input_does_not_claim_an_applied_analysis(client, monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))
    response = versioned_post(client, '/api/v1/venture-builder/components/economic_model/compose', json={'inputs': {'unit_label': 'session', 'currency': 'EUR', 'price_per_unit': '20', 'variable_cost_per_unit': '8', 'monthly_fixed_cost': '1000', 'monthly_sales_units': '100'}})
    assert response.get_json()['status'] == 'needs_input'
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id='economic_model').one()
    assert record.get_section('brain_context', {})['applied_knowledge'] == []
    assert record.get_section('brain_context', {})['applied_concepts'] == []


@pytest.mark.parametrize('changes', [
    {'inputs': {'price_per_unit': '7'}},
    {'accountable_owner': 'Replacement owner'},
    {'current_state': 'Changed delivery capacity'},
])
def test_editing_decision_inputs_marks_analysis_stale_and_keeps_reference_context(client, monkeypatch, changes):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))
    route = '/api/v1/venture-builder/components/economic_model'
    inputs = {'current_state': 'Planning', 'desired_state': 'Check costs', 'accountable_owner': 'Founder', 'key_assumption': 'Sales', 'unit_label': 'session', 'currency': 'EUR', 'price_per_unit': '20', 'variable_cost_per_unit': '8', 'monthly_fixed_cost': '1000', 'monthly_sales_units': '100'}
    assert versioned_post(client, route + '/compose', json={'inputs': inputs}).status_code == 200
    assert versioned_put(client, route, json={'review_date': '2027-01-01'}).status_code == 200
    db.session.remove()
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id='economic_model').one()
    assert record.get_section('brain_context', {})['applied_knowledge']
    assert versioned_put(client, route, json=changes).status_code == 200
    db.session.remove()
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id='economic_model').one()
    private = record.get_section('brain_context', {})
    assert private['applied_knowledge'] == []
    assert private['applied_concepts'] == []
    assert private['documented_concepts']
    outputs = record.get_section('outputs', {})
    assert outputs['last_result']
    assert outputs['analysis_review']['status'] == 'needs_review'
    assert outputs['analysis_review']['changed_fields']
    assert 'economic_scenario' not in outputs
