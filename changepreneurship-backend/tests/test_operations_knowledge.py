"""Exact operations source scope; documentation alone is not execution."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from src.data.operations_concept_details import OPERATIONS_CONCEPT_DETAILS, OPERATIONS_SOURCES
from src.data.financial_concept_details import enrich_master_concepts
from src.data.venture_knowledge_catalog import APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE, MBA_MASTER_CONCEPTS, VentureKnowledgeCatalog


class OperationsKnowledgeTests(unittest.TestCase):
    def originals(self):
        return json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8'))

    def test_exact_source_identities_and_total_coverage(self):
        identity = lambda row: tuple(row[key] for key in ('id', 'concept', 'discipline', 'subdiscipline'))
        self.assertEqual(list(map(identity, self.originals())), list(map(identity, MBA_MASTER_CONCEPTS)))
        self.assertTrue(all(row['definition'] is None for row in self.originals()))
        expected = {
            'general_management_and_business_fundamentals__productivity',
            'operations_management_and_quality__capacity',
            'operations_management_and_quality__capacity_planning',
            'operations_management_and_quality__demand_planning',
        }
        self.assertEqual({key for entry in OPERATIONS_CONCEPT_DETAILS for key in entry['index_ids']}, expected)
        rows = [row for row in MBA_MASTER_CONCEPTS if row['id'] in expected]
        self.assertEqual(len(rows), 4)
        for row in rows:
            self.assertEqual(row['knowledge_status'], 'source_checked')
            self.assertEqual(row['components'], ['operations_delivery'])
            self.assertEqual(bool(row['formula']), row['formula_status'] == 'applicable')

    def test_sources_and_original_bounded_applications(self):
        self.assertEqual(len(OPERATIONS_SOURCES), 3)
        for source in OPERATIONS_SOURCES.values():
            self.assertEqual(source['checked_on'], '2026-09-20')
            self.assertEqual(source['access_scope'], 'public_article')
            self.assertTrue(source['url'].startswith('https://'))
        entries = {row['knowledge_id']: row for row in OPERATIONS_CONCEPT_DETAILS}
        for row in entries.values():
            self.assertTrue(all(row[key].strip() for key in ('definition', 'formula_scope', 'diagnostic_question', 'example')))
            self.assertEqual(DOCUMENTED_KNOWLEDGE[row['knowledge_id']]['source_index_ids'], row['index_ids'])
        self.assertIn('positive', entries['productivity']['formula_scope'])
        self.assertIn('not', entries['productivity']['formula_scope'])
        self.assertIn('zero', entries['capacity_planning']['formula_scope'])
        self.assertIn('original', entries['capacity_planning']['formula_scope'])
        self.assertIsNone(entries['demand_planning']['formula'])
        self.assertIsNone(entries['capacity']['formula'])

    def test_explicit_application_is_detached_and_component_scoped(self):
        ids = {row['knowledge_id'] for row in OPERATIONS_CONCEPT_DETAILS}
        self.assertEqual(set(APPLICATION_SCOPES['operations_delivery']), ids)
        self.assertEqual(VentureKnowledgeCatalog.bind_evaluation('operations_delivery', {'applied_concepts': []})['applied_knowledge'], [])
        context = VentureKnowledgeCatalog.context_for('operations_delivery', 'operations', {})
        self.assertNotIn('applied_knowledge', context)
        self.assertTrue(ids <= {row['knowledge_id'] for row in context['documented_concepts']})
        for identity in ids:
            bound = VentureKnowledgeCatalog.bind_evaluation('operations_delivery', {'applied_concepts': [identity]})['applied_knowledge'][0]
            self.assertTrue(bound['application_scope'])
            bound['source_references'][0]['url'] = 'mutated'
            self.assertTrue(DOCUMENTED_KNOWLEDGE[identity]['source_references'][0]['url'].startswith('https://'))
            for component in ('value_streams', 'supply_chain', 'quality_management'):
                with self.subTest(identity=identity, component=component), self.assertRaises(RuntimeError):
                    VentureKnowledgeCatalog.bind_evaluation(component, {'applied_concepts': [identity]})

    def test_wrong_identity_source_or_formula_scope_fails_closed(self):
        for key, value in [('concept', 'Autonomous delivery'), ('source_ids', ['unread_method']),
                           ('index_ids', ['operations_management_and_quality__production_planning']),
                           ('formula_scope', '')]:
            entries = deepcopy(OPERATIONS_CONCEPT_DETAILS)
            entries[0][key] = value
            with self.assertRaises(RuntimeError):
                enrich_master_concepts(self.originals(), details=entries)

    def test_nearby_topics_are_not_marked_implemented_by_association(self):
        expected = {'operations_management_and_quality__' + suffix for suffix in (
            'production_planning', 'scheduling')}
        expected.add('supply_chain_logistics_and_procurement__inventory')
        rows = [row for row in MBA_MASTER_CONCEPTS if row['id'] in expected]
        self.assertEqual({row['id'] for row in rows}, expected)
        self.assertTrue(all(row['knowledge_status'] == 'index_only' and row['definition'] is None for row in rows))
