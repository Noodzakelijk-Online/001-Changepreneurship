"""Private, source-checked discovery content is not venture validation."""
import json
import unittest
from copy import deepcopy
from pathlib import Path

from src.data.discovery_concept_details import DISCOVERY_CONCEPT_DETAILS, DISCOVERY_SOURCES
from src.data.financial_concept_details import enrich_master_concepts
from src.data.venture_knowledge_catalog import (
    APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE, MBA_MASTER_CONCEPTS, VentureKnowledgeCatalog,
)


class DiscoveryKnowledgeTests(unittest.TestCase):
    def test_individual_content_preserves_original_source_identities_and_unknowns(self):
        original = json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8'))
        fields = ('id', 'concept', 'discipline', 'subdiscipline')
        self.assertEqual([[row[key] for key in fields] for row in original],
                         [[row[key] for key in fields] for row in MBA_MASTER_CONCEPTS])
        names = {row['concept'] for row in DISCOVERY_CONCEPT_DETAILS}
        self.assertEqual(len(names), 8)
        documented = [row for row in MBA_MASTER_CONCEPTS if row['concept'] in names]
        self.assertEqual(len(documented), 10)
        for row in documented:
            self.assertEqual(row['knowledge_status'], 'source_checked')
            self.assertIsNone(row['formula'])
            self.assertEqual(row['formula_status'], 'not_applicable')
            for key in ('definition', 'diagnostic_question', 'example', 'formula_scope'):
                self.assertTrue(row[key].strip(), (row['concept'], key))
            self.assertTrue(all(source['checked_on'] == '2026-09-20' for source in row['source_references']))
        self.assertTrue(all(row['definition'] is None for row in original))

    def test_sources_are_named_primary_references_and_not_a_venture_evidence_claim(self):
        for source in DISCOVERY_SOURCES.values():
            self.assertEqual(source['checked_on'], '2026-09-20')
            self.assertTrue(source['url'].startswith('https://'))
            self.assertTrue(source['title'])
        self.assertIn('not', DOCUMENTED_KNOWLEDGE['problem_validation']['formula_scope'])
        self.assertIn('hypotheses', DOCUMENTED_KNOWLEDGE['root_cause_analysis']['formula_scope'])
        self.assertIn('declared', DOCUMENTED_KNOWLEDGE['buying_centre']['formula_scope'])

    def test_bindings_are_component_scoped_versioned_and_detached(self):
        expected = {
            'problem_opportunity': {'problem_statement', 'root_cause_analysis', 'problem_validation'},
            'customer_system': {'customer_discovery', 'buying_centre', 'jobs_to_be_done', 'customer_pain_point', 'customer_gain'},
        }
        for component, identities in expected.items():
            self.assertEqual(set(APPLICATION_SCOPES[component]), identities)
            bound = VentureKnowledgeCatalog.bind_evaluation(component, {'applied_concepts': sorted(identities)})
            self.assertEqual({row['knowledge_id'] for row in bound['applied_knowledge']}, identities)
            for entry in bound['applied_knowledge']:
                self.assertEqual(entry['content_version'], 1)
                self.assertTrue(entry['source_references'])
                self.assertTrue(entry['application_scope'])
                self.assertIn(component, entry['components'])
            first = bound['applied_knowledge'][0]
            original_url = DOCUMENTED_KNOWLEDGE[first['knowledge_id']]['source_references'][0]['url']
            first['source_references'][0]['url'] = 'changed'
            self.assertEqual(DOCUMENTED_KNOWLEDGE[first['knowledge_id']]['source_references'][0]['url'], original_url)
        with self.assertRaises(RuntimeError):
            VentureKnowledgeCatalog.bind_evaluation('economic_model', {'applied_concepts': ['buying_centre']})

    def test_duplicate_discipline_rows_are_preserved_and_unapplied_context_is_not_execution(self):
        for identity in ('root_cause_analysis', 'jobs_to_be_done'):
            self.assertEqual(len(DOCUMENTED_KNOWLEDGE[identity]['source_index_ids']), 2)
        context = VentureKnowledgeCatalog.context_for('customer_system', 'foundation', {})
        self.assertNotIn('applied_knowledge', context)
        self.assertIn('buying_centre', {row['knowledge_id'] for row in context['documented_concepts']})

    def test_overlay_rejects_missing_sources_or_made_up_index_names(self):
        for field, value in [('concept', 'Invented discovery concept'), ('source_ids', ['missing_source'])]:
            entries = deepcopy(DISCOVERY_CONCEPT_DETAILS)
            entries[0][field] = value
            with self.assertRaises(RuntimeError):
                enrich_master_concepts(json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8')), details=entries)


if __name__ == '__main__':
    unittest.main()
