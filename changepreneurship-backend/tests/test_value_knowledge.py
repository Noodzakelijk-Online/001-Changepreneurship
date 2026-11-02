"""The private value knowledge overlay is scoped reference content, not fit proof."""
import json
from copy import deepcopy
from pathlib import Path
import unittest

from src.data.financial_concept_details import enrich_master_concepts
from src.data.value_concept_details import VALUE_CONCEPT_DETAILS, VALUE_SOURCES
from src.data.venture_knowledge_catalog import (
    APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE, MBA_MASTER_CONCEPTS, VentureKnowledgeCatalog,
)


class ValueKnowledgeTests(unittest.TestCase):
    def test_exact_original_index_names_and_identity_survive_overlay(self):
        original = json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8'))
        fields = ('id', 'concept', 'discipline', 'subdiscipline')
        self.assertEqual([[row[key] for key in fields] for row in original],
                         [[row[key] for key in fields] for row in MBA_MASTER_CONCEPTS])
        self.assertTrue(all(row['definition'] is None for row in original))
        names = {entry['concept'] for entry in VALUE_CONCEPT_DETAILS}
        self.assertEqual(len(names), 6)
        rows = [row for row in MBA_MASTER_CONCEPTS if row['concept'] in names]
        self.assertEqual(len(rows), 7)
        for row in rows:
            self.assertEqual(row['knowledge_status'], 'source_checked')
            self.assertEqual(row['formula_status'], 'not_applicable')
            self.assertIsNone(row['formula'])
            self.assertTrue(all(row[key].strip() for key in ('definition', 'formula_scope', 'diagnostic_question', 'example')))
            self.assertTrue(all(source['checked_on'] == '2026-09-20' for source in row['source_references']))

    def test_sources_and_non_validation_boundaries_remain_explicit(self):
        for source in VALUE_SOURCES.values():
            self.assertTrue(source['url'].startswith('https://'))
            self.assertTrue(source['title'])
            self.assertEqual(source['checked_on'], '2026-09-20')
        for entry in VALUE_CONCEPT_DETAILS:
            self.assertIn('not', entry['formula_scope'])
            self.assertEqual(entry['components'], ['value_proposition'])
        self.assertIn('planned test is not an observation', DOCUMENTED_KNOWLEDGE['assumption_testing']['formula_scope'])

    def test_only_explicitly_applied_scoped_concepts_are_bound(self):
        identities = {row['knowledge_id'] for row in VALUE_CONCEPT_DETAILS}
        self.assertEqual(identities, set(APPLICATION_SCOPES['value_proposition']))
        for identity in identities:
            result = VentureKnowledgeCatalog.bind_evaluation('value_proposition', {'applied_concepts': [identity]})
            self.assertEqual(len(result['applied_knowledge']), 1)
            entry = result['applied_knowledge'][0]
            self.assertEqual(entry['knowledge_id'], identity)
            self.assertEqual(entry['content_version'], 1)
            self.assertTrue(entry['application_scope'])
            entry['source_references'][0]['url'] = 'mutated-local-result'
            self.assertTrue(DOCUMENTED_KNOWLEDGE[identity]['source_references'][0]['url'].startswith('https://'))
        with self.assertRaises(RuntimeError):
            VentureKnowledgeCatalog.bind_evaluation('finance_capital', {'applied_concepts': ['positioning']})
        empty = VentureKnowledgeCatalog.bind_evaluation('value_proposition', {'applied_concepts': []})
        self.assertEqual(empty['applied_knowledge'], [])

    def test_context_selection_is_not_execution_or_new_index_content(self):
        context = VentureKnowledgeCatalog.context_for('value_proposition', 'value', {})
        self.assertNotIn('applied_knowledge', context)
        selected = {entry['knowledge_id'] for entry in context['documented_concepts']}
        self.assertIn('value_proposition_canvas', selected)
        self.assertEqual(len(DOCUMENTED_KNOWLEDGE['value_proposition']['source_index_ids']), 2)
        for field, replacement in [('concept', 'Invented value proposition test'), ('source_ids', ['unread_source'])]:
            entries = deepcopy(VALUE_CONCEPT_DETAILS)
            entries[0][field] = replacement
            with self.assertRaises(RuntimeError):
                enrich_master_concepts(json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8')), details=entries)


if __name__ == '__main__':
    unittest.main()
