"""Behavioral decision research is precise, internal and non-diagnostic."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

from src.data.behavioral_economics_concept_details import (
    BEHAVIORAL_ECONOMICS_CONCEPT_DETAILS,
    BEHAVIORAL_ECONOMICS_SOURCES,
)
from src.data.financial_concept_details import enrich_master_concepts
from src.data.game_theory_concept_details import GAME_THEORY_CONCEPT_DETAILS
from src.data.venture_knowledge_catalog import (
    DOCUMENTED_KNOWLEDGE,
    MBA_MASTER_CONCEPTS,
    VentureKnowledgeCatalog,
)


FAMILY = 'Game theory and behavioural economics'
EXPECTED_IDS = {
    'game_theory_and_behavioural_economics__bounded_rationality',
    'game_theory_and_behavioural_economics__behavioural_economics',
    'game_theory_and_behavioural_economics__prospect_theory',
    'game_theory_and_behavioural_economics__reference_dependence',
    'game_theory_and_behavioural_economics__loss_aversion',
    'game_theory_and_behavioural_economics__framing_effect',
    'game_theory_and_behavioural_economics__anchoring',
    'game_theory_and_behavioural_economics__availability_heuristic',
    'game_theory_and_behavioural_economics__representativeness_heuristic',
    'game_theory_and_behavioural_economics__status_quo_bias',
    'game_theory_and_behavioural_economics__endowment_effect',
}


class BehavioralEconomicsKnowledgeTests(unittest.TestCase):
    def test_eleven_concepts_bind_only_to_exact_original_family_rows(self):
        original = json.loads(
            (Path(__file__).parents[1] / 'src/data/mba_master_concepts.json')
            .read_text(encoding='utf-8')
        )
        identity = lambda row: tuple(
            row[key] for key in ('id', 'concept', 'discipline', 'subdiscipline')
        )
        self.assertEqual(list(map(identity, original)), list(map(identity, MBA_MASTER_CONCEPTS)))
        family = [row for row in MBA_MASTER_CONCEPTS if row['discipline'] == FAMILY]
        checked = [row for row in family if row['knowledge_status'] == 'source_checked']
        expected = EXPECTED_IDS | {
            row['index_ids'][0] for row in GAME_THEORY_CONCEPT_DETAILS
        }
        self.assertEqual(len(family), 54)
        self.assertTrue(EXPECTED_IDS.issubset({row['id'] for row in family}))
        self.assertEqual({row['id'] for row in checked}, expected)
        self.assertEqual(len(BEHAVIORAL_ECONOMICS_CONCEPT_DETAILS), 11)
        self.assertEqual(len(checked), 21)
        self.assertTrue(all(row['formula'] is None for row in checked))
        self.assertTrue(all(row['formula_status'] == 'not_applicable' for row in checked))
        self.assertTrue(all(row['source_references'] for row in checked))

    def test_sources_and_internal_scope_are_explicit(self):
        self.assertEqual(len(BEHAVIORAL_ECONOMICS_SOURCES), 7)
        for source in BEHAVIORAL_ECONOMICS_SOURCES.values():
            self.assertEqual(source['checked_on'], '2026-10-15')
            self.assertTrue(source['url'].startswith('https://'))
            self.assertTrue(source['access_scope'])
        for entry in BEHAVIORAL_ECONOMICS_CONCEPT_DETAILS:
            self.assertTrue(entry['index_ids'])
            self.assertTrue(entry['components'])
            self.assertTrue(entry['source_ids'])
            self.assertIn('not diagnoses', entry['formula_scope'])
            self.assertIn('No scoring, profiling', entry['formula_scope'])
            self.assertIsNone(entry['formula'])

    def test_relevant_context_is_internal_and_does_not_publish_a_framework_curriculum(self):
        by_component = {}
        for entry in BEHAVIORAL_ECONOMICS_CONCEPT_DETAILS:
            for component in entry['components']:
                by_component.setdefault(component, set()).add(entry['knowledge_id'])

        for component, expected_ids in by_component.items():
            context = VentureKnowledgeCatalog.context_for(component, 'strategy', {})
            visible_ids = {
                item['knowledge_id'] for item in context['documented_concepts']
            }
            self.assertTrue(expected_ids.issubset(visible_ids))
            self.assertNotIn('framework_stack', context)
            self.assertNotIn('applied_knowledge', context)

        all_behavioral_ids = {item['knowledge_id'] for item in BEHAVIORAL_ECONOMICS_CONCEPT_DETAILS}
        public_context = VentureKnowledgeCatalog.context_for('venture_identity', 'strategy', {})
        self.assertFalse(all_behavioral_ids & {
            item['knowledge_id'] for item in public_context['documented_concepts']
        })
        self.assertEqual(len(DOCUMENTED_KNOWLEDGE), 230)
        coverage = VentureKnowledgeCatalog.documented_coverage()
        self.assertEqual(coverage['documented_unique_concepts'], 230)
        self.assertEqual(coverage['documented_rows'], 250)

    def test_unknown_source_or_forged_catalog_scope_is_rejected(self):
        originals = json.loads(
            (Path(__file__).parents[1] / 'src/data/mba_master_concepts.json')
            .read_text(encoding='utf-8')
        )
        bad_source = deepcopy(
            GAME_THEORY_CONCEPT_DETAILS + BEHAVIORAL_ECONOMICS_CONCEPT_DETAILS
        )
        bad_source[-1]['source_ids'] = ['unreviewed_behavioral_source']
        with self.assertRaises(RuntimeError):
            enrich_master_concepts(originals, details=bad_source)

        bad_scope = deepcopy(
            GAME_THEORY_CONCEPT_DETAILS + BEHAVIORAL_ECONOMICS_CONCEPT_DETAILS
        )
        bad_scope[-1]['index_ids'] = ['not_a_source_index_row']
        with self.assertRaises(RuntimeError):
            enrich_master_concepts(originals, details=bad_scope)


if __name__ == '__main__':
    unittest.main()
