import assert from 'node:assert/strict';
import test from 'node:test';
import { exactQuoteAmount, formatQuoteCredits, formatQuotePrice, reviewAiUsageQuote } from './aiUsageQuote.js';

const quote = { currency: 'EUR', max_billed_price_eur: '0.001', max_billed_credits: '0.125',
  credit_balance: '10.125', monthly_cap: null, sufficient_credits: true, within_monthly_cap: true,
  blocked_by_per_action_cap: false, per_action_cap_exceeded: false,
  requires_per_action_cap_approval: false, approval_token: 'synthetic-component-fixture' };

test('exact quote prices preserve sub-cent and long decimal precision in both locales', () => {
  assert.equal(formatQuotePrice('0.001', 'EUR'), '€0.001');
  assert.equal(formatQuotePrice('0.001', 'EUR', 'nl'), '€0,001');
  assert.equal(formatQuotePrice('0.459999999999999999', 'EUR'), '€0.459999999999999999');
  assert.equal(formatQuotePrice('900719925474099312345.1234567890123456789', 'EUR', 'nl'), '€900719925474099312345,1234567890123456789');
  assert.equal(formatQuotePrice(0, 'EUR'), '€0.00');
  assert.equal(formatQuotePrice(12, 'EUR', 'nl'), '€12,00');
  assert.equal(formatQuotePrice('0.' + '0'.repeat(300) + '1', 'EUR'), '€0.' + '0'.repeat(300) + '1');
  assert.equal(formatQuoteCredits('0.125000000000000001'), '0.125000000000000001');
  assert.equal(formatQuoteCredits('0.125000000000000001', 'nl'), '0,125000000000000001');
});

test('amounts reject malformed, imprecise and oversized inputs rather than showing a free quote', () => {
  for (const value of [undefined, null, {}, [], true, false, '', ' ', '-1', '-0', '+1', '1e-3', 'NaN',
    'Infinity', '1,20', '.1', '1.', '1<script>', '1'.repeat(12001), 0.001, NaN, Infinity, -1, -0, Number.MAX_SAFE_INTEGER + 1]) {
    assert.equal(exactQuoteAmount(value), null, String(value));
    assert.equal(formatQuotePrice(value, 'EUR'), null, String(value));
  }
  for (const currency of [undefined, null, '', 'USD', 'eur', 'INVALID', {}, true]) {
    assert.equal(formatQuotePrice('1', currency), null);
  }
});

test('quote review requires explicit valid amount, currency, token and server eligibility fields', () => {
  assert.equal(reviewAiUsageQuote(quote).valid, true);
  assert.equal(reviewAiUsageQuote({ ...quote, sufficient_credits: false }).valid, true);
  assert.equal(reviewAiUsageQuote({ ...quote, monthly_cap: '4.5', monthly_cap_remaining: '0.001' }).valid, true);
  for (const invalid of [null, [], {}, { ...quote, max_billed_credits: {} }, { ...quote, credit_balance: -1 },
    { ...quote, currency: 'USD' }, { ...quote, max_billed_price_eur: 'no' }, { ...quote, approval_token: ' ' },
    { ...quote, approval_token: 'x'.repeat(16385) }, { ...quote, monthly_cap: undefined },
    { ...quote, monthly_cap: 5, monthly_cap_remaining: undefined }]) {
    assert.equal(reviewAiUsageQuote(invalid).valid, false);
  }
  for (const key of ['sufficient_credits', 'within_monthly_cap', 'blocked_by_per_action_cap', 'per_action_cap_exceeded', 'requires_per_action_cap_approval']) {
    for (const value of [undefined, null, 'true', 1, {}]) assert.equal(reviewAiUsageQuote({ ...quote, [key]: value }).valid, false);
  }
});
