import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { ECONOMIC_AUXILIARY, ECONOMIC_LABELS, ECONOMIC_MODES, ECONOMIC_TOPICS } from './economicCopy.js'
import { discoveryDraftView, discoverySectionFields, isDiscoverySchema, updateDiscoveryItem } from './discoveryDraft.js'
import { dependencyInputFromComponents, dependencySourceContext, strategyDependencyOptionsValid } from './strategyDependencies.js'
const field = key => ({ key, label: key, kind: key === 'pricing_mode' ? 'select' : 'text', ...(key === 'pricing_mode' ? { options: Object.entries(ECONOMIC_MODES).map(([value, labels]) => ({ value, label: labels[0] })) } : {}) })
const input = { key: 'economic_register', register_type: 'economic', dependency_options: [], dependency_connections_writable: true, dependency_malformed_count: 0, sections: [
  { key: 'pricing_and_usage', label: 'Pricing and usage', fields: ['title', 'accountable_party', 'pricing_mode', 'pricing_basis', 'charging_unit', 'usage_unit', 'metering_method', 'conversion_rule'].map(field) },
  { key: 'costs_and_adjustments', label: 'Costs and adjustments', fields: ['cost_aggregation', 'markup', 'markup_interpretation', 'margin', 'price_floors_and_ceilings', 'minimum_charge', 'free_allowances', 'discounts', 'commissions', 'commission_base', 'rebates', 'refunds', 'partner_economics'].map(field) },
] }
const already = new Set(input.sections.flatMap(section => section.fields.map(entry => entry.key)))
input.sections.push({ key: 'remaining_topics', label: 'Remaining topics', fields: [...new Set([...ECONOMIC_TOPICS, ...ECONOMIC_AUXILIARY])].filter(key => !already.has(key)).map(field) })
input.sections.push({ key: 'links', label: 'Connections', fields: [{ key: 'dependency_relation_ids', kind: 'component_relation_links', label: 'Connections' }] })

test('all32 original economic topics remain separate bilingual narratives alongside partial arrangements', () => {
  assert.equal(ECONOMIC_TOPICS.length, 32)
  assert.equal(new Set(ECONOMIC_TOPICS).size, 32)
  assert.equal(isDiscoverySchema(input), true)
  for (const key of ECONOMIC_TOPICS) assert.equal(ECONOMIC_LABELS[key].length, 2, key)
  const register = { items: [{ id: 'arrangement', pricing_mode: 'unknown', ...Object.fromEntries(ECONOMIC_TOPICS.map(key => [key, `Declared ${key}`])) }, { id: 'partial', title: 'Not yet specified', pricing_mode: 'unknown' }] }
  assert.equal(discoveryDraftView(register, input).needsRepair, false)
  const updated = updateDiscoveryItem(register, 'arrangement', 'title', 'Revised')
  for (const key of ECONOMIC_TOPICS) assert.equal(updated.items[0][key], register.items[0][key])
  assert.deepEqual(updated.items[1], register.items[1])
  assert.equal(discoveryDraftView(undefined, input).needsRepair, false)
  assert.deepEqual(discoveryDraftView({ items: [] }, input).items, [])
})

test('economic optional sections retain all usage and price adjustment details and open when answered', () => {
  const usage = discoverySectionFields('economic', input.sections[0], {})
  assert.equal(usage.primary.length, 5)
  assert.deepEqual(usage.optional.map(entry => entry.key), ['usage_unit', 'metering_method', 'conversion_rule'])
  assert.equal(usage.showOptional, false)
  assert.equal(discoverySectionFields('economic', input.sections[0], { usage_unit: 'Minute' }).showOptional, true)
  const adjustments = discoverySectionFields('economic', input.sections[1], { refunds: 'Refund condition' })
  assert.equal(adjustments.primary.length + adjustments.optional.length, 13)
  assert.equal(adjustments.showOptional, true)
})

test('economic malformed historical facts and links are preserved and block unsafe account removal', () => {
  for (const patch of [{ dependency_relation_ids: null }, { dependency_relation_ids: ['same', 'same'] }, { markup: { original: 'keep' } }, { tax_and_vat: null }, { pricing_mode: 'automatic_payment' }, { unknown_legacy: { original: 'keep' } }, { evidence_links: [{ id: 1, basis: 'invalid' }] }]) {
    const register = { items: [{ id: 'arrangement', ...patch }] }
    assert.equal(discoveryDraftView(register, input).needsRepair, true)
    assert.deepEqual(discoveryDraftView(register, input).register, register)
    for (const [key, value] of Object.entries(patch)) assert.deepEqual(updateDiscoveryItem(register, 'arrangement', 'title', 'Revised').items[0][key], value)
  }
})

test('economic dependencies resolve only the owned economic component register', () => {
  assert.deepEqual(dependencySourceContext('economic'), { component: 'economic_model', register: 'economic_register' })
  assert.equal(strategyDependencyOptionsValid(input, 'economic'), true)
  assert.equal(strategyDependencyOptionsValid(input, 'strategy'), false)
  assert.equal(strategyDependencyOptionsValid(input, 'advantage'), false)
  assert.equal(dependencyInputFromComponents([{ id: 'economic_model', inputs: [input] }], 'economic'), input)
  assert.equal(dependencyInputFromComponents([{ id: 'strategic_choices', inputs: [input] }], 'economic'), null)
  assert.equal(dependencyInputFromComponents([{ id: 'economic_model', inputs: [input, input] }], 'economic'), null)
  assert.equal(dependencyInputFromComponents([{ id: 'economic_model', inputs: [input] }], 'unknown'), null)
})

test('economic UI keeps calculator controls independent and narrative sources contextual', () => {
  const ui = readFileSync(new URL('../components/venture/DiscoveryRegisterShell.jsx', import.meta.url), 'utf8') + readFileSync(new URL('../components/venture/discoveryKinds/EconomicKind.jsx', import.meta.url), 'utf8')
  const inputs = readFileSync(new URL('../components/venture/VentureAnalysisInputs.jsx', import.meta.url), 'utf8')
  assert.match(inputs, /data-testid="economic-scenario-inputs"/)
  assert.match(inputs, /input.group === 'economic_scenario'/)
  assert.match(inputs, /scenario.map\(renderInput\)/)
  assert.doesNotMatch(inputs, /values\.economic_register.*currency|values\.currency\s*=/)
  assert.match(ui, /pricing_mode: 'unknown'/)
  assert.match(ui, /context=\{descriptor.kind\}/)
  assert.match(ui, /kind: 'economic'/)
  assert.match(ui, /label=\{kindCopy.sources\}/)
})
