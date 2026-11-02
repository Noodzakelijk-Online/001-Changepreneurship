"""Exact, jurisdiction-scoped knowledge for international market decisions."""
import json
from pathlib import Path
import unittest

from src.data.international_business_concept_details import (
    INTERNATIONAL_BUSINESS_CONCEPT_DETAILS, INTERNATIONAL_BUSINESS_SOURCES,
)
from src.data.venture_knowledge_catalog import MBA_MASTER_CONCEPTS, VentureKnowledgeCatalog


FAMILY = 'International business and cross-cultural management'


class InternationalBusinessKnowledgeTests(unittest.TestCase):
    def test_eight_records_cover_only_their_exact_original_family_rows(self):
        original = json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8'))
        source_identity = lambda row: (row['id'], row['concept'], row['discipline'], row['subdiscipline'])
        self.assertEqual(list(map(source_identity, original)), list(map(source_identity, MBA_MASTER_CONCEPTS)))
        details = {entry['knowledge_id']: entry for entry in INTERNATIONAL_BUSINESS_CONCEPT_DETAILS}
        self.assertEqual(len(details), 8)
        expected = {
            'Foreign market entry', 'Exporting', 'Country risk', 'Global supply chain',
            'Tariff', 'Trade barrier', 'Export control', 'Sanction',
        }
        self.assertEqual({entry['concept'] for entry in details.values()}, expected)
        checked = [row for row in MBA_MASTER_CONCEPTS if row['discipline'] == FAMILY
                   and row['knowledge_status'] == 'source_checked' and row['knowledge_id'] in details]
        self.assertEqual({row['concept'] for row in checked}, expected)
        self.assertEqual(len(checked), 8)
        self.assertTrue(all(row['formula'] is None and row['formula_status'] == 'not_applicable' for row in checked))
        self.assertTrue(all(row['source_references'] for row in checked))
        self.assertTrue(all(row['definition'] is None for row in original))

    def test_records_are_explicit_about_currentness_jurisdiction_and_non_advice(self):
        self.assertEqual(len(INTERNATIONAL_BUSINESS_SOURCES), 8)
        for source in INTERNATIONAL_BUSINESS_SOURCES.values():
            self.assertTrue(source['url'].startswith('https://'))
            self.assertEqual(source['checked_on'], '2026-10-13')
            self.assertTrue(source['access_scope'])
        details = {entry['knowledge_id']: entry for entry in INTERNATIONAL_BUSINESS_CONCEPT_DETAILS}
        self.assertIn('general country rating', details['international_country_risk']['formula_scope'])
        self.assertIn('does not classify', details['international_export_control']['formula_scope'])
        self.assertIn('performs no screening', details['international_sanction']['formula_scope'])
        self.assertIn('not a complete inventory', details['international_trade_barrier']['formula_scope'])
        self.assertIn('bound commitments', details['international_tariff']['formula_scope'])

    def test_private_component_context_contains_relevant_documents_not_public_framework_assignments(self):
        context = VentureKnowledgeCatalog.context_for(
            'external_environment', 'market',
            {'current_state': 'Cross-border exports involve tariffs, trade barriers, sanctions and controlled technology.'},
        )
        relevant = {entry['knowledge_id'] for entry in context['documented_concepts']}
        self.assertTrue({
            'international_foreign_market_entry', 'international_country_risk',
            'international_tariff', 'international_trade_barrier',
            'international_export_control', 'international_sanction',
        }.issubset(relevant))
        self.assertNotIn('framework_stack', context)
        self.assertEqual(context['component_id'], 'external_environment')
        coverage = VentureKnowledgeCatalog.documented_coverage()
        self.assertEqual(coverage['documented_unique_concepts'], 230)
        self.assertEqual(coverage['documented_rows'], 250)
        self.assertEqual(sum(row['knowledge_status'] == 'index_only' for row in MBA_MASTER_CONCEPTS), 2204)

