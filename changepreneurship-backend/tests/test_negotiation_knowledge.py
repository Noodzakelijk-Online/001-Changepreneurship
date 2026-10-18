"""Negotiation knowledge stays source-scoped and internal to venture decisions."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

from src.data.financial_concept_details import enrich_master_concepts
from src.data.negotiation_concept_details import (
    NEGOTIATION_CONCEPT_DETAILS,
    NEGOTIATION_SOURCES,
)
from src.data.venture_knowledge_catalog import MBA_MASTER_CONCEPTS, VentureKnowledgeCatalog


class NegotiationKnowledgeTests(unittest.TestCase):
    def test_source_index_identity_is_preserved_and_selected_rows_are_checked(self):
        originals = json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8'))
        identity = lambda row: tuple(row[key] for key in ('id', 'concept', 'discipline', 'subdiscipline'))
        self.assertEqual(list(map(identity, originals)), list(map(identity, MBA_MASTER_CONCEPTS)))

        expected = {
            'Position', 'Interest', 'BATNA', 'Reservation value', 'Aspiration point',
            'ZOPA', 'Objective criterion', 'Contingent agreement', 'Integrative negotiation',
        }
        self.assertEqual({entry['concept'] for entry in NEGOTIATION_CONCEPT_DETAILS}, expected)
        rows = [row for row in MBA_MASTER_CONCEPTS if row['discipline'] == 'Negotiation, influence and communication']
        self.assertEqual(len(rows), 72)
        for row in rows:
            self.assertEqual(row['knowledge_status'], 'source_checked' if row['concept'] in expected else 'index_only')
        documented = [row for row in MBA_MASTER_CONCEPTS
                      if row['discipline'] == 'Negotiation, influence and communication'
                      and row['knowledge_status'] == 'source_checked']
        self.assertEqual(len(documented), 9)

    def test_each_concept_has_current_source_and_non_advisory_scope(self):
        for source in NEGOTIATION_SOURCES.values():
            self.assertTrue(source['url'].startswith('https://'))
            self.assertEqual(source['checked_on'], '2026-10-14')
        for entry in NEGOTIATION_CONCEPT_DETAILS:
            self.assertIsNone(entry['formula'])
            self.assertEqual(entry['formula_status'], 'not_applicable')
            self.assertIn('No negotiation score', entry['formula_scope'])
            self.assertTrue(entry['index_ids'])
            self.assertTrue(entry['components'])

    def test_concepts_route_only_to_declared_internal_component_context(self):
        concept_components = {
            entry['knowledge_id']: set(entry['components'])
            for entry in NEGOTIATION_CONCEPT_DETAILS
        }
        for component_id in sorted(set().union(*concept_components.values())):
            context = VentureKnowledgeCatalog.context_for(component_id, 'governance', {})
            visible_ids = {entry['knowledge_id'] for entry in context['documented_concepts']}
            expected_ids = {identity for identity, components in concept_components.items()
                            if component_id in components}
            self.assertTrue(expected_ids)
            self.assertTrue(expected_ids.issubset(visible_ids))
            self.assertNotIn('applied_knowledge', context)

    def test_invalid_source_or_unknown_index_scope_is_rejected(self):
        originals = json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8'))
        bad_source = deepcopy(NEGOTIATION_CONCEPT_DETAILS)
        bad_source[0]['source_ids'] = ['unreviewed_negotiation_source']
        with self.assertRaises(RuntimeError):
            enrich_master_concepts(originals, details=bad_source)

        bad_scope = deepcopy(NEGOTIATION_CONCEPT_DETAILS)
        bad_scope[0]['index_ids'] = ['not_a_source_index_row']
        with self.assertRaises(RuntimeError):
            enrich_master_concepts(originals, details=bad_scope)


if __name__ == '__main__':
    unittest.main()
