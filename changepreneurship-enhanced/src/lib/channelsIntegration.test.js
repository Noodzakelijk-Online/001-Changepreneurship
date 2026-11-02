import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { CHANNELS_ENUMS, CHANNELS_LABELS, CHANNELS_TOPICS } from './channelsCopy.js'
import { discoveryDraftView, discoverySectionFields, isDiscoverySchema, updateDiscoveryItem } from './discoveryDraft.js'
import { dependencyInputFromComponents, dependencySourceContext, strategyDependencyOptionsValid } from './strategyDependencies.js'
const fields = ['title', ...Object.keys(CHANNELS_LABELS)].map(key => ({ key, kind: CHANNELS_ENUMS[key] ? 'select' : 'text', label: key, ...(CHANNELS_ENUMS[key] ? { options: Object.entries(CHANNELS_ENUMS[key]).map(([value, labels]) => ({ value, label: labels[0] })) } : {}) }))
const input = { key: 'channels_register', register_type: 'channels', dependency_options: [], dependency_connections_writable: true, dependency_malformed_count: 0, sections: [{ key: 'route_and_audience', label: 'Route', fields }, { key: 'review_and_connections', label: 'Review', fields: [{ key: 'dependency_relation_ids', kind: 'component_relation_links', label: 'Connections' }] }] }

test('channels preserves all20 original bilingual topics and independent partial arrangements', () => {
  assert.equal(CHANNELS_TOPICS.length, 20)
  assert.equal(new Set(CHANNELS_TOPICS).size, 20)
  assert.equal(isDiscoverySchema(input), true)
  for (const key of CHANNELS_TOPICS) assert.equal(CHANNELS_LABELS[key].length, 2, key)
  const register = { items: [{ id: 'route', ...Object.fromEntries(CHANNELS_TOPICS.map(key => [key, `Reported ${key}`])), route_state: 'unknown' }, { id: 'partial', title: 'Unfinished', route_state: 'unknown' }] }
  assert.equal(discoveryDraftView(register, input).needsRepair, false)
  const changed = updateDiscoveryItem(register, 'route', 'title', 'Revised')
  for (const key of CHANNELS_TOPICS) assert.equal(changed.items[0][key], register.items[0][key])
  assert.deepEqual(changed.items[1], register.items[1])
})

test('channels starts with five core questions and preserves optional route and partner details', () => {
  const route = { key: 'route_and_audience', fields: ['title', 'accountable_party', 'audience_context', 'offer_scope', 'route_purpose', 'awareness_channels', 'communication_channels', 'sales_channels', 'delivery_channels', 'support_channels'].map(key => ({ key })) }
  assert.equal(discoverySectionFields('channels', route, {}).primary.length, 5)
  assert.equal(discoverySectionFields('channels', route, {}).optional.length, 5)
  assert.equal(discoverySectionFields('channels', route, { support_channels: 'Existing support route' }).showOptional, true)
  const partners = { key: 'distribution_and_partners', fields: ['route_state', 'operator', 'platforms_and_app_stores', 'resellers', 'agents'].map(key => ({ key })) }
  assert.deepEqual(discoverySectionFields('channels', partners, {}).optional.map(field => field.key), ['platforms_and_app_stores', 'resellers', 'agents'])
  assert.equal(discoverySectionFields('channels', partners, { agents: 'Specific representative' }).showOptional, true)
})

test('channels reviews access, availability and costs separately with guarded record-local sources', () => {
  const ui = readFileSync(new URL('../components/venture/DiscoveryRegisterShell.jsx', import.meta.url), 'utf8') + readFileSync(new URL('../components/venture/discoveryKinds/ChannelsKind.jsx', import.meta.url), 'utf8')
  const output = readFileSync(new URL('../components/venture/ChannelsReview.jsx', import.meta.url), 'utf8')
  const picker = readFileSync(new URL('../components/venture/StrategyDependencyLinks.jsx', import.meta.url), 'utf8')
  assert.match(ui, /Object.keys\(CHANNELS_ENUMS\).map\(key => \[key, 'unknown'\]\)/)
  assert.match(ui, /key=\{`sources-\$\{item.id\}`\}/)
  assert.match(output, /if \(!isChannelsReview\(review\)\)/)
  assert.match(output, /channels-access-\$\{row.id\}/)
  assert.match(output, /channels-availability-\$\{row.id\}/)
  assert.match(output, /<dl className="cp-channels-facts">/)
  assert.match(picker, /savedSnapshot.context === context/)
  assert.match(picker, /dependencyInputFromComponents\(response.data\?\.components, context\)/)
  assert.doesNotMatch(output, /apiService|Number\(|parseFloat|JSON.stringify|private_kernel|applied_concepts/)
})

test('channels preserves opaque legacy values and prevents unsafe removal of their arrangement', () => {
  for (const patch of [{ channel_performance: { raw: 'keep' } }, { access_scope: null }, { route_state: ['active'] }, { access_status: 'authorized' }, { dependency_relation_ids: ['same', 'same'] }, { evidence_links: null }, { unknown_original: { raw: 'keep' } }]) {
    const register = { items: [{ id: 'route', ...patch }] }
    assert.equal(discoveryDraftView(register, input).needsRepair, true)
    assert.deepEqual(discoveryDraftView(register, input).register, register)
    for (const [key, value] of Object.entries(patch)) assert.deepEqual(updateDiscoveryItem(register, 'route', 'title', 'Revised').items[0][key], value)
  }
})

test('channels references resolve only owned outgoing channel component connections', () => {
  assert.deepEqual(dependencySourceContext('channels'), { component: 'channels_distribution', register: 'channels_register' })
  assert.equal(strategyDependencyOptionsValid(input, 'channels'), true)
  assert.equal(strategyDependencyOptionsValid(input, 'marketing'), false)
  assert.equal(dependencyInputFromComponents([{ id: 'channels_distribution', inputs: [input] }], 'channels'), input)
  assert.equal(dependencyInputFromComponents([{ id: 'marketing_demand', inputs: [input] }], 'channels'), null)
  assert.equal(dependencyInputFromComponents([{ id: 'channels_distribution', inputs: [input, input] }], 'channels'), null)
})
