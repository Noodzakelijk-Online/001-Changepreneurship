"""Ethics and impact knowledge stays source-bound and private to the Brain."""
import json
from pathlib import Path
import unittest

from src.data.ethics_impact_concept_details import (
    ETHICS_IMPACT_CONCEPT_DETAILS, ETHICS_IMPACT_SOURCES,
)
from src.data.venture_knowledge_catalog import MBA_MASTER_CONCEPTS, VentureKnowledgeCatalog


FAMILY = 'Ethics, corporate responsibility and sustainability'


class EthicsImpactKnowledgeTests(unittest.TestCase):
    def test_ethics_and_footprint_concepts_are_bound_to_exact_original_family_rows(self):
        original = json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8'))
        identity = lambda row: (row['id'], row['concept'], row['discipline'], row['subdiscipline'])
        self.assertEqual(list(map(identity, original)), list(map(identity, MBA_MASTER_CONCEPTS)))
        expected = {
            'Corporate social responsibility', 'Human rights', 'Stakeholder theory',
            'Responsible sourcing', 'Sustainable supply chain', 'Impact measurement',
        }
        footprint_concepts = {
            'Carbon footprint', 'Scope 1 emissions', 'Scope 2 emissions', 'Scope 3 emissions',
        }
        details = {entry['knowledge_id']: entry for entry in ETHICS_IMPACT_CONCEPT_DETAILS}
        checked = [row for row in MBA_MASTER_CONCEPTS if row['discipline'] == FAMILY and row['knowledge_status'] == 'source_checked']
        self.assertEqual({entry['concept'] for entry in details.values()}, expected)
        self.assertEqual({row['concept'] for row in checked}, expected | footprint_concepts)
        self.assertEqual(len(checked), len(expected) + len(footprint_concepts))
        self.assertTrue(all(row['formula'] is None and row['formula_status'] == 'not_applicable' for row in checked))
        self.assertTrue(all(row['source_references'] for row in checked))

    def test_sources_are_scoped_and_content_avoids_certification_claims(self):
        self.assertEqual(len(ETHICS_IMPACT_SOURCES), 4)
        for source in ETHICS_IMPACT_SOURCES.values():
            self.assertTrue(source['url'].startswith('https://'))
            self.assertEqual(source['checked_on'], '2026-10-13')
            self.assertTrue(source['access_scope'])
        details = {entry['knowledge_id']: entry for entry in ETHICS_IMPACT_CONCEPT_DETAILS}
        self.assertIn('does not establish that a venture is covered by a legal duty', details['responsible_business_conduct']['formula_scope'])
        self.assertIn('does not imply complete supplier visibility', details['sustainable_supply_chain_due_diligence']['formula_scope'])
        self.assertIn('not proof of an outcome', details['impact_measurement_review']['formula_scope'])
        self.assertIn('does not decide applicable law', details['business_human_rights']['formula_scope'])

    def test_component_context_is_private_reference_not_framework_assignment_or_execution(self):
        context = VentureKnowledgeCatalog.context_for('ethics_impact_sustainability', 'assurance', {})
        selected = {entry['knowledge_id'] for entry in context['documented_concepts']}
        self.assertTrue({entry['knowledge_id'] for entry in ETHICS_IMPACT_CONCEPT_DETAILS} <= selected)
        self.assertIn('international_global_supply_chain', selected)
        self.assertNotIn('applied_knowledge', context)
        self.assertNotIn('framework_stack', context)
        coverage = VentureKnowledgeCatalog.documented_coverage()
        self.assertEqual(coverage['documented_unique_concepts'], 230)
        self.assertEqual(coverage['documented_rows'], 250)
        self.assertEqual(sum(row['knowledge_status'] == 'index_only' for row in MBA_MASTER_CONCEPTS), 2204)
