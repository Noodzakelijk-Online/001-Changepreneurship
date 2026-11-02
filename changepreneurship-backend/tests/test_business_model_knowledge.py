"""Source-backed business-model references remain private and bounded."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from src.data.business_model_concept_details import BUSINESS_MODEL_CONCEPT_DETAILS, BUSINESS_MODEL_SOURCES
from src.data.financial_concept_details import enrich_master_concepts
from src.data.venture_knowledge_catalog import (
    APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE, MBA_MASTER_CONCEPTS, VentureKnowledgeCatalog,
)


class BusinessModelKnowledgeTests(unittest.TestCase):
    def test_exact_index_identity_and_coverage(self):
        original = json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8'))
        identity = lambda row: tuple(row[key] for key in ('id', 'concept', 'discipline', 'subdiscipline'))
        self.assertEqual(list(map(identity, original)), list(map(identity, MBA_MASTER_CONCEPTS)))
        self.assertTrue(all(row['definition'] is None for row in original))
        names = {row['concept'] for row in BUSINESS_MODEL_CONCEPT_DETAILS}
        self.assertEqual(names, {'Value creation', 'Value delivery', 'Value capture', 'Business Model Canvas',
                                 'Revenue model', 'Multi-sided platform', 'Network effects'})
        rows = [row for row in MBA_MASTER_CONCEPTS if row['concept'] in names]
        self.assertEqual(len(rows), 9)
        for row in rows:
            self.assertEqual(row['knowledge_status'], 'source_checked')
            self.assertEqual(row['formula_status'], 'not_applicable')
            self.assertIsNone(row['formula'])
            self.assertEqual(row['components'], ['business_model'])

    def test_sources_and_non_execution_boundaries(self):
        for source in BUSINESS_MODEL_SOURCES.values():
            self.assertTrue(source['title'].strip())
            self.assertTrue(source['url'].startswith('https://'))
            self.assertEqual(source['checked_on'], '2026-09-20')
        for row in BUSINESS_MODEL_CONCEPT_DETAILS:
            self.assertIn('not', row['formula_scope'])
            self.assertTrue(all(row[key].strip() for key in ('definition', 'diagnostic_question', 'example')))
        self.assertIn('negative', DOCUMENTED_KNOWLEDGE['network_effects']['definition'])
        self.assertIn('Non-commercial', DOCUMENTED_KNOWLEDGE['value_capture']['formula_scope'])

    def test_explicit_application_only_and_detached_scoped_metadata(self):
        ids = {row['knowledge_id'] for row in BUSINESS_MODEL_CONCEPT_DETAILS}
        self.assertEqual(ids, set(APPLICATION_SCOPES['business_model']))
        self.assertEqual(VentureKnowledgeCatalog.bind_evaluation('business_model', {'applied_concepts': []})['applied_knowledge'], [])
        for identity in ids:
            bound = VentureKnowledgeCatalog.bind_evaluation('business_model', {'applied_concepts': [identity]})
            unit = bound['applied_knowledge'][0]
            self.assertEqual(unit['knowledge_id'], identity)
            self.assertEqual(unit['content_version'], 1)
            self.assertTrue(unit['application_scope'])
            unit['source_references'][0]['url'] = 'mutated-result'
            self.assertTrue(DOCUMENTED_KNOWLEDGE[identity]['source_references'][0]['url'].startswith('https://'))
        with self.assertRaises(RuntimeError):
            VentureKnowledgeCatalog.bind_evaluation('finance_capital', {'applied_concepts': ['network_effects']})

    def test_selection_is_not_execution_and_unverified_sources_rejected(self):
        context = VentureKnowledgeCatalog.context_for('business_model', 'value', {})
        self.assertNotIn('applied_knowledge', context)
        self.assertEqual({row['knowledge_id'] for row in context['documented_concepts']},
                         {row['knowledge_id'] for row in BUSINESS_MODEL_CONCEPT_DETAILS})
        for field, invalid in [('concept', 'Invented business model'), ('source_ids', ['unread_source'])]:
            entries = deepcopy(BUSINESS_MODEL_CONCEPT_DETAILS)
            entries[0][field] = invalid
            with self.assertRaises(RuntimeError):
                enrich_master_concepts(json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8')), details=entries)
