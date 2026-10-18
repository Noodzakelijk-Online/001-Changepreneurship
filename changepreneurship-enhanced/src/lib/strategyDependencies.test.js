import test from 'node:test'
import assert from 'node:assert/strict'
import { dependencyInputFromComponents, dependencySourceContext, isStrategyDependencyReview, strategyDependencyOptionsValid, strategyRelationIdsValid, toggleStrategyDependency } from './strategyDependencies.js'
const row = { id: 'link', type: 'depends_on', target_component_id: 'market_demand', target_title: 'Market', rationale: 'A declared dependency', review_on: '', reviewed_basis: 'a'.repeat(64), current_basis: 'a'.repeat(64), status: 'current', issues: [] }
const input = { key: 'strategy_register', register_type: 'strategy', dependency_connections_writable: true, dependency_malformed_count: 0, dependency_options: [row] }
test('dependency snapshot requires complete canonical rows and scoped metadata', () => {
  assert.equal(strategyDependencyOptionsValid(input), true)
  for (const key of Object.keys(row)) { const incomplete = { ...row }; delete incomplete[key]; assert.equal(strategyDependencyOptionsValid({ ...input, dependency_options: [incomplete] }), false, key) }
  for (const patch of [{ register_type: 'market' }, { dependency_connections_writable: null }, { dependency_malformed_count: -1 }, { dependency_options: [row, row] }]) assert.equal(strategyDependencyOptionsValid({ ...input, ...patch }), false)
  assert.equal(strategyDependencyOptionsValid({ ...input, dependency_options: [{ ...row, current_basis: 'b'.repeat(64) }] }), false)
})
test('governance decisions receive only their existing canonical component relation register', () => {
  assert.deepEqual(dependencySourceContext('governance_decisions'), {
    component: 'governance_decisions', register: 'governance_decisions_register',
  })
  const options = { ...input, key: 'governance_decisions_register', register_type: 'governance_decisions' }
  assert.deepEqual(dependencyInputFromComponents([{ id: 'governance_decisions', inputs: [options] }], 'governance_decisions'), options)
  assert.equal(dependencyInputFromComponents([{ id: 'governance_decisions', inputs: [input] }], 'governance_decisions'), null)
})
test('ownership records connect through their existing canonical component relation register', () => {
  assert.deepEqual(dependencySourceContext('ownership_rights'), {
    component: 'ownership_rights', register: 'ownership_rights_register',
  })
  const options = { ...input, key: 'ownership_rights_register', register_type: 'ownership_rights' }
  assert.deepEqual(dependencyInputFromComponents([{ id: 'ownership_rights', inputs: [options] }], 'ownership_rights'), options)
})

test('physical footprint records connect through their canonical component register', () => {
  assert.deepEqual(dependencySourceContext('physical_footprint'), { component: 'physical_footprint', register: 'physical_footprint_register' })
  const options = { ...input, key: 'physical_footprint_register', register_type: 'physical_footprint' }
  assert.deepEqual(dependencyInputFromComponents([{ id: 'physical_footprint', inputs: [options] }], 'physical_footprint'), options)
})
test('growth and transition records connect through their canonical component register', () => {
  assert.deepEqual(dependencySourceContext('scaling_lifecycle'), { component: 'scaling_lifecycle', register: 'scaling_lifecycle_register' })
  const options = { ...input, key: 'scaling_lifecycle_register', register_type: 'scaling_lifecycle' }
  assert.deepEqual(dependencyInputFromComponents([{ id: 'scaling_lifecycle', inputs: [options] }], 'scaling_lifecycle'), options)
  assert.equal(dependencyInputFromComponents([{ id: 'scaling_lifecycle', inputs: [input] }], 'scaling_lifecycle'), null)
})
test('legal obligation records connect through their canonical component register', () => {
  assert.deepEqual(dependencySourceContext('legal_compliance'), { component: 'legal_compliance', register: 'legal_compliance_register' })
  const options = { ...input, key: 'legal_compliance_register', register_type: 'legal_compliance' }
  assert.deepEqual(dependencyInputFromComponents([{ id: 'legal_compliance', inputs: [options] }], 'legal_compliance'), options)
  assert.equal(dependencyInputFromComponents([{ id: 'legal_compliance', inputs: [input] }], 'legal_compliance'), null)
})
test('impact review records connect through their canonical component register', () => {
  assert.deepEqual(dependencySourceContext('ethics_impact_sustainability'), { component: 'ethics_impact_sustainability', register: 'ethics_impact_register' })
  const options = { ...input, key: 'ethics_impact_register', register_type: 'ethics_impact_sustainability' }
  assert.deepEqual(dependencyInputFromComponents([{ id: 'ethics_impact_sustainability', inputs: [options] }], 'ethics_impact_sustainability'), options)
  assert.equal(dependencyInputFromComponents([{ id: 'ethics_impact_sustainability', inputs: [input] }], 'ethics_impact_sustainability'), null)
})
test('industry specialist questions connect through their canonical component register', () => {
  assert.deepEqual(dependencySourceContext('industry_modules'), { component: 'industry_modules', register: 'industry_modules_register' })
  const options = { ...input, key: 'industry_modules_register', register_type: 'industry_modules' }
  assert.deepEqual(dependencyInputFromComponents([{ id: 'industry_modules', inputs: [options] }], 'industry_modules'), options)
  assert.equal(dependencyInputFromComponents([{ id: 'industry_modules', inputs: [input] }], 'industry_modules'), null)
})
test('unavailable canonical target stays inspectable without fabricating a target title or acknowledgment', () => {
  const unavailable = { ...row, target_title: null, current_basis: null, status: 'needs_review', issues: ['target_unavailable'] }
  assert.equal(strategyDependencyOptionsValid({ ...input, dependency_options: [unavailable] }), true)
  assert.equal(strategyDependencyOptionsValid({ ...input, dependency_options: [{ ...unavailable, issues: [] }] }), false)
})
test('dependency selections preserve raw malformed values and require deliberate removal of absent references', () => {
  for (const raw of [null, {}, ['a', 'a'], [1]]) { assert.equal(strategyRelationIdsValid(raw), false); assert.equal(toggleStrategyDependency(raw, 'a', false), raw) }
  assert.deepEqual(toggleStrategyDependency(['unavailable'], 'new', true), ['unavailable', 'new'])
  assert.deepEqual(toggleStrategyDependency(['unavailable'], 'unavailable', false), [])
  assert.equal(strategyRelationIdsValid(Array.from({ length: 51 }, (_, i) => `r${i}`)), false)
})
test('dependency review distinguishes missing references from current canonical relations', () => {
  const review = { status: 'needs_review', items: [{ id: 'gone', type: null, target_component_id: null, target_title: null, status: 'unavailable', issues: ['dependency_unavailable'] }] }
  assert.equal(isStrategyDependencyReview(review), true)
  assert.equal(isStrategyDependencyReview({ ...review, items: [{ ...review.items[0], target_component_id: 'invented' }] }), false)
  assert.equal(isStrategyDependencyReview({ status: 'not_provided', items: [] }), true)
  assert.equal(isStrategyDependencyReview({ ...review, status: 'not_provided' }), false)
  for (const patch of [{ issues: ['target_changed'] }, { type: 'conflicts_with' }, { target_title: null }]) assert.equal(isStrategyDependencyReview({ status: 'needs_review', items: [{ ...row, ...patch }] }), false)
  assert.equal(strategyDependencyOptionsValid({ ...input, dependency_options: [{ ...row, type: 'conflicts_with' }] }), false)
  assert.equal(isStrategyDependencyReview({ status: 'needs_review', items: [{ ...row, type: 'conflicts_with', status: 'needs_review', issues: ['reported_conflict'] }] }), true)
})
