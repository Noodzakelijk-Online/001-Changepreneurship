import test from 'node:test'
import assert from 'node:assert/strict'
import { isStrategyDecisionReview } from './strategyReview.js'
const common = { id: 'row', title: 'A partial record', status: 'needs_input', issues: [], field_errors: {}, evidence_status: 'unlinked', linked_evidence: [] }
const option = { ...common, selected: true }
const condition = { ...common, intended_decision: 'unknown', reported_state: 'unknown', review_due: false }
test('strategy review validates complete typed option and condition shapes without invented validation', () => {
  assert.equal(isStrategyDecisionReview({ status: 'needs_input', selected_option_id: 'row', items: [option] }, 'options'), true)
  assert.equal(isStrategyDecisionReview({ status: 'needs_input', items: [condition] }, 'conditions'), true)
  for (const [kind, row] of [['options', option], ['conditions', condition]]) for (const key of Object.keys(row)) {
    const invalid = { ...row }; delete invalid[key]
    assert.equal(isStrategyDecisionReview({ status: 'needs_input', selected_option_id: 'row', items: [invalid] }, kind), false, `${kind}:${key}`)
  }
})
test('review refuses malformed enums, inconsistent selection and private issue injection', () => {
  for (const patch of [{ selected: false }, { evidence_status: 'validated' }, { linked_evidence: null }, { issues: ['private_method_name'] }, { field_errors: { private_method: 'hidden' } }]) assert.equal(isStrategyDecisionReview({ status: 'needs_input', selected_option_id: 'row', items: [{ ...option, ...patch }] }, 'options'), false)
  for (const patch of [{ intended_decision: 'execute' }, { reported_state: 'verified' }, { review_due: 'yes' }]) assert.equal(isStrategyDecisionReview({ status: 'needs_input', items: [{ ...condition, ...patch }] }, 'conditions'), false)
  assert.equal(isStrategyDecisionReview({ status: 'not_provided', selected_option_id: '', items: [] }, 'options'), true)
  assert.equal(isStrategyDecisionReview({ status: 'not_provided', selected_option_id: 'missing', items: [] }, 'options'), false)
})
