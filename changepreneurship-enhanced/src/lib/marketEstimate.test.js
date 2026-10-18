import test from 'node:test'
import assert from 'node:assert/strict'
import { MARKET_CONTEXT, MARKET_RATIOS, isMarketEstimateReview, marketEstimateView, updateMarketEstimate, validMarketAmount, visibleMarketContext } from './marketEstimate.js'
import { readFileSync } from 'node:fs'
import { discoveryDraftView, isDiscoverySchema, updateDiscoveryItem } from './discoveryDraft.js'

test('market amounts accept bounded plain decimal strings only', () => {
  for (const value of ['', '0', '1', '0.000001', '1000000000000000', '1.123456']) assert.equal(validMarketAmount(value), true, value)
  for (const value of ['01', '1.', '.5', '+1', '-1', '1e3', '1,000', ' 1', '1 ', '1000000000000000.000001', '1.1234567', 'NaN', 1, null, true]) assert.equal(validMarketAmount(value), false, String(value))
})
test('partial market estimates remain editable and invalid numeric text is not silently converted', () => {
  assert.equal(marketEstimateView(undefined).needsRepair, false)
  assert.equal(marketEstimateView({}).needsRepair, false)
  const original = { unit: 'people', tam: '1.', geography: 'Region' }
  assert.equal(marketEstimateView(original).needsRepair, false)
  assert.deepEqual(marketEstimateView(original).invalidFields, ['tam'])
  assert.deepEqual(updateMarketEstimate(original, 'tam', '1.5'), { ...original, tam: '1.5' })
  assert.equal(original.tam, '1.')
})
test('opaque malformed market estimates survive and refuse unsafe edits', () => {
  for (const original of [null, [], 'legacy', { hidden: 'keep' }, { tam: 10 }, { unit: 'future' }, { source: null }]) {
    assert.equal(marketEstimateView(original).needsRepair, true)
    assert.equal(updateMarketEstimate(original, 'tam', '100'), original)
  }
})
test('market estimate currency context and exact fields have bounded validation', () => {
  assert.deepEqual(marketEstimateView({ unit: 'currency', currency: 'EUR' }).invalidFields, [])
  assert.deepEqual(marketEstimateView({ unit: 'currency', currency: '' }).invalidFields, [])
  assert.deepEqual(marketEstimateView({ unit: 'currency', currency: 'eur' }).invalidFields, ['currency'])
  assert.deepEqual(marketEstimateView({ unit: 'people', currency: 'EUR' }).invalidFields, ['currency'])
  assert.deepEqual(marketEstimateView({ source: 'a'.repeat(2001) }).invalidFields, ['source'])
  assert.equal(updateMarketEstimate({}, 'tam', 1).tam, undefined)
  assert.deepEqual(updateMarketEstimate({}, 'unit', 'currency'), { unit: 'currency' })
})

test('currency is disclosed only when relevant and previously entered currency is never silently cleared', () => {
  assert.equal(visibleMarketContext({ unit: 'organisations', currency: '' }).includes('currency'), false)
  assert.equal(visibleMarketContext({ unit: 'currency', currency: '' }).includes('currency'), true)
  const previous = { unit: 'currency', currency: 'EUR', tam: '100' }
  const switched = updateMarketEstimate(previous, 'unit', 'organisations')
  assert.equal(switched.currency, 'EUR')
  assert.equal(visibleMarketContext(switched).includes('currency'), true)
  const cleared = updateMarketEstimate(switched, 'currency', '')
  assert.equal(visibleMarketContext(cleared).includes('currency'), false)
  assert.equal(previous.currency, 'EUR')
  const component = readFileSync(new URL('../components/venture/MarketEstimateEditor.jsx', import.meta.url), 'utf8')
  assert.ok(component.includes('visibleMarketContext(estimate).map'))
  assert.ok(component.includes('1,000,000,000,000,000'))
  assert.ok(component.includes('1.000.000.000.000.000'))
  assert.ok(component.includes('no leading zeros'))
  assert.ok(component.includes('geen voorloopnullen'))
})

const review = { status: 'needs_review', is_estimate: true, context: { ...Object.fromEntries(MARKET_CONTEXT.map(key => [key, 'Declared context'])), unit: 'people', currency: '' }, values: { tam: '100', sam: '50', som: '10' }, ratios: { sam_of_tam_percent: '50.00', som_of_sam_percent: '20.00', som_of_tam_percent: '10.00' }, missing_fields: [], issues: [] }
test('only complete and coherent server estimate reviews expose ratios', () => {
  assert.equal(isMarketEstimateReview(review), true)
  for (const mutate of [r => { r.status = 'needs_input' }, r => { r.context.unit = 'unknown' }, r => { r.context.population = '' }, r => { r.values.sam = '' }, r => { r.values.sam = '101' }, r => { r.values.tam = '0' }, r => { r.ratios.hidden = '99.00' }, r => { r.ratios.sam_of_tam_percent = '100.01' }, r => { r.missing_fields = ['method'] }, r => { r.values.som = 10 }]) {
    const invalid = structuredClone(review); mutate(invalid)
    assert.equal(isMarketEstimateReview(invalid), false)
  }
  const partial = { ...review, status: 'needs_input', values: { tam: '', sam: '', som: '' }, ratios: Object.fromEntries(MARKET_RATIOS.map(key => [key, null])), missing_fields: ['tam', 'sam', 'som'] }
  assert.equal(isMarketEstimateReview(partial), true)
  const zero = { ...review, values: { tam: '100', sam: '0', som: '0' }, ratios: { sam_of_tam_percent: '0.00', som_of_sam_percent: null, som_of_tam_percent: '0.00' } }
  assert.equal(isMarketEstimateReview(zero), true)
  assert.equal(isMarketEstimateReview({ ...zero, ratios: { ...zero.ratios, som_of_sam_percent: '0.00' } }), false)
})

const topics = ['market_definition', 'category_definition', 'market_boundaries', 'tam_scope', 'sam_scope', 'som_scope', 'market_segments', 'market_size', 'growth_rate', 'demand_drivers', 'demand_constraints', 'buying_frequency', 'market_maturity', 'seasonality', 'geographic_variation', 'customer_concentration', 'market_accessibility', 'route_to_market_availability', 'pricing_norms', 'market_standards', 'category_language', 'market_evidence', 'adoption_curve', 'emerging_opportunities']
const schema = { register_type: 'market', sections: [{ key: 'size_and_estimates', label: 'Estimates', fields: [...topics.map(key => ({ key, label: key, kind: 'text' })), { key: 'market_estimate', label: 'Estimate', kind: 'market_estimate' }] }] }
test('market schemas retain all22 topics as24 fields and safely preserve malformed nested data', () => {
  assert.equal(topics.length, 24)
  assert.equal(isDiscoverySchema(schema), true)
  assert.equal(isDiscoverySchema({ ...schema, register_type: 'value' }), false)
  const saved = { items: [{ id: 'market', ...Object.fromEntries(topics.map(key => [key, `Reported ${key}`])), market_estimate: { unknown: 'keep' }, customer_links: [] }, { id: 'partial', title: 'Unfinished' }] }
  const view = discoveryDraftView(saved, schema)
  assert.equal(view.needsRepair, true)
  assert.deepEqual(view.items[0].market_estimate, { unknown: 'keep' })
  const edited = updateDiscoveryItem(saved, 'market', 'market_definition', 'Edited')
  for (const key of topics.slice(1)) assert.equal(edited.items[0][key], saved.items[0][key])
  assert.deepEqual(edited.items[1], saved.items[1])
  assert.deepEqual(edited.items[0].market_estimate, saved.items[0].market_estimate)
  assert.equal(discoveryDraftView({ items: [{ id: 'partial', market_estimate: { tam: '1.' } }] }, schema).needsRepair, false)
})
test('market editor uses full labels, scoped customer refresh and backend-only ratios', () => {
  const editor = readFileSync(new URL('../components/venture/LegacyVentureDiscovery.jsx', import.meta.url), 'utf8')
  const picker = readFileSync(new URL('../components/venture/ValueCustomerLinks.jsx', import.meta.url), 'utf8')
  const estimate = readFileSync(new URL('../components/venture/MarketEstimateEditor.jsx', import.meta.url), 'utf8')
  for (const key of [...topics, 'observed_demand', 'observation_method', 'observation_limits']) assert.ok(editor.includes(`${key}:`), key)
  assert.ok(editor.includes('context="market"'))
  assert.ok(picker.includes("context = 'value'"))
  assert.ok(picker.includes("market ? 'market_demand' : 'value_proposition'"))
  assert.ok(picker.includes("market ? 'market_register' : 'value_register'"))
  assert.ok(picker.includes('request.current !== controller'))
  assert.ok(picker.includes('const locked = disabled || loading || error'))
  assert.ok(estimate.includes('MARKET_RATIOS.map'))
  assert.equal(estimate.includes('Object.entries(value.ratios)'), false)
  assert.equal(estimate.includes('parseFloat'), false)
  assert.ok(estimate.includes('type="text" inputMode="decimal"'))
})
