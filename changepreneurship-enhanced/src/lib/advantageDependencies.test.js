import test from 'node:test'
import assert from 'node:assert/strict'
import { dependencyInputFromComponents, dependencySourceContext, strategyDependencyOptionsValid } from './strategyDependencies.js'
const row = { id: 'shared-id', type: 'informed_by', target_component_id: 'strategic_choices', target_title: 'Strategy', rationale: 'Reported strategic context', review_on: '', reviewed_basis: 'a'.repeat(64), current_basis: 'a'.repeat(64), status: 'current', issues: [] }
const advantage = { key: 'advantage_register', register_type: 'advantage', dependency_connections_writable: true, dependency_malformed_count: 0, dependency_options: [row] }
const strategy = { ...advantage, key: 'strategy_register', register_type: 'strategy', dependency_options: [{ ...row, target_component_id: 'competition_ecosystem', target_title: 'Competition' }] }
test('advantage dependencies bind the exact component, register and relation scope without a strategy fallback', () => {
  const components = [{ id: 'strategic_choices', inputs: [strategy] }, { id: 'competitive_advantage', inputs: [advantage] }]
  assert.equal(dependencyInputFromComponents(components, 'advantage'), advantage)
  assert.equal(dependencyInputFromComponents(components, 'strategy'), strategy)
  assert.equal(dependencyInputFromComponents(components, 'unknown'), null)
  assert.equal(dependencySourceContext('unknown'), null)
  assert.equal(strategyDependencyOptionsValid(strategy, 'advantage'), false)
  assert.equal(strategyDependencyOptionsValid(advantage), false)
  assert.equal(strategyDependencyOptionsValid(advantage, 'advantage'), true)
})
test('dependency refresh rejects duplicate/misplaced schemas and self-links but allows a strategy target for advantage', () => {
  assert.equal(dependencyInputFromComponents([{ id: 'competitive_advantage', inputs: [strategy] }], 'advantage'), null)
  assert.equal(dependencyInputFromComponents([{ id: 'competitive_advantage', inputs: [advantage, advantage] }], 'advantage'), null)
  assert.equal(dependencyInputFromComponents([{ id: 'competitive_advantage', inputs: [advantage] }, { id: 'competitive_advantage', inputs: [] }], 'advantage'), null)
  assert.equal(strategyDependencyOptionsValid({ ...advantage, key: 'strategy_register' }, 'advantage'), false)
  assert.equal(strategyDependencyOptionsValid({ ...advantage, dependency_options: [{ ...row, target_component_id: 'competitive_advantage' }] }, 'advantage'), false)
  assert.equal(strategyDependencyOptionsValid({ ...advantage, dependency_options: [{ ...row, type: 'conflicts_with' }] }, 'advantage'), false)
})
