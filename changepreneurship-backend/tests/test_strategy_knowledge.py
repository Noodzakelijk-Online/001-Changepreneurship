"""Exact original identities and bounded private strategy references."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from src.data.strategy_concept_details import STRATEGY_CONCEPT_DETAILS, STRATEGY_SOURCES
from src.data.financial_concept_details import enrich_master_concepts
from src.data.venture_knowledge_catalog import APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE, MBA_MASTER_CONCEPTS, VentureKnowledgeCatalog


class StrategyKnowledgeTests(unittest.TestCase):
    def test_original_identity_and_exact_coverage(self):
        original = json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8'))
        identity = lambda row: tuple(row[key] for key in ('id', 'concept', 'discipline', 'subdiscipline'))
        self.assertEqual(list(map(identity, original)), list(map(identity, MBA_MASTER_CONCEPTS)))
        self.assertTrue(all(row['definition'] is None for row in original))
        names = {row['concept'] for row in STRATEGY_CONCEPT_DETAILS}
        self.assertEqual(names, {'Strategic choice', 'Strategic trade-offs', 'Opportunity cost', 'Make-or-buy decision'})
        rows = [row for row in MBA_MASTER_CONCEPTS if row['concept'] in names]
        self.assertEqual(len(rows), 6)
        for row in rows:
            self.assertEqual(row['knowledge_status'], 'source_checked')
            self.assertEqual(row['components'], ['strategic_choices'])
            self.assertIsNone(row['formula'])
            self.assertEqual(row['formula_status'], 'not_applicable')

    def test_source_provenance_and_limits(self):
        for source in STRATEGY_SOURCES.values():
            self.assertTrue(source['url'].startswith('https://'))
            self.assertEqual(source['checked_on'], '2026-09-20')
        for row in STRATEGY_CONCEPT_DETAILS:
            self.assertIn('not', row['formula_scope'].lower())
            self.assertTrue(all(row[key].strip() for key in ('definition', 'diagnostic_question', 'example')))
        self.assertIn('Changepreneurship', DOCUMENTED_KNOWLEDGE['strategic_choice']['formula_scope'])
        self.assertEqual(len(DOCUMENTED_KNOWLEDGE['opportunity_cost']['source_index_ids']), 2)

    def test_execution_binding_is_explicit_detached_and_component_scoped(self):
        ids = {row['knowledge_id'] for row in STRATEGY_CONCEPT_DETAILS}
        self.assertEqual(ids, set(APPLICATION_SCOPES['strategic_choices']))
        self.assertEqual(VentureKnowledgeCatalog.bind_evaluation('strategic_choices', {'applied_concepts': []})['applied_knowledge'], [])
        for identity in ids:
            row = VentureKnowledgeCatalog.bind_evaluation('strategic_choices', {'applied_concepts': [identity]})['applied_knowledge'][0]
            self.assertEqual(row['content_version'], 1)
            self.assertTrue(row['application_scope'])
            row['source_references'][0]['url'] = 'changed'
            self.assertTrue(DOCUMENTED_KNOWLEDGE[identity]['source_references'][0]['url'].startswith('https://'))
        with self.assertRaises(RuntimeError):
            VentureKnowledgeCatalog.bind_evaluation('finance_capital', {'applied_concepts': ['strategic_choice']})

    def test_selection_is_not_execution_and_unread_provenance_rejected(self):
        context = VentureKnowledgeCatalog.context_for('strategic_choices', 'strategy', {})
        self.assertNotIn('applied_knowledge', context)
        self.assertTrue({row['knowledge_id'] for row in STRATEGY_CONCEPT_DETAILS} <= {row['knowledge_id'] for row in context['documented_concepts']})
        for key, value in [('concept', 'Invented strategy method'), ('source_ids', ['unread_strategy_source'])]:
            details = deepcopy(STRATEGY_CONCEPT_DETAILS)
            details[0][key] = value
            with self.assertRaises(RuntimeError):
                enrich_master_concepts(json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8')), details=details)
