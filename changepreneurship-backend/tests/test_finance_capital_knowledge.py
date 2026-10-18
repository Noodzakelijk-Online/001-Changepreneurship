"""Finance concepts stay source-bound and internal, without advice or calculations."""
import json
from pathlib import Path
from types import SimpleNamespace

from src.data.financial_concept_details import FINANCIAL_CONCEPT_DETAILS, SOURCES
from src.data.venture_knowledge_catalog import MBA_MASTER_CONCEPTS, VentureKnowledgeCatalog
from src.models.mvp_logic import VentureComponentRecord
from src.services.venture_economics import evaluate_economics
from tests.venture_builder_client import versioned_post


FAMILY = 'Corporate finance'
EXPECTED = {
    'Time value of money', 'Present value', 'Net present value',
    'Capital budgeting', 'Incremental cash flow', 'Debt financing',
    'Equity financing', 'Operating leverage',
}
NEW = EXPECTED - {'Operating leverage'}


def test_financial_concepts_match_exact_original_rows_and_have_current_sources():
    original = json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8'))
    identity = lambda row: (row['id'], row['concept'], row['discipline'], row['subdiscipline'])
    assert list(map(identity, original)) == list(map(identity, MBA_MASTER_CONCEPTS))

    checked = [row for row in MBA_MASTER_CONCEPTS
               if row['discipline'] == FAMILY and row['knowledge_status'] == 'source_checked']
    assert {row['concept'] for row in checked} == EXPECTED
    assert len(checked) == len(EXPECTED)
    assert all(row['formula'] is None and row['formula_status'] == 'not_applicable'
               for row in checked if row['concept'] in NEW)
    assert all(row['source_references'] for row in checked)

    economic_rows = [row for row in MBA_MASTER_CONCEPTS
                     if 'economic_model' in row.get('components', [])
                     and row['knowledge_status'] == 'source_checked']
    assert {'Fixed cost', 'Variable cost', 'Revenue'} <= {
        row['concept'] for row in economic_rows
    }
    assert all(row['source_references'] for row in economic_rows)

    details = {entry['concept']: entry for entry in FINANCIAL_CONCEPT_DETAILS}
    assert EXPECTED <= set(details)
    assert 'not a venture default' in details['Time value of money']['formula_scope']
    assert 'no proceed/reject recommendation' in details['Net present value']['formula_scope']
    assert 'no lender or product is recommended' in details['Debt financing']['formula_scope']
    assert 'no terms or suitability are assessed' in details['Equity financing']['formula_scope']

    for source_id in ('capital_appraisal', 'business_funding'):
        source = SOURCES[source_id]
        assert source['url'].startswith('https://')
        assert source['checked_on'] == '2026-10-15'
        assert source['access_scope']


def test_finance_context_links_concepts_without_exposing_frameworks_or_applying_methods():
    context = VentureKnowledgeCatalog.context_for(
        'finance_capital', 'viability', {'funding': 'debt financing and future cash flow'}
    )
    documented = {entry['concept'] for entry in context['documented_concepts']}
    assert NEW <= documented
    assert 'framework_stack' not in context
    assert 'applied_knowledge' not in context
    assert all(entry['formula'] is None for entry in context['documented_concepts']
               if entry['concept'] in NEW)


def test_economic_scenario_binds_only_the_cost_and_revenue_concepts_it_calculates():
    evaluated = evaluate_economics({
        'unit_label': 'service session', 'currency': 'EUR', 'price_per_unit': '100',
        'variable_cost_per_unit': '30', 'monthly_fixed_cost': '700',
        'monthly_sales_units': '12',
    })
    bound = VentureKnowledgeCatalog.bind_evaluation('economic_model', evaluated)
    applied = {item['knowledge_id']: item for item in bound['applied_knowledge']}

    assert {'fixed_cost', 'variable_cost', 'revenue', 'contribution_margin',
            'break_even_point', 'cost_volume_profit_analysis'} <= set(applied)
    assert 'profit' not in applied
    assert 'cash_flow_statement' not in applied
    assert 'does not recognize revenue' in applied['revenue']['application_scope']
    assert 'does not verify cost classification' in applied['fixed_cost']['application_scope']
    assert evaluated['calculated_metrics']['monthly_revenue'] == '1200'
    assert evaluated['calculated_metrics']['monthly_operating_result'] == '140'


def test_invalid_economic_scenario_does_not_claim_applied_calculations():
    evaluated = evaluate_economics({'unit_label': 'session', 'currency': 'EUR'})

    assert evaluated['status'] == 'needs_input'
    assert evaluated['applied_concepts'] == []
    assert evaluated['calculated_metrics'] == {}


def test_economic_concepts_stay_private_during_persisted_component_composition(client, monkeypatch):
    monkeypatch.setattr(
        'src.routes.venture_builder.verify_session_token',
        lambda: (SimpleNamespace(id=91), None, None, 200),
    )
    response = versioned_post(client, '/api/v1/venture-builder/components/economic_model/compose', json={
        'inputs': {
            'current_state': 'A single service is being planned.',
            'desired_state': 'Review a transparent monthly price and cost scenario.',
            'accountable_owner': 'Founder',
            'key_assumption': 'The entered monthly volume is an unverified assumption.',
            'unit_label': 'service session', 'currency': 'EUR', 'price_per_unit': '100',
            'variable_cost_per_unit': '30', 'monthly_fixed_cost': '700', 'monthly_sales_units': '12',
            'economic_register': {'items': [{
                'id': 'pricing', 'title': 'Service pricing', 'accountable_party': 'Founder',
                'pricing_mode': 'fixed', 'pricing_basis': 'Per service session', 'currency': 'EUR',
            }]},
        },
    })

    assert response.status_code == 200
    public = response.get_json()
    assert public['calculated_metrics']['monthly_revenue'] == '1200'
    assert 'applied_concepts' not in public
    assert 'applied_knowledge' not in public
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id='economic_model').one()
    private_context = record.get_section('brain_context', {})
    applied = {entry['knowledge_id'] for entry in private_context['applied_knowledge']}
    assert {'fixed_cost', 'variable_cost', 'revenue', 'contribution_margin',
            'break_even_point', 'cost_volume_profit_analysis'} <= applied
