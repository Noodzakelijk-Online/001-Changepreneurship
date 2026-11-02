import test from 'node:test'
import assert from 'node:assert/strict'
import { ECONOMIC_SCENARIO_KEYS, economicMetricView, economicScenarioView, isEconomicScenarioReview } from './economicScenario.js'
import { readFileSync } from 'node:fs'
const metrics = { contribution_per_unit: '12', monthly_revenue: '2000', monthly_variable_cost: '800', monthly_operating_result: '200', minimum_whole_units_to_cover_costs: '84' }
const review = { status: 'ready_for_review', field_errors: {}, calculated_metrics: metrics, scenario_currency: 'EUR', scenario_unit: 'session', decision: 'Reported arithmetic is ready for review.', analysis_notes: ['Assumptions remain unverified.'] }
const result = { calculated_metrics: metrics, scenario_currency: 'EUR', scenario_unit: 'session', scenario_review: review }
test('economic metric projection preserves all five existing exact decimal strings', () => {
  assert.deepEqual(economicMetricView(metrics).entries, Object.entries(metrics))
  assert.equal(ECONOMIC_SCENARIO_KEYS.length, 6)
  const large = { ...metrics, minimum_whole_units_to_cover_costs: '999999999999999999' }
  assert.equal(economicMetricView(large).entries.at(-1)[1], '999999999999999999')
})

test('economic scenario review accepts explicit calculations and independent empty states only', () => {
  assert.equal(isEconomicScenarioReview(review), true)
  assert.equal(isEconomicScenarioReview({ ...review, status: 'needs_review' }), true)
  for (const status of ['not_provided', 'needs_recalculation']) {
    const empty = { ...review, status, field_errors: {}, calculated_metrics: {}, scenario_currency: null, scenario_unit: null }
    assert.equal(isEconomicScenarioReview(empty), true)
    assert.equal(isEconomicScenarioReview({ ...empty, calculated_metrics: metrics }), false)
  }
  const invalid = { ...review, status: 'needs_input', field_errors: { price_per_unit: 'Provide a number.' }, calculated_metrics: {}, scenario_currency: null, scenario_unit: null }
  assert.equal(isEconomicScenarioReview(invalid), true)
  assert.equal(isEconomicScenarioReview({ ...invalid, scenario_currency: 'EUR' }), false)
  assert.equal(isEconomicScenarioReview({ ...invalid, field_errors: {} }), false)
  assert.equal(isEconomicScenarioReview({ ...review, field_errors: { narrative_tax: 'Wrong scope.' } }), false)
})

test('nonempty top-level economic figures must exactly match the independent calculation and scope', () => {
  assert.equal(economicScenarioView(result).valid, true)
  assert.equal(economicScenarioView({ ...result, scenario_currency: 'USD' }).valid, false)
  assert.equal(economicScenarioView({ ...result, scenario_unit: 'different unit' }).valid, false)
  assert.equal(economicScenarioView({ ...result, calculated_metrics: { ...metrics, monthly_operating_result: '201' } }).valid, false)
  assert.equal(economicScenarioView({ ...result, scenario_review: { ...review, status: 'needs_input', field_errors: { currency: 'Required' }, calculated_metrics: {}, scenario_currency: null, scenario_unit: null } }).valid, false)
  assert.equal(economicScenarioView({ ...result, scenario_review: { ...review, status: 'needs_recalculation', calculated_metrics: {}, scenario_currency: null, scenario_unit: null } }).valid, false)
})

test('common-context gate may suppress independent valid arithmetic without rendering its decision or notes', () => {
  assert.deepEqual(economicScenarioView({ ...result, calculated_metrics: {}, scenario_currency: null, scenario_unit: null }), { valid: true, entries: [], suppressed: true })
  const ui = readFileSync(new URL('../components/venture/EconomicScenarioReview.jsx', import.meta.url), 'utf8')
  assert.match(ui, /review && !view\.suppressed/)
  assert.match(ui, /!view\.suppressed && !!review\?\.analysis_notes.length/)
  assert.match(ui, /Figures are withheld while the common component context is incomplete/)
  assert.doesNotMatch(ui, /Number\(|parseFloat\(|Object\.entries\(result\.calculated_metrics/)
})

test('legacy exact arithmetic remains readable without an arrangement or new review wrapper', () => {
  const legacy = { calculated_metrics: metrics, scenario_currency: 'EUR', scenario_unit: 'session' }
  assert.equal(economicScenarioView(legacy).valid, true)
  assert.deepEqual(economicScenarioView(legacy).entries, Object.entries(metrics))
  assert.equal(economicScenarioView({ ...legacy, calculated_metrics: { ...metrics, fabricated_score: '100' } }).valid, false)
  assert.equal(economicScenarioView({ ...legacy, scenario_currency: null }).valid, false)
})
test('economic metric projection preserves zero and nonpositive-contribution branches', () => {
  assert.equal(economicMetricView({ ...metrics, contribution_per_unit: '-1', monthly_operating_result: '-1100', minimum_whole_units_to_cover_costs: null }).valid, true)
  assert.equal(economicMetricView(Object.fromEntries(Object.keys(metrics).map(key => [key, '0']))).valid, true)
  assert.deepEqual(economicMetricView({}), { valid: true, entries: [] })
})
test('economic metric projection fails closed on unknown metrics, numeric JSON and malformed values', () => {
  for (const invalid of [null, [], { ...metrics, private_score: '100' }, { ...metrics, monthly_revenue: 2000 }, { ...metrics, contribution_per_unit: 'NaN' }, { ...metrics, monthly_revenue: '1e3' }, { ...metrics, minimum_whole_units_to_cover_costs: '1.5' }, { ...metrics, monthly_variable_cost: '-1' }]) {
    assert.deepEqual(economicMetricView(invalid), { valid: false, entries: [] })
  }
  for (const key of Object.keys(metrics)) { const incomplete = { ...metrics }; delete incomplete[key]; assert.equal(economicMetricView(incomplete).valid, false, key) }
})
