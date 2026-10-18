"""Offering reference content must retain original identities and bounded scope."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from src.data.offering_concept_details import OFFERING_CONCEPT_DETAILS, OFFERING_SOURCES
from src.data.financial_concept_details import enrich_master_concepts
from src.data.venture_knowledge_catalog import (
    APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE, MBA_MASTER_CONCEPTS, VentureKnowledgeCatalog,
)


class OfferingKnowledgeTests(unittest.TestCase):
    def test_original_rows_and_exact_names_remain_intact(self):
        raw = json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8'))
        identity = lambda row: tuple(row[key] for key in ('id', 'concept', 'discipline', 'subdiscipline'))
        self.assertEqual(list(map(identity, raw)), list(map(identity, MBA_MASTER_CONCEPTS)))
        self.assertTrue(all(row['definition'] is None for row in raw))
        names = {row['concept'] for row in OFFERING_CONCEPT_DETAILS}
        self.assertEqual(names, {'Product line', 'Product portfolio', 'Product lifecycle', 'Product roadmap'})
        enriched = [row for row in MBA_MASTER_CONCEPTS if row['concept'] in names]
        self.assertEqual(len(enriched), 7)
        for row in enriched:
            self.assertEqual(row['knowledge_status'], 'source_checked')
            self.assertEqual(row['formula_status'], 'not_applicable')
            self.assertIsNone(row['formula'])
            self.assertEqual(row['components'], ['offering_portfolio'])
            for field in ('definition', 'formula_scope', 'diagnostic_question', 'example'):
                self.assertTrue(row[field].strip())

    def test_source_and_lifecycle_boundary_are_explicit(self):
        for source in OFFERING_SOURCES.values():
            self.assertTrue(source['url'].startswith('https://'))
            self.assertTrue(source['title'].strip())
            self.assertEqual(source['checked_on'], '2026-09-20')
        for row in OFFERING_CONCEPT_DETAILS:
            self.assertIn('not', row['formula_scope'])
        scope = DOCUMENTED_KNOWLEDGE['product_lifecycle']['formula_scope']
        self.assertIn('operational', scope)
        self.assertIn('market', scope)
        self.assertIn('not', scope)

    def test_only_explicitly_applied_component_scoped_bindings(self):
        ids = {row['knowledge_id'] for row in OFFERING_CONCEPT_DETAILS}
        self.assertEqual(ids, set(APPLICATION_SCOPES['offering_portfolio']))
        for identity in ids:
            bound = VentureKnowledgeCatalog.bind_evaluation('offering_portfolio', {'applied_concepts': [identity]})
            unit = bound['applied_knowledge'][0]
            self.assertEqual(unit['knowledge_id'], identity)
            self.assertEqual(unit['content_version'], 1)
            self.assertTrue(unit['application_scope'])
            unit['source_references'][0]['url'] = 'changed-result'
            self.assertTrue(DOCUMENTED_KNOWLEDGE[identity]['source_references'][0]['url'].startswith('https://'))
        self.assertEqual(VentureKnowledgeCatalog.bind_evaluation('offering_portfolio', {'applied_concepts': []})['applied_knowledge'], [])
        with self.assertRaises(RuntimeError):
            VentureKnowledgeCatalog.bind_evaluation('finance_capital', {'applied_concepts': ['product_roadmap']})

    def test_selection_is_not_execution_and_invalid_sources_are_rejected(self):
        selected = VentureKnowledgeCatalog.context_for('offering_portfolio', 'value', {})
        self.assertNotIn('applied_knowledge', selected)
        self.assertEqual({row['knowledge_id'] for row in selected['documented_concepts']},
                         {row['knowledge_id'] for row in OFFERING_CONCEPT_DETAILS})
        self.assertEqual(len(DOCUMENTED_KNOWLEDGE['product_lifecycle']['source_index_ids']), 3)
        for key, invalid in [('concept', 'Invented offering concept'), ('source_ids', ['unread_source'])]:
            changed = deepcopy(OFFERING_CONCEPT_DETAILS)
            changed[0][key] = invalid
            with self.assertRaises(RuntimeError):
                enrich_master_concepts(json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8')), details=changed)
