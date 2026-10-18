import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { MARKETING_AUXILIARY, MARKETING_ENUMS, MARKETING_LABELS, MARKETING_TOPICS } from './marketingCopy.js'
import { discoveryDraftView, discoverySectionFields, isDiscoverySchema, updateDiscoveryItem } from './discoveryDraft.js'
import { dependencyInputFromComponents, dependencySourceContext, strategyDependencyOptionsValid } from './strategyDependencies.js'
const fields = [...new Set([...MARKETING_TOPICS, ...MARKETING_AUXILIARY])].map(key => ({ key, kind: MARKETING_ENUMS[key] ? 'select' : 'text', label: key, ...(MARKETING_ENUMS[key] ? { options: Object.entries(MARKETING_ENUMS[key]).map(([value, labels]) => ({ value, label: labels[0] })) } : {}) }))
const input = { key: 'marketing_register', register_type: 'marketing', dependency_options: [], dependency_connections_writable: true, dependency_malformed_count: 0, sections: [{ key: 'audience_and_objective', label: 'Audience', fields }, { key: 'review_and_connections', label: 'Review', fields: [{ key: 'dependency_relation_ids', kind: 'component_relation_links', label: 'Connections' }] }] }

test('marketing preserves all22 original bilingual topics and independent partial activity drafts', () => {
  assert.equal(MARKETING_TOPICS.length, 22)
  assert.equal(new Set(MARKETING_TOPICS).size, 22)
  assert.equal(isDiscoverySchema(input), true)
  for (const key of MARKETING_TOPICS) assert.equal(MARKETING_LABELS[key].length, 2, key)
  const register = { items: [{ id: 'activity', ...Object.fromEntries(MARKETING_TOPICS.map(key => [key, `Reported ${key}`])), activity_state: 'unknown' }, { id: 'partial', title: 'Unfinished', activity_state: 'unknown' }] }
  assert.equal(discoveryDraftView(register, input).needsRepair, false)
  const changed = updateDiscoveryItem(register, 'activity', 'title', 'Revised')
  for (const key of MARKETING_TOPICS) assert.equal(changed.items[0][key], register.items[0][key])
  assert.deepEqual(changed.items[1], register.items[1])
})

test('marketing begins with five audience questions and progressively exposes all optional channels', () => {
  const audience = { key: 'audience_and_objective', fields: ['title', 'accountable_party', 'audience_context', 'objective', 'message', 'market_research', 'segmentation', 'targeting'].map(key => ({ key })) }
  assert.equal(discoverySectionFields('marketing', audience, {}).primary.length, 5)
  assert.equal(discoverySectionFields('marketing', audience, {}).optional.length, 3)
  assert.equal(discoverySectionFields('marketing', audience, { segmentation: 'Existing detail' }).showOptional, true)
  const channels = { key: 'activity_and_channels', fields: ['activity_state', 'campaigns', 'content', 'events', 'referral_marketing', 'marketing_operations'].map(key => ({ key })) }
  assert.deepEqual(discoverySectionFields('marketing', channels, {}).optional.map(field => field.key), ['events', 'referral_marketing'])
  assert.equal(discoverySectionFields('marketing', channels, { events: 'Reported event' }).showOptional, true)
})

test('marketing review has a readable scoped hierarchy without numeric derivation or external action paths', () => {
  const ui = readFileSync(new URL('../components/venture/DiscoveryRegisterShell.jsx', import.meta.url), 'utf8') + readFileSync(new URL('../components/venture/discoveryKinds/MarketingKind.jsx', import.meta.url), 'utf8')
  const output = readFileSync(new URL('../components/venture/MarketingReview.jsx', import.meta.url), 'utf8')
  const css = readFileSync(new URL('../components/venture/VentureDiscovery.css', import.meta.url), 'utf8')
  assert.match(ui, /Object.keys\(MARKETING_ENUMS\).map\(key => \[key, 'unknown'\]\)/)
  assert.match(ui, /key=\{`sources-\$\{item.id\}`\}/)
  assert.match(output, /if \(!isMarketingReview\(review\)\)/)
  assert.match(output, /<h4>\{copy.contact\}<\/h4>/)
  assert.match(output, /<dl className="cp-marketing-facts">/)
  assert.match(output, /fact\('planned_budget'\), fact\('reported_spend'\), fact\('budget_scope'\)/)
  assert.match(css, /\.cp-marketing-review \.cp-marketing-facts dt/)
  assert.doesNotMatch(output, /apiService|JSON.stringify|Number\(|parseFloat|applied_concepts|private_kernel/)
})

test('marketing keeps malformed historical data raw and blocks unsafe activity removal', () => {
  for (const patch of [{ marketing_performance: { raw: 'keep' } }, { contact_scope: null }, { activity_state: ['planned'] }, { contact_status: 'authorized' }, { dependency_relation_ids: ['same', 'same'] }, { evidence_links: null }, { unknown_original: { raw: 'keep' } }]) {
    const register = { items: [{ id: 'activity', ...patch }] }
    assert.equal(discoveryDraftView(register, input).needsRepair, true)
    assert.deepEqual(discoveryDraftView(register, input).register, register)
    for (const [key, value] of Object.entries(patch)) assert.deepEqual(updateDiscoveryItem(register, 'activity', 'title', 'Revised').items[0][key], value)
  }
})

test('marketing dependencies resolve only owned outgoing marketing connections', () => {
  assert.deepEqual(dependencySourceContext('marketing'), { component: 'marketing_demand', register: 'marketing_register' })
  assert.equal(strategyDependencyOptionsValid(input, 'marketing'), true)
  assert.equal(strategyDependencyOptionsValid(input, 'brand'), false)
  assert.equal(dependencyInputFromComponents([{ id: 'marketing_demand', inputs: [input] }], 'marketing'), input)
  assert.equal(dependencyInputFromComponents([{ id: 'brand_narrative', inputs: [input] }], 'marketing'), null)
  assert.equal(dependencyInputFromComponents([{ id: 'marketing_demand', inputs: [input, input] }], 'marketing'), null)
})
