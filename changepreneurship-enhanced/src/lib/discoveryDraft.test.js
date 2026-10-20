import test from 'node:test'
import assert from 'node:assert/strict'
import { discoveryDraftView, discoverySectionFields, isDiscoverySchema, isProblemOptions, updateDiscoveryItem } from './discoveryDraft.js'

const businessTopics = ['value_creation_logic', 'value_delivery_logic', 'value_capture_logic', 'customer_relationships', 'key_activities', 'key_resources', 'key_partners', 'channels', 'cost_structure', 'revenue_or_funding_streams', 'platform_sides', 'network_effects', 'cross_subsidisation', 'marketplace_mechanics', 'partner_incentives', 'transaction_structure', 'resource_flows', 'information_flows', 'money_flows', 'risk_allocation', 'business_model_dependencies']
const businessInput = { register_type: 'business_model', sections: [{ key: 'exchanges_and_platforms', label: 'Exchanges', fields: [
  ...businessTopics.map(key => ({ key, label: key, kind: 'text' })), { key: 'exchange_flows', label: 'Individual exchanges', kind: 'exchange_flows' },
] }] }

test('growth and transition register supports founder answers and canonical component relations only', () => {
  const input = { register_type: 'scaling_lifecycle', sections: [{ key: 'direction', label: 'Direction', fields: [
    { key: 'title', label: 'Working name', kind: 'text' },
    { key: 'transition_intent', label: 'Direction', kind: 'select', options: [{ value: 'grow', label: 'Grow' }] },
    { key: 'dependency_relation_ids', label: 'Related components', kind: 'component_relation_links' },
  ] }] }
  assert.equal(isDiscoverySchema(input), true)
  assert.equal(isDiscoverySchema({ ...input, register_type: 'problem' }), false)
  const saved = { items: [{ id: 'plan', title: 'Maintain access', transition_intent: 'grow', dependency_relation_ids: ['relation-1'] }] }
  assert.equal(discoveryDraftView(saved, input).needsRepair, false)
  assert.deepEqual(updateDiscoveryItem(saved, 'plan', 'title', 'Edited').items[0].dependency_relation_ids, ['relation-1'])
})

test('legal obligations keep applicability human-declared and preserve the canonical component link', () => {
  const input = { register_type: 'legal_compliance', sections: [{ key: 'scope', label: 'Scope', fields: [
    { key: 'requirement_area', label: 'Area', kind: 'select', options: [{ value: 'permits_and_sector_rules', label: 'Permits' }] },
    { key: 'declared_applicability', label: 'Human applicability', kind: 'select', options: [{ value: 'unknown', label: 'Unknown' }] },
    { key: 'dependency_relation_ids', label: 'Related components', kind: 'component_relation_links' },
  ] }] }
  assert.equal(isDiscoverySchema(input), true)
  assert.equal(isDiscoverySchema({ ...input, register_type: 'problem' }), false)
  const saved = { items: [{ id: 'permit-question', requirement_area: 'permits_and_sector_rules', declared_applicability: 'unknown', dependency_relation_ids: ['relation-1'] }] }
  assert.equal(discoveryDraftView(saved, input).needsRepair, false)
  assert.deepEqual(updateDiscoveryItem(saved, 'permit-question', 'requirement_area', 'permits_and_sector_rules').items[0].dependency_relation_ids, ['relation-1'])
})

test('business model exposes all 21 topics and recognizes nested flows only in its own schema', () => {
  assert.equal(businessTopics.length, 21)
  assert.equal(isDiscoverySchema(businessInput), true)
  assert.equal(isDiscoverySchema({ ...businessInput, register_type: 'offering' }), false)
  assert.equal(isDiscoverySchema({ ...businessInput, sections: [{ key: 'bad', label: 'Bad', fields: [{ key: 'other', label: 'Other', kind: 'exchange_flows' }] }] }), false)
  const saved = { items: [{ id: 'model', ...Object.fromEntries(businessTopics.map(key => [key, `Reported ${key}`])), exchange_flows: [{ id: 'draft' }] }, { id: 'partial', title: 'Unfinished' }] }
  assert.equal(discoveryDraftView(saved, businessInput).needsRepair, false)
  const edited = updateDiscoveryItem(saved, 'model', 'value_creation_logic', 'Edited')
  for (const key of businessTopics.slice(1)) assert.equal(edited.items[0][key], saved.items[0][key])
  assert.deepEqual(edited.items[1], saved.items[1])
  assert.deepEqual(edited.items[0].exchange_flows, saved.items[0].exchange_flows)
})

test('malformed nested exchanges and offering references survive unrelated model edits without normalization', () => {
  for (const exchange_flows of [null, 'legacy', {}, [null], [{ id: 'same' }, { id: 'same' }], [{ id: 'flow', unknown: 'keep' }]]) {
    const saved = { items: [{ id: 'model', title: 'Original', exchange_flows, offering_links: [{ id: 'old', basis: 'invalid' }] }] }
    const view = discoveryDraftView(saved, businessInput)
    assert.equal(view.needsRepair, true)
    assert.deepEqual(view.items[0].exchange_flows, exchange_flows)
    assert.equal(view.invalidLinkFields.get('model').has('offering_links'), true)
    const edited = updateDiscoveryItem(saved, 'model', 'title', 'Edited')
    assert.deepEqual(edited.items[0].exchange_flows, exchange_flows)
    assert.deepEqual(edited.items[0].offering_links, saved.items[0].offering_links)
  }
})

test('only three platform-specific questions are optional and answered platform facts auto-open', () => {
  const section = businessInput.sections[0]
  const parts = discoverySectionFields('business_model', section, {})
  assert.deepEqual(parts.optional.map(field => field.key), ['platform_sides', 'network_effects', 'marketplace_mechanics'])
  assert.equal(parts.showOptional, false)
  for (const key of ['partner_incentives', 'cross_subsidisation', 'exchange_flows']) assert.ok(parts.primary.some(field => field.key === key))
  for (const field of parts.optional) assert.equal(discoverySectionFields('business_model', section, { [field.key]: 'Saved answer' }).showOptional, true)
  assert.equal(parts.primary.length + parts.optional.length, section.fields.length)
})

const input = { register_type: 'problem', sections: [{ key: 'situation', label: 'Situation', fields: [
  { key: 'title', label: 'Title', kind: 'text' },
  { key: 'finding', label: 'Finding', kind: 'select', options: [{ value: 'unknown', label: 'Not yet assessed' }] },
] }] }
test('discovery schemas reject unusable fields without treating arbitrary objects as form controls', () => {
  assert.equal(isDiscoverySchema(input), true)
  for (const value of [null, {}, { ...input, register_type: 'other' }, { ...input, sections: [{}] },
    { ...input, sections: [{ ...input.sections[0], fields: [{ key: 'a', label: 'A', kind: 'select' }] }] }]) assert.equal(isDiscoverySchema(value), false)
})
test('malformed saved details remain in the original draft while a separate projection is usable', () => {
  const saved = { items: [{ id: 'p1', title: 12, finding: 'future_value', evidence_links: [{ id: 12, basis: 'invalid' }], unknown: { keep: true } },
    { id: 'p2', title: 'Second', finding: 'unknown' }, null] }
  const before = structuredClone(saved)
  const view = discoveryDraftView(saved, input)
  assert.equal(view.needsRepair, true)
  assert.equal(view.items.length, 2)
  assert.equal(view.items[0].title, '')
  const edited = updateDiscoveryItem(view.register, 'p1', 'title', 'Changed')
  assert.deepEqual(edited.items[0].unknown, { keep: true })
  assert.equal(edited.items[0].finding, 'future_value')
  assert.deepEqual(edited.items[0].evidence_links, saved.items[0].evidence_links)
  assert.equal(edited.items[2], null)
  assert.deepEqual(saved, before)
})
test('empty initial and legacy registers do not fabricate observations', () => {
  assert.deepEqual(discoveryDraftView(undefined, input).items, [])
  assert.equal(discoveryDraftView({ items: 'old' }, input).needsRepair, true)
  assert.equal(discoveryDraftView('old string', input).needsRepair, true)
  assert.equal(discoveryDraftView(null, input).needsRepair, true)
  assert.equal(discoveryDraftView({ items: null }, input).needsRepair, true)
  assert.equal(discoveryDraftView({}, input).needsRepair, true)
})
test('problem choices require stable identities and content versions without duplicate options', () => {
  const option = { id: 'p1', basis: 'a'.repeat(64), title: 'Problem', status: 'needs_review' }
  assert.equal(isProblemOptions([option]), true)
  assert.equal(isProblemOptions([option, option]), false)
  assert.equal(isProblemOptions([{ ...option, basis: 'old' }]), false)
  assert.equal(isProblemOptions(null), false)
})

test('ambiguous identities are flagged and editing never overwrites hidden duplicate records', () => {
  const saved = { items: [{ id: 'same', title: 'First' }, { id: 'same', title: 'Second' }, { id: 'other', title: 'Other' }] }
  const view = discoveryDraftView(saved, input)
  assert.equal(view.ambiguousIds.has('same'), true)
  assert.equal(view.ambiguousIds.has('other'), false)
  assert.equal(view.needsRepair, true)
  const edited = updateDiscoveryItem(saved, 'same', 'title', 'Edited')
  assert.equal(edited.items[0].title, 'Edited')
  assert.deepEqual(edited.items[1], saved.items[1])
  assert.equal(saved.items[0].title, 'First')
})

test('malformed or duplicate links are flagged per field without changing original data', () => {
  const link = { id: 1, basis: 'a'.repeat(64) }
  for (const values of [[link, { id: 2, basis: 'broken' }], [link, link], [link, { ...link, extra: 'preserve' }], 'legacy', null]) {
    const saved = { items: [{ id: 'p', title: 'Original', evidence_links: values, problem_links: [] }] }
    const original = structuredClone(saved)
    const view = discoveryDraftView(saved, input)
    assert.equal(view.invalidLinkFields.get('p').has('evidence_links'), true)
    assert.equal(view.invalidLinkFields.get('p').has('problem_links'), false)
    const edited = updateDiscoveryItem(saved, 'p', 'title', 'Edited')
    assert.deepEqual(edited.items[0].evidence_links, original.items[0].evidence_links)
    assert.deepEqual(saved, original)
  }
})

test('offering register schemas and malformed promise links retain partial drafts safely', () => {
  const offering = { ...input, register_type: 'offering' }
  assert.equal(isDiscoverySchema(offering), true)
  const link = { id: 'promise', basis: 'a'.repeat(64) }
  for (const links of [null, 'legacy', [link, link], [link, { id: 'bad', basis: 'old' }]]) {
    const saved = { items: [{ id: 'o', title: 'Offering', value_links: links, private_legacy: { keep: true } }, { id: 'partial', title: 'Incomplete' }] }
    const view = discoveryDraftView(saved, offering)
    assert.equal(view.invalidLinkFields.get('o').has('value_links'), true)
    const edited = updateDiscoveryItem(saved, 'o', 'title', 'Edited')
    assert.deepEqual(edited.items[0].value_links, links)
    assert.deepEqual(edited.items[0].private_legacy, saved.items[0].private_legacy)
    assert.deepEqual(edited.items[1], saved.items[1])
  }
})

test('offering formats disclose progressively without hiding recorded answers or dropping fields', () => {
  const keys = ['title', 'products', 'services', 'platforms', 'experiences', 'content', 'marketplaces', 'memberships', 'licences', 'data_products', 'physical_products', 'digital_products', 'hybrid_offerings']
  const section = { key: 'offering_shapes', fields: keys.map(key => ({ key, label: key, kind: 'text' })) }
  const empty = discoverySectionFields('offering', section, { title: 'First', platforms: ' ' })
  assert.deepEqual(empty.primary.map(field => field.key), ['title', 'products', 'services'])
  assert.equal(empty.optional.length, 10)
  assert.equal(empty.showOptional, false)
  assert.deepEqual([...empty.primary, ...empty.optional], section.fields)
  for (const key of keys.slice(3)) assert.equal(discoverySectionFields('offering', section, { [key]: 'Saved fact' }).showOptional, true, key)
  const unrelated = discoverySectionFields('value', section, {})
  assert.deepEqual(unrelated.primary, section.fields)
  assert.deepEqual(unrelated.optional, [])
  assert.equal(unrelated.showOptional, false)
})

test('scoped technology architecture inputs are accepted while unknown evidence kinds fail closed',()=>{
  const tech={register_type:'technology_architecture',sections:[{key:'data_and_integration',label:'Information and integration',fields:[
    {key:'system_integrations',label:'Systems that need to connect',kind:'text'},
    {key:'data_and_integration_state',label:'Reported state',kind:'select',options:[{value:'unknown',label:'Unknown'},{value:'planned',label:'Planned'}]},
    {key:'data_and_integration_on',label:'Report date',kind:'date'},
    {key:'data_and_integration_evidence_links',label:'Sources',kind:'scoped_evidence_links'},
    {key:'dependency_relation_ids',label:'Existing connections',kind:'component_relation_links'},
  ]}]}
  assert.equal(isDiscoverySchema(tech),true)
  assert.equal(isDiscoverySchema({...tech,sections:[{...tech.sections[0],fields:[{key:'other',label:'Other',kind:'scoped_evidence_links'}]}]}),false)
  const link={id:8,basis:'a'.repeat(64)}
  const saved={items:[{id:'system-plan',system_integrations:'Partner service',data_and_integration_evidence_links:[link],dependency_relation_ids:['relation-1']}]}
  const view=discoveryDraftView(saved,tech)
  assert.equal(view.needsRepair,false)
  assert.deepEqual(view.items[0].data_and_integration_evidence_links,[link])
})

test('scoped data and knowledge inputs preserve only the declared source and relation fields',()=>{
  const data={register_type:'data_knowledge',sections:[{key:'quality_and_traceability',label:'Quality and traceability',fields:[
    {key:'data_lineage',label:'Source and transformation trail',kind:'text'},
    {key:'quality_and_traceability_state',label:'Reported state',kind:'select',options:[{value:'unknown',label:'Unknown'},{value:'planned',label:'Planned'}]},
    {key:'quality_and_traceability_on',label:'Report date',kind:'date'},
    {key:'quality_and_traceability_evidence_links',label:'Sources',kind:'scoped_evidence_links'},
    {key:'dependency_relation_ids',label:'Existing connections',kind:'component_relation_links'},
  ]}]}
  assert.equal(isDiscoverySchema(data),true)
  assert.equal(isDiscoverySchema({...data,sections:[{...data.sections[0],fields:[{key:'private_records',label:'Private records',kind:'scoped_evidence_links'}]}]}),false)
  const link={id:19,basis:'b'.repeat(64)}
  const saved={items:[{id:'information-plan',data_lineage:'Aggregated service log',quality_and_traceability_evidence_links:[link],dependency_relation_ids:['relation-2']}]}
  const view=discoveryDraftView(saved,data)
  assert.equal(view.needsRepair,false)
  assert.deepEqual(view.items[0].quality_and_traceability_evidence_links,[link])
})

test('impact review schema preserves its typed dates, evidence and component relations',()=>{
  const impact={register_type:'ethics_impact_sustainability',sections:[{key:'people_and_effects',label:'People and effects',fields:[
    {key:'affected_groups',label:'Who may be affected?',kind:'text'},
    {key:'observed_on',label:'Report date',kind:'date'},
    {key:'dependency_relation_ids',label:'Related venture components',kind:'component_relation_links'},
  ]}]}
  assert.equal(isDiscoverySchema(impact),true)
  assert.equal(isDiscoverySchema({...impact,sections:[{...impact.sections[0],fields:[{key:'private_frameworks',label:'Frameworks',kind:'scoped_evidence_links'}]}]}),false)
  const link={id:21,basis:'c'.repeat(64)}
  const saved={items:[{id:'access-concern',affected_groups:'Potential users',observed_on:'2026-10-10',evidence_links:[link],dependency_relation_ids:['relation-3']}]}
  const view=discoveryDraftView(saved,impact)
  assert.equal(view.needsRepair,false)
  assert.deepEqual(view.items[0].evidence_links,[link])
  assert.deepEqual(view.items[0].dependency_relation_ids,['relation-3'])
})
