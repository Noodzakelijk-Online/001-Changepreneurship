"""A homonym cannot give unrelated disciplines a marketing definition."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from src.data.financial_concept_details import FINANCIAL_CONCEPT_DETAILS, enrich_master_concepts


class KnowledgeIndexScopeTests(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads((Path(__file__).parents[1] / 'src/data/mba_master_concepts.json').read_text(encoding='utf-8'))
        # Synthetic content exercises selection, not a sourced attribution definition.
        self.entry = {**deepcopy(FINANCIAL_CONCEPT_DETAILS[0]), 'knowledge_id': 'test_scope',
                      'concept': 'Attribution', 'index_ids': ['marketing__attribution']}

    def test_selector_enriches_only_the_explicit_original_row(self):
        result = enrich_master_concepts(self.rows, details=[self.entry])
        selected = [row for row in result if row['knowledge_status'] == 'source_checked']
        self.assertEqual([row['id'] for row in selected], ['marketing__attribution'])
        others = [row for row in result if row['concept'] == 'Attribution' and row['id'] != 'marketing__attribution']
        self.assertEqual(len(others), 2)
        self.assertTrue(all(row['definition'] is None and row['knowledge_status'] == 'index_only' for row in others))
        self.assertNotIn('index_ids', selected[0])
        self.assertEqual([row['id'] for row in result], [row['id'] for row in self.rows])

    def test_invalid_or_mismatched_selectors_are_rejected(self):
        for invalid in [None, [], 'marketing__attribution', ['unknown'], ['marketing__targeting'],
                        ['marketing__attribution', 'marketing__attribution'], [1], [{}], [True]]:
            with self.subTest(selector=invalid), self.assertRaises(RuntimeError):
                enrich_master_concepts(self.rows, details=[{**self.entry, 'index_ids': invalid}])

    def test_absent_selector_preserves_existing_duplicate_name_behavior(self):
        unscoped = deepcopy(self.entry)
        del unscoped['index_ids']
        result = enrich_master_concepts(self.rows, details=[unscoped])
        self.assertEqual(sum(row['knowledge_status'] == 'source_checked' for row in result), 3)
        unscoped['index_id'] = 'marketing__attribution'
        with self.assertRaises(RuntimeError):
            enrich_master_concepts(self.rows, details=[unscoped])

    def test_pre_enriched_rows_cannot_relabel_old_content_as_index_only(self):
        broad = deepcopy(self.entry)
        del broad['index_ids']
        enriched = enrich_master_concepts(self.rows, details=[broad])
        with self.assertRaisesRegex(RuntimeError, 'original source rows'):
            enrich_master_concepts(enriched, details=[self.entry])
