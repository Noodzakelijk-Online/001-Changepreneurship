import assert from 'node:assert/strict';
import test from 'node:test';
import { macroDimensionLabel } from './macroDimensionLabels.js';

test('known internal dimensions are translated into founder-friendly language', () => {
  assert.equal(macroDimensionLabel('financial_runway'), 'Financial runway');
  assert.equal(macroDimensionLabel('market_validity'), 'Market evidence');
  assert.equal(macroDimensionLabel('motivation_type'), 'What drives you');
});

test('unknown taxonomy keys are not exposed as raw labels', () => {
  assert.equal(macroDimensionLabel('new_internal_dimension'), null);
  assert.equal(macroDimensionLabel(null), null);
});
