"""Game-theory reference context is source-scoped and remains internal."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

from src.data.financial_concept_details import enrich_master_concepts
from src.data.game_theory_concept_details import (
    GAME_THEORY_CONCEPT_DETAILS,
    GAME_THEORY_SOURCES,
)
from src.data.venture_knowledge_catalog import (
    DOCUMENTED_KNOWLEDGE,
    MBA_MASTER_CONCEPTS,
    VentureKnowledgeCatalog,
)


FAMILY = 'Game theory and behavioural economics'
EXPECTED_IDS = {
    'game_theory_and_behavioural_economics__game_theory',
    'game_theory_and_behavioural_economics__player',
    'game_theory_and_behavioural_economics__strategy',
    'game_theory_and_behavioural_economics__payoff',
    'game_theory_and_behavioural_economics__dominant_strategy',
    'game_theory_and_behavioural_economics__dominated_strategy',
    'game_theory_and_behavioural_economics__best_response',
    'game_theory_and_behavioural_economics__nash_equilibrium',
    'game_theory_and_behavioural_economics__prisoner_s_dilemma',
    'game_theory_and_behavioural_economics__coordination_game',
}


class GameTheoryKnowledgeTests(unittest.TestCase):
    def test_ten_concepts_bind_to_exact_original_family_rows(self):
        original = json.loads(
            (Path(__file__).parents[1] / 'src/data/mba_master_concepts.json')
            .read_text(encoding='utf-8')
        )
        identity = lambda row: tuple(
            row[key] for key in ('id', 'concept', 'discipline', 'subdiscipline')
        )
        self.assertEqual(list(map(identity, original)), list(map(identity, MBA_MASTER_CONCEPTS)))

        family = [row for row in MBA_MASTER_CONCEPTS if row['discipline'] == FAMILY]
        self.assertEqual(len(family), 54)
        checked = [row for row in family if row['knowledge_status'] == 'source_checked']
        checked_ids = {row['id'] for row in checked}
        self.assertTrue(EXPECTED_IDS.issubset(checked_ids))
        self.assertEqual(len(checked_ids), 21)
        self.assertTrue(all(row['formula'] is None for row in checked))
        self.assertTrue(all(row['formula_status'] == 'not_applicable' for row in checked))
        self.assertTrue(all(row['source_references'] for row in checked))

    def test_each_mapping_is_source_backed_and_non_advisory(self):
        self.assertEqual(len(GAME_THEORY_CONCEPT_DETAILS), 10)
        self.assertEqual(len(GAME_THEORY_SOURCES), 3)
        for source in GAME_THEORY_SOURCES.values():
            self.assertEqual(source['checked_on'], '2026-10-15')
            self.assertTrue(source['url'].startswith('https://'))
            self.assertTrue(source['access_scope'])
        for entry in GAME_THEORY_CONCEPT_DETAILS:
            self.assertTrue(entry['index_ids'])
            self.assertTrue(entry['components'])
            self.assertIn('Do not infer another party', entry['formula_scope'])
            self.assertIn('No scoring', entry['formula_scope'])
            self.assertIsNone(entry['formula'])

    def test_context_routes_only_to_declared_components_without_founder_curriculum(self):
        expected_by_component = {}
        for entry in GAME_THEORY_CONCEPT_DETAILS:
            for component_id in entry['components']:
                expected_by_component.setdefault(component_id, set()).add(entry['knowledge_id'])

        for component_id, expected_ids in expected_by_component.items():
            context = VentureKnowledgeCatalog.context_for(component_id, 'strategy', {})
            visible_ids = {
                entry['knowledge_id'] for entry in context['documented_concepts']
            }
            self.assertTrue(expected_ids.issubset(visible_ids))
            self.assertNotIn('framework_stack', context)
            self.assertNotIn('applied_knowledge', context)

        public_catalog = VentureKnowledgeCatalog.context_for('customer_system', 'market', {})
        game_theory_ids = {entry['knowledge_id'] for entry in GAME_THEORY_CONCEPT_DETAILS}
        self.assertFalse(game_theory_ids & {
            entry['knowledge_id'] for entry in public_catalog['documented_concepts']
        })

    def test_source_or_index_scope_cannot_be_forged(self):
        originals = json.loads(
            (Path(__file__).parents[1] / 'src/data/mba_master_concepts.json')
            .read_text(encoding='utf-8')
        )
        bad_source = deepcopy(GAME_THEORY_CONCEPT_DETAILS)
        bad_source[0]['source_ids'] = ['unreviewed_game_theory_source']
        with self.assertRaises(RuntimeError):
            enrich_master_concepts(originals, details=bad_source)

        bad_scope = deepcopy(GAME_THEORY_CONCEPT_DETAILS)
        bad_scope[0]['index_ids'] = ['not_a_source_index_row']
        with self.assertRaises(RuntimeError):
            enrich_master_concepts(originals, details=bad_scope)

        self.assertEqual(len(DOCUMENTED_KNOWLEDGE), 230)
        coverage = VentureKnowledgeCatalog.documented_coverage()
        self.assertEqual(coverage['documented_unique_concepts'], 230)
        self.assertEqual(coverage['documented_rows'], 250)


if __name__ == '__main__':
    unittest.main()
