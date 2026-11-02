"""The original market index gains private bounded references, not forecasts."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from src.data.market_concept_details import MARKET_CONCEPT_DETAILS, MARKET_SOURCES
from src.data.financial_concept_details import enrich_master_concepts
from src.data.venture_knowledge_catalog import APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE, MBA_MASTER_CONCEPTS, VentureKnowledgeCatalog


class MarketKnowledgeTests(unittest.TestCase):
    def test_source_identity_and_exact_coverage(self):
        original = json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8'))
        identity = lambda row: tuple(row[key] for key in ('id', 'concept', 'discipline', 'subdiscipline'))
        self.assertEqual(list(map(identity, original)), list(map(identity, MBA_MASTER_CONCEPTS)))
        self.assertTrue(all(row['definition'] is None for row in original))
        names = {row['concept'] for row in MARKET_CONCEPT_DETAILS}
        self.assertEqual(names, {'Total Addressable Market', 'Serviceable Available Market', 'Serviceable Obtainable Market', 'Market segmentation', 'Market potential'})
        rows = [row for row in MBA_MASTER_CONCEPTS if row['concept'] in names]
        self.assertEqual(len(rows), 5)
        for row in rows:
            self.assertEqual(row['knowledge_status'], 'source_checked')
            self.assertEqual(row['components'], ['market_demand'])
            self.assertIsNone(row['formula'])
            self.assertEqual(row['formula_status'], 'not_applicable')

    def test_sources_and_estimate_boundaries(self):
        for source in MARKET_SOURCES.values():
            self.assertTrue(source['url'].startswith('https://'))
            self.assertTrue(source['title'].strip())
            self.assertEqual(source['checked_on'], '2026-09-20')
        for row in MARKET_CONCEPT_DETAILS:
            self.assertIn('not', row['formula_scope'])
            self.assertTrue(all(row[key].strip() for key in ('definition', 'diagnostic_question', 'example')))
        self.assertIn('estimated', DOCUMENTED_KNOWLEDGE['serviceable_obtainable_market']['definition'])
        self.assertIn('observed', DOCUMENTED_KNOWLEDGE['market_potential']['definition'])

    def test_application_is_explicit_component_scoped_and_detached(self):
        ids = {row['knowledge_id'] for row in MARKET_CONCEPT_DETAILS}
        self.assertEqual(ids, set(APPLICATION_SCOPES['market_demand']))
        self.assertEqual(VentureKnowledgeCatalog.bind_evaluation('market_demand', {'applied_concepts': []})['applied_knowledge'], [])
        for identity in ids:
            row = VentureKnowledgeCatalog.bind_evaluation('market_demand', {'applied_concepts': [identity]})['applied_knowledge'][0]
            self.assertEqual(row['content_version'], 1)
            self.assertTrue(row['application_scope'])
            row['source_references'][0]['url'] = 'changed'
            self.assertTrue(DOCUMENTED_KNOWLEDGE[identity]['source_references'][0]['url'].startswith('https://'))
        with self.assertRaises(RuntimeError):
            VentureKnowledgeCatalog.bind_evaluation('finance_capital', {'applied_concepts': ['total_addressable_market']})

    def test_reference_selection_is_not_execution_and_bad_provenance_is_rejected(self):
        context = VentureKnowledgeCatalog.context_for('market_demand', 'market', {})
        self.assertNotIn('applied_knowledge', context)
        self.assertTrue({row['knowledge_id'] for row in MARKET_CONCEPT_DETAILS} <= {row['knowledge_id'] for row in context['documented_concepts']})
        for key, value in [('concept', 'Invented market concept'), ('source_ids', ['unread_market_source'])]:
            details = deepcopy(MARKET_CONCEPT_DETAILS)
            details[0][key] = value
            with self.assertRaises(RuntimeError):
                enrich_master_concepts(json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8')), details=details)
