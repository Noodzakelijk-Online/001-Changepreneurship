"""Private pricing lenses supplement rather than replace exact scenario math."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from src.data.economic_concept_details import ECONOMIC_CONCEPT_DETAILS, ECONOMIC_SOURCES
from src.data.financial_concept_details import enrich_master_concepts
from src.data.venture_knowledge_catalog import APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE, MBA_MASTER_CONCEPTS, VentureKnowledgeCatalog


class EconomicKnowledgeTests(unittest.TestCase):
    def test_original_identity_and_exact_coverage(self):
        original = json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8'))
        identity = lambda row: tuple(row[key] for key in ('id', 'concept', 'discipline', 'subdiscipline'))
        self.assertEqual(list(map(identity, original)), list(map(identity, MBA_MASTER_CONCEPTS)))
        self.assertTrue(all(row['definition'] is None for row in original))
        names = {row['concept'] for row in ECONOMIC_CONCEPT_DETAILS}
        self.assertEqual(names, {'Usage-based pricing', 'Cost-plus pricing'})
        rows = [row for row in MBA_MASTER_CONCEPTS if row['concept'] in names]
        self.assertEqual({row['id'] for row in rows}, {'business_models_and_revenue_models__usage_based_pricing', 'marketing__cost_plus_pricing'})
        for row in rows:
            self.assertEqual(row['knowledge_status'], 'source_checked')
            self.assertEqual(row['components'], ['economic_model'])
            self.assertIsNone(row['formula'])
            self.assertEqual(row['formula_status'], 'not_applicable')

    def test_primary_sources_and_authored_application_limits(self):
        self.assertEqual({source['url'] for source in ECONOMIC_SOURCES.values()}, {
            'https://docs.stripe.com/billing/subscriptions/usage-based',
            'https://www.monash.edu/business/marketing/marketing-dictionary/c/cost-plus-pricing',
        })
        for source in ECONOMIC_SOURCES.values():
            self.assertEqual(source['checked_on'], '2026-09-20')
        for row in ECONOMIC_CONCEPT_DETAILS:
            self.assertIn('not', row['formula_scope'])
            self.assertTrue(all(row[key].strip() for key in ('definition', 'diagnostic_question', 'example')))
            self.assertEqual(len(DOCUMENTED_KNOWLEDGE[row['knowledge_id']]['source_index_ids']), 1)

    def test_binding_stays_explicit_and_preserves_three_arithmetic_lenses(self):
        arithmetic = {'contribution_margin', 'break_even_point', 'cost_volume_profit_analysis'}
        pricing = {row['knowledge_id'] for row in ECONOMIC_CONCEPT_DETAILS}
        scenario_inputs = {'revenue', 'fixed_cost', 'variable_cost'}
        self.assertEqual(set(APPLICATION_SCOPES['economic_model']), arithmetic | pricing | scenario_inputs)
        self.assertEqual(VentureKnowledgeCatalog.bind_evaluation('economic_model', {'applied_concepts': []})['applied_knowledge'], [])
        scenario = VentureKnowledgeCatalog.evaluate('economic_model', {
            'unit_label': 'session', 'currency': 'EUR', 'price_per_unit': '20',
            'variable_cost_per_unit': '8', 'monthly_fixed_cost': '1000', 'monthly_sales_units': '100',
        })
        self.assertEqual(set(scenario['applied_concepts']), arithmetic | scenario_inputs)
        self.assertEqual(scenario['calculated_metrics']['monthly_operating_result'], '200')
        self.assertEqual(scenario['calculated_metrics']['minimum_whole_units_to_cover_costs'], '84')
        for identity in pricing:
            row = VentureKnowledgeCatalog.bind_evaluation('economic_model', {'applied_concepts': [identity]})['applied_knowledge'][0]
            self.assertTrue(row['application_scope'])
            row['source_references'][0]['url'] = 'changed'
            self.assertTrue(DOCUMENTED_KNOWLEDGE[identity]['source_references'][0]['url'].startswith('https://'))
            with self.assertRaises(RuntimeError):
                VentureKnowledgeCatalog.bind_evaluation('finance_capital', {'applied_concepts': [identity]})

    def test_context_is_not_execution_and_invalid_provenance_is_rejected(self):
        context = VentureKnowledgeCatalog.context_for('economic_model', 'value', {})
        self.assertNotIn('applied_knowledge', context)
        self.assertTrue({'usage_based_pricing', 'cost_plus_pricing'} <= {row['knowledge_id'] for row in context['documented_concepts']})
        for key, value in [('concept', 'Unindexed automatic tariff'), ('source_ids', ['unread_tax_rules'])]:
            details = deepcopy(ECONOMIC_CONCEPT_DETAILS)
            details[0][key] = value
            with self.assertRaises(RuntimeError):
                enrich_master_concepts(json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8')), details=details)
