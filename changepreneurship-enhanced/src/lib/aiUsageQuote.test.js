import assert from 'node:assert/strict';
import test from 'node:test';
import { exactQuoteAmount, formatQuoteCredits, formatQuotePrice, reviewAiUsageQuote } from './aiUsageQuote.js';

const quote = { currency: 'EUR', max_billed_price_eur: '0.0125', max_billed_credits: '0.125',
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
  assert.equal(reviewAiUsageQuote({ ...quote, monthly_cap: '4.5', monthly_cap_remaining: '0.001', within_monthly_cap: false }).valid, true);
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

test('a positive affordability flag cannot override an insufficient displayed balance', () => {
  assert.equal(reviewAiUsageQuote({ ...quote, credit_balance: '0', sufficient_credits: true }).valid, false);
  assert.equal(reviewAiUsageQuote({ ...quote, credit_balance: '0.124999999999999999', sufficient_credits: true }).valid, false);
  assert.equal(reviewAiUsageQuote({ ...quote, credit_balance: '0.124999999999999999', sufficient_credits: false }).valid, true);
});

test('a positive monthly-cap flag cannot override the exact remaining allowance', () => {
  assert.equal(reviewAiUsageQuote({ ...quote, monthly_cap: '1', monthly_cap_remaining: '0', within_monthly_cap: true }).valid, false);
  assert.equal(reviewAiUsageQuote({ ...quote, monthly_cap: '1', monthly_cap_remaining: '0.124999999999999999', within_monthly_cap: true }).valid, false);
  assert.equal(reviewAiUsageQuote({ ...quote, monthly_cap: '1', monthly_cap_remaining: '0.124999999999999999', within_monthly_cap: false }).valid, true);
});

test('an exceeded action cap must be blocked or explicitly require cap approval', () => {
  const exceeded = { ...quote, per_action_cap_exceeded: true, blocked_by_per_action_cap: false,
    requires_per_action_cap_approval: false };
  assert.equal(reviewAiUsageQuote(exceeded).valid, false);
  assert.equal(reviewAiUsageQuote({ ...exceeded, blocked_by_per_action_cap: true }).valid, true);
  assert.equal(reviewAiUsageQuote({ ...exceeded, requires_per_action_cap_approval: true }).valid, true);
});

test('affordability comparisons stay exact at equal, huge and tiny decimal boundaries in both locales', () => {
  const cases = [
    ['0', '0', true], ['0.000', '0000', true], ['1', '0', true], ['0', '1', false],
    ['000.125000', '0.125', true], ['0.125', '000.125000', true],
    ['10', '2', true], ['2', '10', false],
    ['9007199254740993.000000000000000001', '9007199254740993.000000000000000002', false],
    ['9007199254740993.000000000000000002', '9007199254740993.000000000000000001', true],
    ['0.' + '0'.repeat(300) + '1', '0.' + '0'.repeat(300) + '2', false],
    ['0.' + '0'.repeat(300) + '2', '0.' + '0'.repeat(300) + '1', true],
    ['9'.repeat(12000), '1', true], ['1', '9'.repeat(12000), false],
  ];
  for (const [balance, maximum, expected] of cases) {
    for (const locale of ['en', 'nl']) {
      const current = { ...quote, credit_balance: balance, max_billed_credits: maximum };
      assert.equal(reviewAiUsageQuote(current, locale).valid, expected, `${locale}, length ${balance.length}/${maximum.length}`);
      const capped = { ...current, credit_balance: '9'.repeat(12000), monthly_cap: balance,
        monthly_cap_remaining: balance, within_monthly_cap: true };
      assert.equal(reviewAiUsageQuote(capped, locale).valid, expected, `${locale} monthly`);
    }
  }
});

test('small deterministic decimal comparisons agree with an independent scaled-integer oracle', () => {
  const scale = 10n ** 18n;
  const decimal = units => `${units / scale}.${String(units % scale).padStart(18, '0')}`;
  for (let index = 0n; index < 64n; index += 1n) {
    const left = (index * 17n % 31n) * scale + index;
    const right = (index * 13n % 29n) * scale + 63n - index;
    const current = { ...quote, credit_balance: decimal(left), max_billed_credits: decimal(right) };
    assert.equal(reviewAiUsageQuote(current).valid, left >= right, `vector ${index}`);
    assert.equal(reviewAiUsageQuote({ ...current, sufficient_credits: false }).valid, true,
      'Never turn a server denial into approval, even when the display balance is sufficient');
  }
});
