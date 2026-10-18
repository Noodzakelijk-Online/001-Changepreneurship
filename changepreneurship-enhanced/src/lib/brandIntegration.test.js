import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { BRAND_KINDS, BRAND_LABELS, BRAND_TOPICS } from './brandCopy.js'
import { discoveryDraftView, discoverySectionFields, isDiscoverySchema, updateDiscoveryItem } from './discoveryDraft.js'
import { dependencyInputFromComponents, dependencySourceContext, strategyDependencyOptionsValid } from './strategyDependencies.js'
const input = { key: 'brand_register', register_type: 'brand', dependency_options: [], dependency_connections_writable: true, dependency_malformed_count: 0, sections: [
  { key: 'identity_and_audience', label: 'Identity and audience', fields: [{ key: 'title', kind: 'text', label: 'Short name' }, { key: 'record_kind', kind: 'select', label: 'Record type', options: Object.entries(BRAND_KINDS).map(([value, labels]) => ({ value, label: labels[0] })) }, ...BRAND_TOPICS.map(key => ({ key, kind: 'text', label: BRAND_LABELS[key][0] }))] },
  { key: 'sources_and_connections', label: 'Sources and connections', fields: [{ key: 'dependency_relation_ids', kind: 'component_relation_links', label: 'Connections' }] },
] }

test('brand keeps all17 original bilingual topics and independent typed partial records', () => {
  assert.equal(BRAND_TOPICS.length, 17)
  assert.equal(new Set(BRAND_TOPICS).size, 17)
  assert.equal(isDiscoverySchema(input), true)
  for (const key of BRAND_TOPICS) assert.equal(BRAND_LABELS[key].length, 2, key)
  const register = { items: [{ id: 'identity', record_kind: 'identity', ...Object.fromEntries(BRAND_TOPICS.map(key => [key, `Reported ${key}`])) }, { id: 'testimonial', record_kind: 'testimonial' }] }
  assert.equal(discoveryDraftView(register, input).needsRepair, false)
  const changed = updateDiscoveryItem(register, 'identity', 'title', 'Revised identity')
  for (const key of BRAND_TOPICS) assert.equal(changed.items[0][key], register.items[0][key])
  assert.deepEqual(changed.items[1], register.items[1])
})

test('brand progressive identity and reputation sections retain all answered details', () => {
  const section = { key: 'identity_and_audience', fields: ['title', 'record_kind', 'accountable_party', 'audience_context', 'intended_perception', 'brand_identity', 'brand_architecture', 'name_and_visual_identity', 'narrative', 'tone_of_voice', 'employer_brand'].map(key => ({ key })) }
  const initial = discoverySectionFields('brand', section, {})
  assert.equal(initial.primary.length, 5)
  assert.equal(initial.optional.length, 6)
  assert.equal(initial.showOptional, false)
  assert.equal(discoverySectionFields('brand', section, { employer_brand: 'Existing detail' }).showOptional, true)
  const reputation = discoverySectionFields('brand', { key: 'claims_and_reputation', fields: ['public_claim', 'observed_perception', 'reputation', 'testimonials'].map(key => ({ key })) }, { testimonials: 'Actual reported wording' })
  assert.deepEqual(reputation.primary.map(field => field.key), ['public_claim', 'observed_perception'])
  assert.equal(reputation.showOptional, true)
})

test('brand editor and review retain record-scoped sources, scope/date disclosures and no external actions', () => {
  const ui = readFileSync(new URL('../components/venture/DiscoveryRegisterShell.jsx', import.meta.url), 'utf8') + readFileSync(new URL('../components/venture/discoveryKinds/BrandKind.jsx', import.meta.url), 'utf8')
  const output = readFileSync(new URL('../components/venture/BrandReview.jsx', import.meta.url), 'utf8')
  const picker = readFileSync(new URL('../components/venture/StrategyDependencyLinks.jsx', import.meta.url), 'utf8')
  assert.match(ui, /record_kind: 'identity'/)
  assert.match(ui, /permission_status: 'unknown'/)
  assert.match(ui, /watch_state: 'unknown'/)
  assert.match(ui, /key=\{`sources-\$\{item.id\}`\}/)
  assert.match(ui, /context=\{descriptor.kind\}/)
  assert.match(output, /conditions.permission_scope/)
  assert.match(output, /conditions.permission_until/)
  assert.match(output, /if \(!isBrandReview\(review\)\)/)
  assert.doesNotMatch(output, /JSON.stringify|apiService|applied_concepts|private_kernel/)
  assert.match(picker, /savedSnapshot.context === context/)
  assert.match(picker, /dependencyInputFromComponents\(response.data\?\.components, context\)/)
  assert.match(picker, /disabled \|\| loading \|\| error/)
})

test('brand opaque facts and malformed references remain recoverable and block unsafe removal', () => {
  for (const patch of [{ reputation: { original: 'keep' } }, { narrative: null }, { record_kind: 'automatic_publication' }, { dependency_relation_ids: ['same', 'same'] }, { evidence_links: null }, { unknown_original: { original: 'keep' } }]) {
    const register = { items: [{ id: 'record', ...patch }] }
    assert.equal(discoveryDraftView(register, input).needsRepair, true)
    assert.deepEqual(discoveryDraftView(register, input).register, register)
    for (const [key, value] of Object.entries(patch)) assert.deepEqual(updateDiscoveryItem(register, 'record', 'title', 'Revised').items[0][key], value)
  }
})

test('brand connections resolve only the owned brand component and never another register', () => {
  assert.deepEqual(dependencySourceContext('brand'), { component: 'brand_narrative', register: 'brand_register' })
  assert.equal(strategyDependencyOptionsValid(input, 'brand'), true)
  assert.equal(strategyDependencyOptionsValid(input, 'economic'), false)
  assert.equal(dependencyInputFromComponents([{ id: 'brand_narrative', inputs: [input] }], 'brand'), input)
  assert.equal(dependencyInputFromComponents([{ id: 'economic_model', inputs: [input] }], 'brand'), null)
  assert.equal(dependencyInputFromComponents([{ id: 'brand_narrative', inputs: [input, input] }], 'brand'), null)
})
