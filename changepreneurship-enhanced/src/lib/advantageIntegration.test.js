import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { ADVANTAGE_AUXILIARY, ADVANTAGE_LABELS, ADVANTAGE_TOPICS } from './advantageCopy.js'
import { discoveryDraftView, discoverySectionFields, isDiscoverySchema, updateDiscoveryItem } from './discoveryDraft.js'
const field = key => ({ key, label: key, kind: key === 'finding' ? 'select' : 'text', ...(key === 'finding' ? { options: [{ value: 'unknown', label: 'Not established' }] } : {}) })
const input = { key: 'advantage_register', register_type: 'advantage', sections: [
  { key: 'benefit_and_comparison', label: 'Benefit', fields: ['title', 'intended_beneficiary', 'claimed_benefit', 'reference_alternative', 'comparison_scope', 'rival_availability', 'observed_difference'].map(field) },
  { key: 'advantage_mechanisms', label: 'Possible mechanisms', fields: ['cost_advantage', 'scale_advantage', 'brand_advantage', 'trust_advantage', 'distribution_advantage', 'location_advantage', 'learning_curves', 'switching_costs', 'network_effects', 'community', 'ecosystem_position', 'regulatory_advantage', 'capital_advantage'].map(field) },
] }
const already = new Set(input.sections.flatMap(section => section.fields.map(entry => entry.key)))
input.sections.push({ key: 'other_topics', label: 'Other topics', fields: [...new Set([...ADVANTAGE_TOPICS, ...ADVANTAGE_AUXILIARY])].filter(key => !already.has(key)).map(field) })
input.sections.push({ key: 'links', label: 'Connections', fields: [{ key: 'dependency_relation_ids', kind: 'component_relation_links', label: 'Connections' }] })
test('all23 advantage topics remain separate, bilingual and preserved through edits alongside partial claims', () => {
  assert.equal(ADVANTAGE_TOPICS.length, 23); assert.equal(new Set(ADVANTAGE_TOPICS).size, 23)
  for (const key of ADVANTAGE_TOPICS) assert.equal(ADVANTAGE_LABELS[key].length, 2, key)
  assert.equal(isDiscoverySchema(input), true)
  const saved = { items: [{ id: 'claim', finding: 'unknown', ...Object.fromEntries(ADVANTAGE_TOPICS.map(key => [key, `Reported ${key}`])), dependency_relation_ids: [] }, { id: 'partial', finding: 'unknown' }] }
  assert.equal(discoveryDraftView(saved, input).needsRepair, false)
  const updated = updateDiscoveryItem(saved, 'claim', 'title', 'Revised')
  for (const key of ADVANTAGE_TOPICS) assert.equal(updated.items[0][key], saved.items[0][key])
  assert.deepEqual(updated.items[1], saved.items[1])
  assert.equal(isDiscoverySchema({ ...input, register_type: 'market' }), false)
})
test('advantage starts with five questions and makes all other mechanism facts progressively available', () => {
  const starting = discoverySectionFields('advantage', input.sections[0], {})
  assert.equal(starting.primary.length, 5); assert.deepEqual(starting.optional.map(entry => entry.key), ['rival_availability', 'observed_difference'])
  assert.equal(starting.showOptional, false)
  assert.equal(discoverySectionFields('advantage', input.sections[0], { observed_difference: 'Reported result' }).showOptional, true)
  const mechanisms = discoverySectionFields('advantage', input.sections[1], {})
  assert.deepEqual(mechanisms.primary.map(entry => entry.key), ['cost_advantage', 'brand_advantage', 'distribution_advantage'])
  assert.equal(mechanisms.optional.length, 10)
  assert.equal(discoverySectionFields('advantage', input.sections[1], { network_effects: 'Reported hypothesis' }).showOptional, true)
})
test('opaque advantage values and references remain raw, disable unsafe removal and allow unrelated draft edits', () => {
  for (const patch of [{ dependency_relation_ids: null }, { dependency_relation_ids: ['same', 'same'] }, { claimed_benefit: { opaque: 'keep' } }, { claimed_benefit: null }, { unexpected_detail: { original: 'keep' } }, { evidence_links: [{ id: 1, basis: 'invalid' }] }]) {
    const saved = { items: [{ id: 'claim', ...patch }] }; const view = discoveryDraftView(saved, input)
    assert.equal(view.needsRepair, true)
    for (const [key, original] of Object.entries(patch)) assert.deepEqual(updateDiscoveryItem(saved, 'claim', 'title', 'Changed').items[0][key], original)
    assert.deepEqual(view.register, saved)
  }
})
test('advantage UI keeps scoped snapshots, explicit selection and failed-refresh answer preservation', () => {
  const picker = readFileSync(new URL('../components/venture/StrategyDependencyLinks.jsx', import.meta.url), 'utf8')
  const ui = readFileSync(new URL('../components/venture/DiscoveryRegisterShell.jsx', import.meta.url), 'utf8') + readFileSync(new URL('../components/venture/discoveryKinds/AdvantageKind.jsx', import.meta.url), 'utf8')
  const review = readFileSync(new URL('../components/venture/AdvantageReview.jsx', import.meta.url), 'utf8')
  assert.match(picker, /savedSnapshot.context === context/); assert.match(picker, /\[supplied, context\]/)
  assert.match(picker, /request\.current !== controller/); assert.match(picker, /disabled \|\| loading \|\| error/)
  assert.match(picker, /dependencyInputFromComponents\(response.data\?\.components, context\)/)
  assert.doesNotMatch(picker, /apiService\.(put|post|delete)/)
  assert.match(ui, /context=\{descriptor.kind\}/); assert.match(ui, /Sources for this advantage claim/)
  assert.match(ui, /kind: 'advantage'/)
  assert.match(review, /if \(!isAdvantageReview\(review\)\)/)
  assert.doesNotMatch(review, /private_kernel|applied_concepts|JSON\.stringify/)
})
