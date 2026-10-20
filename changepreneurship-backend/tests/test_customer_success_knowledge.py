"""Customer-care knowledge is private, exact-index scoped and non-executing."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from src.data.customer_success_concept_details import CUSTOMER_SUCCESS_CONCEPT_DETAILS, CUSTOMER_SUCCESS_SOURCES
from src.data.financial_concept_details import enrich_master_concepts
from src.data.venture_knowledge_catalog import APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE, MBA_MASTER_CONCEPTS, VentureKnowledgeCatalog


class CustomerSuccessKnowledgeTests(unittest.TestCase):
    def originals(self):
        return json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8'))

    def test_original_identity_and_exact_coverage(self):
        identity = lambda row: tuple(row[key] for key in ('id', 'concept', 'discipline', 'subdiscipline'))
        self.assertEqual(list(map(identity, self.originals())), list(map(identity, MBA_MASTER_CONCEPTS)))
        self.assertTrue(all(row['definition'] is None for row in self.originals()))
        self.assertEqual({row['concept'] for row in CUSTOMER_SUCCESS_CONCEPT_DETAILS}, {'Customer onboarding', 'Customer success', 'Customer support'})
        expected = {'sales_revenue_operations_and_customer_success__' + name for name in ('customer_onboarding', 'customer_success', 'customer_support')}
        rows = [row for row in MBA_MASTER_CONCEPTS if row['id'] in expected]
        self.assertEqual({row['id'] for row in rows}, expected)
        for row in rows:
            self.assertEqual(row['knowledge_status'], 'source_checked')
            self.assertEqual(row['components'], ['customer_success'])
            self.assertIsNone(row['formula'])
            self.assertEqual(row['formula_status'], 'not_applicable')

    def test_source_and_authored_application_limits(self):
        self.assertEqual({source['url'] for source in CUSTOMER_SUCCESS_SOURCES.values()}, {
            'https://www.salesforce.com/small-business/what-is-customer-success/',
        })
        for source in CUSTOMER_SUCCESS_SOURCES.values():
            self.assertEqual(source['checked_on'], '2026-09-20')
        for row in CUSTOMER_SUCCESS_CONCEPT_DETAILS:
            self.assertIn('not', row['formula_scope'])
            self.assertTrue(all(row[key].strip() for key in ('definition', 'diagnostic_question', 'example')))
            self.assertEqual(DOCUMENTED_KNOWLEDGE[row['knowledge_id']]['source_index_ids'], row['index_ids'])

    def test_binding_is_explicit_component_scoped_and_detached(self):
        identities = {row['knowledge_id'] for row in CUSTOMER_SUCCESS_CONCEPT_DETAILS}
        self.assertEqual(set(APPLICATION_SCOPES['customer_success']), identities)
        self.assertEqual(VentureKnowledgeCatalog.bind_evaluation('customer_success', {'applied_concepts': []})['applied_knowledge'], [])
        for identity in identities:
            binding = VentureKnowledgeCatalog.bind_evaluation('customer_success', {'applied_concepts': [identity]})['applied_knowledge'][0]
            self.assertTrue(binding['application_scope'])
            binding['source_references'][0]['url'] = 'changed'
            self.assertTrue(DOCUMENTED_KNOWLEDGE[identity]['source_references'][0]['url'].startswith('https://'))
            with self.assertRaises(RuntimeError):
                VentureKnowledgeCatalog.bind_evaluation('sales_operations', {'applied_concepts': [identity]})

    def test_invalid_provenance_is_rejected_and_context_is_not_application(self):
        context = VentureKnowledgeCatalog.context_for('customer_success', 'access', {})
        self.assertNotIn('applied_knowledge', context)
        self.assertTrue({row['knowledge_id'] for row in CUSTOMER_SUCCESS_CONCEPT_DETAILS} <= {row['knowledge_id'] for row in context['documented_concepts']})
        for key, value in [('concept', 'Automatic customer service'), ('source_ids', ['unread_rules']),
                           ('index_ids', ['sales_revenue_operations_and_customer_success__customer_health_score'])]:
            details = deepcopy(CUSTOMER_SUCCESS_CONCEPT_DETAILS)
            details[0][key] = value
            with self.assertRaises(RuntimeError):
                enrich_master_concepts(self.originals(), details=details)

    def test_other_adoption_retention_and_scores_remain_unimplemented(self):
        ids = {'sales_revenue_operations_and_customer_success__customer_adoption',
               'sales_revenue_operations_and_customer_success__customer_health_score',
               'sales_revenue_operations_and_customer_success__retention',
               'sales_revenue_operations_and_customer_success__service_recovery'}
        rows = [row for row in MBA_MASTER_CONCEPTS if row['id'] in ids]
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(row['knowledge_status'] == 'index_only' and row['definition'] is None for row in rows))
