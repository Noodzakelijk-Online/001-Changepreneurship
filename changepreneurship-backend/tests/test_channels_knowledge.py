"""Private channel reasoning is source-scoped context, never access permission."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from src.data.channels_concept_details import CHANNELS_CONCEPT_DETAILS, CHANNELS_SOURCES
from src.data.financial_concept_details import enrich_master_concepts
from src.data.venture_knowledge_catalog import APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE, MBA_MASTER_CONCEPTS, VentureKnowledgeCatalog


class ChannelsKnowledgeTests(unittest.TestCase):
    def originals(self):
        return json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8'))

    def test_original_identity_and_exact_coverage(self):
        identity = lambda row: tuple(row[key] for key in ('id', 'concept', 'discipline', 'subdiscipline'))
        self.assertEqual(list(map(identity, self.originals())), list(map(identity, MBA_MASTER_CONCEPTS)))
        self.assertTrue(all(row['definition'] is None for row in self.originals()))
        self.assertEqual({row['concept'] for row in CHANNELS_CONCEPT_DETAILS},
                         {'Distribution channel', 'Direct channel', 'Indirect channel', 'Channel conflict'})
        expected = {'marketing__' + name for name in ('distribution_channel', 'direct_channel', 'indirect_channel', 'channel_conflict')}
        rows = [row for row in MBA_MASTER_CONCEPTS if row['id'] in expected]
        self.assertEqual({row['id'] for row in rows}, expected)
        for row in rows:
            self.assertEqual(row['knowledge_status'], 'source_checked')
            self.assertEqual(row['components'], ['channels_distribution'])
            self.assertIsNone(row['formula'])
            self.assertEqual(row['formula_status'], 'not_applicable')

    def test_publisher_sources_and_authored_limits(self):
        self.assertEqual({source['url'] for source in CHANNELS_SOURCES.values()}, {
            'https://www.monash.edu/business/marketing/marketing-dictionary/m/marketing-channels',
            'https://www.monash.edu/business/marketing/marketing-dictionary/c/channel-conflict',
            'https://openstax.org/books/principles-marketing/pages/17-2-types-of-marketing-channels',
        })
        for source in CHANNELS_SOURCES.values():
            self.assertEqual(source['checked_on'], '2026-09-20')
        for row in CHANNELS_CONCEPT_DETAILS:
            self.assertIn('not', row['formula_scope'])
            self.assertTrue(all(row[key].strip() for key in ('definition', 'diagnostic_question', 'example')))
            self.assertEqual(DOCUMENTED_KNOWLEDGE[row['knowledge_id']]['source_index_ids'], row['index_ids'])

    def test_binding_is_explicit_component_scoped_and_detached(self):
        identities = {row['knowledge_id'] for row in CHANNELS_CONCEPT_DETAILS}
        self.assertEqual(set(APPLICATION_SCOPES['channels_distribution']), identities)
        self.assertEqual(VentureKnowledgeCatalog.bind_evaluation('channels_distribution', {'applied_concepts': []})['applied_knowledge'], [])
        for identity in identities:
            binding = VentureKnowledgeCatalog.bind_evaluation('channels_distribution', {'applied_concepts': [identity]})['applied_knowledge'][0]
            self.assertTrue(binding['application_scope'])
            binding['source_references'][0]['url'] = 'changed'
            self.assertTrue(DOCUMENTED_KNOWLEDGE[identity]['source_references'][0]['url'].startswith('https://'))
            with self.assertRaises(RuntimeError):
                VentureKnowledgeCatalog.bind_evaluation('marketing_demand', {'applied_concepts': [identity]})

    def test_context_is_not_execution_and_invalid_provenance_is_rejected(self):
        context = VentureKnowledgeCatalog.context_for('channels_distribution', 'access', {})
        self.assertNotIn('applied_knowledge', context)
        self.assertTrue({row['knowledge_id'] for row in CHANNELS_CONCEPT_DETAILS} <= {row['knowledge_id'] for row in context['documented_concepts']})
        for key, value in [('concept', 'Automatic distribution approval'), ('source_ids', ['unread_access_rules'])]:
            details = deepcopy(CHANNELS_CONCEPT_DETAILS)
            details[0][key] = value
            with self.assertRaises(RuntimeError):
                enrich_master_concepts(self.originals(), details=details)

    def test_adjacent_distribution_concepts_are_not_silently_implemented(self):
        ids = {'statistics_analytics_and_decision_science__distribution',
               'business_models_and_revenue_models__distribution_model',
               'sales_revenue_operations_and_customer_success__channel_sales'}
        rows = [row for row in MBA_MASTER_CONCEPTS if row['id'] in ids]
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(row['knowledge_status'] == 'index_only' and row['definition'] is None for row in rows))
