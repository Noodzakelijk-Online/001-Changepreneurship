import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { discoveryDraftView, discoverySectionFields, isDiscoverySchema, updateDiscoveryItem } from './discoveryDraft.js'
const topics = ['strategic_intent', 'target_market', 'beachhead_segment', 'geographic_scope', 'product_scope', 'customer_scope', 'position_in_value_chain', 'competitive_strategy', 'growth_strategy', 'market_entry_strategy', 'build_buy_or_partner_choices', 'make_or_buy_choices', 'vertical_integration_choices', 'resource_allocation', 'strategic_priorities', 'sequencing', 'strategic_trade_offs', 'strategic_options', 'contingencies', 'pivot_triggers', 'abandonment_conditions', 'strategic_roadmap']
const specials = { decision_options: 'decision_options', decision_conditions: 'decision_conditions', selected_option_id: 'decision_selection', dependency_relation_ids: 'component_relation_links' }
const input = { register_type: 'strategy', sections: [{ key: 'intent_and_scope', label: 'Intent', fields: [...['title', 'decision_owner', 'decision_question', 'will_not_do', ...topics].map(key => ({ key, label: key, kind: 'text' })), ...Object.entries(specials).map(([key, kind]) => ({ key, kind, label: key }))] }] }
test('strategy retains all 22 original topics and binds special fields only to its own register', () => {
  assert.equal(topics.length, 22); assert.equal(isDiscoverySchema(input), true)
  assert.equal(isDiscoverySchema({ ...input, register_type: 'environment' }), false)
  const saved = { original: { keep: true }, items: [{ id: 'one', ...Object.fromEntries(topics.map(key => [key, key])), decision_options: [{ id: 'partial' }], selected_option_id: '', decision_conditions: [], dependency_relation_ids: [] }, { id: 'unfinished' }] }
  assert.equal(discoveryDraftView(saved, input).needsRepair, false)
  const changed = updateDiscoveryItem(saved, 'one', 'title', 'Choice')
  for (const key of topics) assert.equal(changed.items[0][key], key)
  assert.deepEqual(changed.items[1], saved.items[1]); assert.deepEqual(changed.original, saved.original)
})
test('nested opaque strategy data and selection are retained and block unsafe parent removal', () => {
  for (const [field, value] of [['decision_options', [{ id: 'a', private_legacy: 'keep' }]], ['decision_conditions', [{ id: 'a', evidence_links: null }]], ['selected_option_id', { original: 'keep' }], ['dependency_relation_ids', ['same', 'same']]]) {
    const saved = { items: [{ id: 'account', [field]: value }] }; const view = discoveryDraftView(saved, input)
    assert.equal(view.needsRepair, true); assert.deepEqual(view.items[0][field], value)
    assert.deepEqual(updateDiscoveryItem(saved, 'account', 'title', 'Edited').items[0][field], value)
  }
})
test('strategy scope details disclose six optional boundaries and open answered fields', () => {
  const split = discoverySectionFields('strategy', input.sections[0], {})
  assert.equal(split.optional.length, 6); assert.equal(split.showOptional, false)
  assert.equal(discoverySectionFields('strategy', input.sections[0], { target_market: 'Public service' }).showOptional, true)
  assert.equal(split.primary.length + split.optional.length, input.sections[0].fields.length)
})
test('strategy integration preserves explicit selection, per-row source isolation and bounded refresh authority', () => {
  const ui = readFileSync(new URL('../components/venture/LegacyVentureDiscovery.jsx', import.meta.url), 'utf8')
  const editor = readFileSync(new URL('../components/venture/StrategyDecisionEditor.jsx', import.meta.url), 'utf8')
  const links = readFileSync(new URL('../components/venture/StrategyDependencyLinks.jsx', import.meta.url), 'utf8')
  assert.match(ui, /strategyEvidenceCount\(register\) > 1000/); assert.match(ui, /created\.selected_option_id = ''/)
  assert.match(ui, /disabled=\{needsRepair\}/); assert.match(ui, /input=\{input\}/)
  assert.match(editor, /key=\{`option-sources-\$\{selected\.id\}`\}/); assert.match(editor, /key=\{`condition-sources-\$\{selected\.id\}`\}/)
  assert.match(editor, /selected\.id === selectedOptionId/); assert.match(editor, /maxLength=\{2000\}/)
  assert.match(links, /request\.current !== controller/); assert.match(links, /dependencyInputFromComponents\(response.data\?\.components, context\)/)
  assert.doesNotMatch(links, /apiService\.(put|post|delete)/)
})
