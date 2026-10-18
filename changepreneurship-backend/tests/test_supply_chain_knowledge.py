"""Exact source identities and bounded supply-chain knowledge, not execution proof."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from src.data.supply_chain_concept_details import SUPPLY_CHAIN_CONCEPT_DETAILS, SUPPLY_CHAIN_SOURCES
from src.data.financial_concept_details import enrich_master_concepts
from src.data.venture_knowledge_catalog import APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE, MBA_MASTER_CONCEPTS, VentureKnowledgeCatalog


class SupplyChainKnowledgeTests(unittest.TestCase):
    def originals(self):
        return json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8'))

    def test_exact_identity_coverage_without_raw_index_replacement(self):
        identity = lambda row: tuple(row[key] for key in ('id', 'concept', 'discipline', 'subdiscipline'))
        self.assertEqual(list(map(identity, self.originals())), list(map(identity, MBA_MASTER_CONCEPTS)))
        self.assertTrue(all(row['definition'] is None and row['formula'] is None for row in self.originals()))
        expected = {'supply_chain_logistics_and_procurement__' + suffix for suffix in (
            'procurement', 'supplier_selection', 'outsourcing', 'supply_chain_resilience')}
        self.assertEqual({key for entry in SUPPLY_CHAIN_CONCEPT_DETAILS for key in entry['index_ids']}, expected)
        rows = [row for row in MBA_MASTER_CONCEPTS if row['id'] in expected]
        self.assertEqual(len(rows), 4)
        for row in rows:
            self.assertEqual(row['knowledge_status'], 'source_checked')
            self.assertEqual(row['components'], ['supply_chain'])
            self.assertIsNone(row['formula'])
            self.assertEqual(row['formula_status'], 'not_applicable')

    def test_sources_and_original_non_executing_applications(self):
        self.assertEqual(len(SUPPLY_CHAIN_SOURCES), 2)
        for source in SUPPLY_CHAIN_SOURCES.values():
            self.assertEqual(source['checked_on'], '2026-09-22')
            self.assertEqual(source['access_scope'], 'public_article')
            self.assertTrue(source['url'].startswith('https://www.ibm.com/think/topics/'))
        entries = {row['knowledge_id']: row for row in SUPPLY_CHAIN_CONCEPT_DETAILS}
        for row in entries.values():
            self.assertTrue(all(row[key].strip() for key in ('definition', 'formula_scope', 'diagnostic_question', 'example')))
            self.assertEqual(DOCUMENTED_KNOWLEDGE[row['knowledge_id']]['source_index_ids'], row['index_ids'])
            self.assertIn('not', row['formula_scope'].lower())
        self.assertIn('retained', entries['outsourcing']['formula_scope'])
        self.assertIn('selection', entries['procurement']['formula_scope'])
        self.assertIn('score', entries['supply_chain_resilience']['formula_scope'])

    def test_context_does_not_count_as_application_and_binding_is_scoped(self):
        ids = {row['knowledge_id'] for row in SUPPLY_CHAIN_CONCEPT_DETAILS}
        self.assertEqual(set(APPLICATION_SCOPES['supply_chain']), ids)
        self.assertEqual(VentureKnowledgeCatalog.bind_evaluation('supply_chain', {'applied_concepts': []})['applied_knowledge'], [])
        context = VentureKnowledgeCatalog.context_for('supply_chain', 'operations', {})
        self.assertNotIn('applied_knowledge', context)
        self.assertTrue(ids <= {row['knowledge_id'] for row in context['documented_concepts']})
        for identity in ids:
            bound = VentureKnowledgeCatalog.bind_evaluation('supply_chain', {'applied_concepts': [identity]})['applied_knowledge'][0]
            self.assertTrue(bound['application_scope'])
            bound['source_references'][0]['url'] = 'mutated'
            self.assertTrue(DOCUMENTED_KNOWLEDGE[identity]['source_references'][0]['url'].startswith('https://'))
            for component in ('operations_delivery', 'quality_management', 'external_relationships'):
                with self.subTest(identity=identity, component=component), self.assertRaises(RuntimeError):
                    VentureKnowledgeCatalog.bind_evaluation(component, {'applied_concepts': [identity]})

    def test_invalid_identity_source_and_scope_fail_closed(self):
        for key, value in [('concept', 'Automatically approved supplier'), ('source_ids', ['unread_method']),
                           ('index_ids', ['supply_chain_logistics_and_procurement__inventory']),
                           ('formula_scope', '')]:
            entries = deepcopy(SUPPLY_CHAIN_CONCEPT_DETAILS)
            entries[0][key] = value
            with self.assertRaises(RuntimeError):
                enrich_master_concepts(self.originals(), details=entries)

    def test_adjacent_topics_remain_index_only(self):
        expected = {'supply_chain_logistics_and_procurement__' + suffix for suffix in (
            'inventory', 'inventory_turnover', 'abc_inventory_analysis')}
        rows = [row for row in MBA_MASTER_CONCEPTS if row['id'] in expected]
        self.assertEqual({row['id'] for row in rows}, expected)
        self.assertTrue(all(row['knowledge_status'] == 'index_only' and row['definition'] is None for row in rows))
