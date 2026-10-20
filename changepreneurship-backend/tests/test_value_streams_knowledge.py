"""Process knowledge keeps exact provenance and is not workflow authority."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from src.data.value_streams_concept_details import VALUE_STREAMS_CONCEPT_DETAILS, VALUE_STREAMS_SOURCES
from src.data.financial_concept_details import enrich_master_concepts
from src.data.venture_knowledge_catalog import APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE, MBA_MASTER_CONCEPTS, VentureKnowledgeCatalog


class ValueStreamsKnowledgeTests(unittest.TestCase):
    def originals(self):
        return json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8'))

    def test_exact_raw_identities_and_coverage_are_preserved(self):
        identity = lambda row: tuple(row[key] for key in ('id', 'concept', 'discipline', 'subdiscipline'))
        self.assertEqual(list(map(identity, self.originals())), list(map(identity, MBA_MASTER_CONCEPTS)))
        self.assertTrue(all(row['definition'] is None for row in self.originals()))
        expected = {
            'operations_management_and_quality__process_mapping',
            'operations_management_and_quality__sipoc',
            'project_programme_and_process_management__process_owner',
        }
        self.assertEqual({identity for entry in VALUE_STREAMS_CONCEPT_DETAILS for identity in entry['index_ids']}, expected)
        rows = [row for row in MBA_MASTER_CONCEPTS if row['id'] in expected]
        self.assertEqual(len(rows), 3)
        for row in rows:
            self.assertEqual(row['knowledge_status'], 'source_checked')
            self.assertEqual(row['components'], ['value_streams'])
            self.assertIsNone(row['formula'])
            self.assertEqual(row['formula_status'], 'not_applicable')

    def test_source_limits_and_original_application_are_explicit(self):
        self.assertEqual(len(VALUE_STREAMS_SOURCES), 3)
        source = VALUE_STREAMS_SOURCES['process_sipoc_abstract']
        self.assertEqual(source['access_scope'], 'public_abstract_only')
        self.assertIn('public abstract', source['title'])
        self.assertEqual(source['url'], 'https://asq.org/quality-resources/articles/sipoc-job-aid?id=232019f796fc447dad7cdb2cf242f48a')
        for source in VALUE_STREAMS_SOURCES.values():
            self.assertEqual(source['checked_on'], '2026-09-20')
        for row in VALUE_STREAMS_CONCEPT_DETAILS:
            self.assertTrue(all(row[key].strip() for key in ('definition', 'diagnostic_question', 'example')))
            self.assertIn('not', row['formula_scope'])
            self.assertEqual(DOCUMENTED_KNOWLEDGE[row['knowledge_id']]['source_index_ids'], row['index_ids'])

    def test_application_requires_explicit_component_scoped_binding(self):
        identities = {row['knowledge_id'] for row in VALUE_STREAMS_CONCEPT_DETAILS}
        self.assertEqual(set(APPLICATION_SCOPES['value_streams']), identities)
        self.assertEqual(VentureKnowledgeCatalog.bind_evaluation('value_streams', {'applied_concepts': []})['applied_knowledge'], [])
        for identity in identities:
            bound = VentureKnowledgeCatalog.bind_evaluation('value_streams', {'applied_concepts': [identity]})['applied_knowledge'][0]
            self.assertTrue(bound['application_scope'])
            bound['source_references'][0]['url'] = 'mutated'
            self.assertTrue(DOCUMENTED_KNOWLEDGE[identity]['source_references'][0]['url'].startswith('https://'))
            for component in ('operations_delivery', 'quality_management', 'customer_success'):
                with self.subTest(identity=identity, component=component), self.assertRaises(RuntimeError):
                    VentureKnowledgeCatalog.bind_evaluation(component, {'applied_concepts': [identity]})

    def test_context_is_not_application_and_invalid_sources_are_rejected(self):
        context = VentureKnowledgeCatalog.context_for('value_streams', 'operations', {})
        self.assertNotIn('applied_knowledge', context)
        self.assertTrue({row['knowledge_id'] for row in VALUE_STREAMS_CONCEPT_DETAILS} <= {row['knowledge_id'] for row in context['documented_concepts']})
        for key, value in [('concept', 'Executable process map'), ('source_ids', ['unread_method']),
                           ('index_ids', ['operations_management_and_quality__flowchart'])]:
            entries = deepcopy(VALUE_STREAMS_CONCEPT_DETAILS)
            entries[0][key] = value
            with self.assertRaises(RuntimeError):
                enrich_master_concepts(self.originals(), details=entries)

    def test_automation_and_broader_methods_are_not_implemented_by_association(self):
        expected = {'project_programme_and_process_management__' + suffix for suffix in (
            'business_process_management', 'process_automation', 'process_redesign',
            'business_process_reengineering', 'process_mining')}
        rows = [row for row in MBA_MASTER_CONCEPTS if row['id'] in expected]
        self.assertEqual({row['id'] for row in rows}, expected)
        self.assertTrue(all(row['knowledge_status'] == 'index_only' and row['definition'] is None for row in rows))
