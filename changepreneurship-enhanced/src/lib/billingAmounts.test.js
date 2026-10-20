import test from 'node:test';
import assert from 'node:assert/strict';
import { formatReceiptCost } from './billingAmounts.js';

test('receipt costs preserve sub-cent usage and exact provider precision', () => {
  assert.equal(formatReceiptCost({ actual_cost_eur_exact: '0.001', actual_cost_eur: 0.001 }), '€0.001');
  assert.equal(formatReceiptCost({ actual_cost_eur_exact: '0.459999999999999999', actual_cost_eur: 0.46 }), '€0.459999999999999999');
  assert.equal(formatReceiptCost({ actual_cost_eur_exact: '0' }), '€0.00');
});

test('historical costs are explicitly approximate rather than invented exact data', () => {
  assert.equal(formatReceiptCost({ actual_cost_eur_exact: null, actual_cost_eur: 0.001 }), 'Approx. €0.001');
  assert.equal(formatReceiptCost({ actual_cost_eur: 0.0000001 }), 'Approx. €1e-7');
});

test('missing and malformed receipt costs never appear to be free', () => {
  for (const entry of [{}, { actual_cost_eur: null }, { actual_cost_eur: NaN },
    { actual_cost_eur_exact: 'NaN', actual_cost_eur: 0 },
    { actual_cost_eur_exact: '-0.1' }, { actual_cost_eur_exact: true }]) {
    assert.equal(formatReceiptCost(entry), 'Cost unavailable');
  }
});
