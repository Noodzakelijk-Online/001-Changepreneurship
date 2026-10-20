"""Exact identities and narrow, private advantage questions."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from src.data.advantage_concept_details import ADVANTAGE_CONCEPT_DETAILS, ADVANTAGE_SOURCES
from src.data.financial_concept_details import enrich_master_concepts
from src.data.venture_knowledge_catalog import APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE, MBA_MASTER_CONCEPTS, VentureKnowledgeCatalog


class AdvantageKnowledgeTests(unittest.TestCase):
    def test_original_identity_and_exact_coverage(self):
        original = json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8'))
        identity = lambda row: tuple(row[key] for key in ('id', 'concept', 'discipline', 'subdiscipline'))
        self.assertEqual(list(map(identity, original)), list(map(identity, MBA_MASTER_CONCEPTS)))
        self.assertTrue(all(row['definition'] is None for row in original))
        names = {row['concept'] for row in ADVANTAGE_CONCEPT_DETAILS}
        self.assertEqual(names, {'Resource-Based View', 'VRIO framework', 'Distinctive capability'})
        rows = [row for row in MBA_MASTER_CONCEPTS if row['concept'] in names]
        self.assertEqual(len(rows), 3)
        for row in rows:
            self.assertEqual(row['knowledge_status'], 'source_checked')
            expected_components = (['competitive_advantage', 'capabilities_assets']
                                   if row['concept'] in {'Resource-Based View', 'Distinctive capability'}
                                   else ['competitive_advantage'])
            self.assertEqual(row['components'], expected_components)
            self.assertIsNone(row['formula'])
            self.assertEqual(row['formula_status'], 'not_applicable')
        coverage = VentureKnowledgeCatalog.documented_coverage()
        self.assertEqual(coverage['documented_unique_concepts'], 230)
        self.assertEqual(coverage['documented_rows'], 250)
        self.assertEqual(sum(row['knowledge_status'] == 'index_only' for row in MBA_MASTER_CONCEPTS), 2204)

    def test_checked_source_and_authored_limits(self):
        for source in ADVANTAGE_SOURCES.values():
            self.assertTrue(source['url'].startswith('https://openstax.org/'))
            self.assertEqual(source['checked_on'], '2026-09-20')
        for row in ADVANTAGE_CONCEPT_DETAILS:
            self.assertIn('not', row['formula_scope'].lower())
            self.assertTrue(all(row[key].strip() for key in ('definition', 'diagnostic_question', 'example')))
            self.assertEqual(len(DOCUMENTED_KNOWLEDGE[row['knowledge_id']]['source_index_ids']), 1)
        self.assertIn('lawful access', DOCUMENTED_KNOWLEDGE['resource_based_view']['formula_scope'])
        self.assertIn('legal protection', DOCUMENTED_KNOWLEDGE['vrio_framework']['formula_scope'])
        self.assertIn('intended strengthening action', DOCUMENTED_KNOWLEDGE['distinctive_capability']['formula_scope'])

    def test_applied_binding_is_explicit_component_scoped_and_detached(self):
        ids = {row['knowledge_id'] for row in ADVANTAGE_CONCEPT_DETAILS}
        self.assertEqual(ids, set(APPLICATION_SCOPES['competitive_advantage']))
        self.assertEqual(VentureKnowledgeCatalog.bind_evaluation('competitive_advantage', {'applied_concepts': []})['applied_knowledge'], [])
        for identity in ids:
            row = VentureKnowledgeCatalog.bind_evaluation('competitive_advantage', {'applied_concepts': [identity]})['applied_knowledge'][0]
            self.assertEqual(row['content_version'], 1)
            self.assertTrue(row['application_scope'])
            row['source_references'][0]['url'] = 'changed'
            self.assertTrue(DOCUMENTED_KNOWLEDGE[identity]['source_references'][0]['url'].startswith('https://'))
            with self.assertRaises(RuntimeError):
                VentureKnowledgeCatalog.bind_evaluation('strategic_choices', {'applied_concepts': [identity]})

    def test_context_does_not_imply_execution_and_invalid_provenance_rejected(self):
        context = VentureKnowledgeCatalog.context_for('competitive_advantage', 'strategy', {})
        self.assertNotIn('applied_knowledge', context)
        self.assertEqual({row['knowledge_id'] for row in context['documented_concepts']}, {row['knowledge_id'] for row in ADVANTAGE_CONCEPT_DETAILS})
        for key, value in [('concept', 'Unindexed moat score'), ('source_ids', ['unread_barney_paper'])]:
            details = deepcopy(ADVANTAGE_CONCEPT_DETAILS)
            details[0][key] = value
            with self.assertRaises(RuntimeError):
                enrich_master_concepts(json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8')), details=details)
