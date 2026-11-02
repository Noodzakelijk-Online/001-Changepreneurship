"""Macro context is source-bound, jurisdiction-scoped and private to the Brain."""
import json
from pathlib import Path
import unittest

from src.data.macroeconomic_concept_details import (
    MACROECONOMIC_CONCEPT_DETAILS, MACROECONOMIC_SOURCES,
)
from src.data.venture_knowledge_catalog import MBA_MASTER_CONCEPTS, VentureKnowledgeCatalog


FAMILY = 'Macroeconomics and the global economy'


class MacroeconomicKnowledgeTests(unittest.TestCase):
    def test_eight_concepts_are_bound_to_exact_original_family_rows(self):
        original = json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8'))
        identity = lambda row: (row['id'], row['concept'], row['discipline'], row['subdiscipline'])
        self.assertEqual(list(map(identity, original)), list(map(identity, MBA_MASTER_CONCEPTS)))
        expected = {
            'Gross domestic product', 'Nominal GDP', 'Real GDP', 'Inflation',
            'Consumer Price Index', 'Monetary policy', 'Policy rate', 'Exchange rate',
        }
        details = {entry['knowledge_id']: entry for entry in MACROECONOMIC_CONCEPT_DETAILS}
        checked = [row for row in MBA_MASTER_CONCEPTS if row['discipline'] == FAMILY and row['knowledge_status'] == 'source_checked']
        self.assertEqual({entry['concept'] for entry in details.values()}, expected)
        self.assertEqual({row['concept'] for row in checked}, expected)
        self.assertEqual(len(checked), len(expected))
        self.assertTrue(all(row['formula'] is None and row['formula_status'] == 'not_applicable' for row in checked))
        self.assertTrue(all(row['source_references'] for row in checked))

    def test_sources_and_application_limits_are_explicit(self):
        self.assertEqual(len(MACROECONOMIC_SOURCES), 7)
        for source in MACROECONOMIC_SOURCES.values():
            self.assertTrue(source['url'].startswith('https://'))
            self.assertEqual(source['checked_on'], '2026-10-13')
            self.assertTrue(source['access_scope'])
        details = {entry['knowledge_id']: entry for entry in MACROECONOMIC_CONCEPT_DETAILS}
        self.assertIn('not a venture market size', details['macro_gross_domestic_product']['formula_scope'])
        self.assertIn('not a price-adjusted measure', details['macro_nominal_gdp']['formula_scope'])
        self.assertIn('does not represent every household', details['macro_consumer_price_index']['formula_scope'])
        self.assertIn('not automatically a venture’s deposit', details['macro_policy_rate']['formula_scope'])
        self.assertIn('not intended for transactions', details['macro_exchange_rate']['formula_scope'])

    def test_macro_context_routes_privately_to_external_environment(self):
        context = VentureKnowledgeCatalog.context_for('external_environment', 'market', {})
        selected = {entry['knowledge_id'] for entry in context['documented_concepts']}
        expected = {entry['knowledge_id'] for entry in MACROECONOMIC_CONCEPT_DETAILS}
        self.assertTrue(expected <= selected)
        self.assertNotIn('applied_knowledge', context)
        self.assertNotIn('framework_stack', context)
        coverage = VentureKnowledgeCatalog.documented_coverage()
        self.assertEqual(coverage['documented_unique_concepts'], 230)
        self.assertEqual(coverage['documented_rows'], 250)
        self.assertEqual(sum(row['knowledge_status'] == 'index_only' for row in MBA_MASTER_CONCEPTS), 2204)
