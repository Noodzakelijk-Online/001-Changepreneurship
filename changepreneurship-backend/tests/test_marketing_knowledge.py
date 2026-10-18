"""Source-checked marketing lenses stay private, bounded and explicitly applied."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from src.data.marketing_concept_details import MARKETING_CONCEPT_DETAILS, MARKETING_SOURCES
from src.data.financial_concept_details import enrich_master_concepts
from src.data.venture_knowledge_catalog import APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE, MBA_MASTER_CONCEPTS, VentureKnowledgeCatalog


class MarketingKnowledgeTests(unittest.TestCase):
    def test_original_identity_and_exact_coverage(self):
        original = json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8'))
        identity = lambda row: tuple(row[key] for key in ('id', 'concept', 'discipline', 'subdiscipline'))
        self.assertEqual(list(map(identity, original)), list(map(identity, MBA_MASTER_CONCEPTS)))
        self.assertTrue(all(row['definition'] is None for row in original))
        names = {row['concept'] for row in MARKETING_CONCEPT_DETAILS}
        self.assertEqual(names, {'Targeting', 'Attribution'})
        rows = [row for row in MBA_MASTER_CONCEPTS if row['id'] in {'marketing__targeting', 'marketing__attribution'}]
        self.assertEqual({row['id'] for row in rows}, {'marketing__targeting', 'marketing__attribution'})
        for row in rows:
            self.assertEqual(row['knowledge_status'], 'source_checked')
            self.assertEqual(row['components'], ['marketing_demand'])
            self.assertIsNone(row['formula'])
            self.assertEqual(row['formula_status'], 'not_applicable')

    def test_read_publisher_source_and_authored_application_limits(self):
        self.assertEqual({source['url'] for source in MARKETING_SOURCES.values()}, {
            'https://www.monash.edu/business/marketing/marketing-dictionary/t/targeting-strategy',
            'https://support.google.com/analytics/answer/10596866',
        })
        for source in MARKETING_SOURCES.values():
            self.assertEqual(source['checked_on'], '2026-09-20')
        for row in MARKETING_CONCEPT_DETAILS:
            self.assertIn('not', row['formula_scope'])
            self.assertTrue(all(row[key].strip() for key in ('definition', 'diagnostic_question', 'example')))
            self.assertEqual(len(DOCUMENTED_KNOWLEDGE[row['knowledge_id']]['source_index_ids']), 1)

    def test_binding_is_explicit_component_scoped_and_detached(self):
        identities = {row['knowledge_id'] for row in MARKETING_CONCEPT_DETAILS}
        self.assertEqual(set(APPLICATION_SCOPES['marketing_demand']), identities)
        self.assertEqual(VentureKnowledgeCatalog.bind_evaluation('marketing_demand', {'applied_concepts': []})['applied_knowledge'], [])
        for identity in identities:
            row = VentureKnowledgeCatalog.bind_evaluation('marketing_demand', {'applied_concepts': [identity]})['applied_knowledge'][0]
            self.assertTrue(row['application_scope'])
            row['source_references'][0]['url'] = 'changed'
            self.assertTrue(DOCUMENTED_KNOWLEDGE[identity]['source_references'][0]['url'].startswith('https://'))
            with self.assertRaises(RuntimeError):
                VentureKnowledgeCatalog.bind_evaluation('economic_model', {'applied_concepts': [identity]})

    def test_context_is_not_execution_and_invalid_provenance_is_rejected(self):
        context = VentureKnowledgeCatalog.context_for('marketing_demand', 'access', {})
        self.assertNotIn('applied_knowledge', context)
        self.assertTrue({'targeting', 'marketing_attribution'} <= {row['knowledge_id'] for row in context['documented_concepts']})
        for key, value in [('concept', 'Unindexed automatic campaign'), ('source_ids', ['unread_permission_rules'])]:
            details = deepcopy(MARKETING_CONCEPT_DETAILS)
            details[0][key] = value
            with self.assertRaises(RuntimeError):
                enrich_master_concepts(json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8')), details=details)


    def test_attribution_homonyms_stay_unenriched_and_unbound(self):
        other = [row for row in MBA_MASTER_CONCEPTS if row['concept'] == 'Attribution' and row['id'] != 'marketing__attribution']
        self.assertEqual(len(other), 2)
        self.assertTrue(all(row['knowledge_status'] == 'index_only' and row['definition'] is None for row in other))
        self.assertEqual(DOCUMENTED_KNOWLEDGE['marketing_attribution']['source_index_ids'], ['marketing__attribution'])
        self.assertEqual(DOCUMENTED_KNOWLEDGE['marketing_attribution']['disciplines'], ['Marketing'])
