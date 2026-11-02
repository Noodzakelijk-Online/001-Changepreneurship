import test from 'node:test'
import assert from 'node:assert/strict'
import { isScalingLifecycleReview, isScalingLifecycleResult } from './scalingLifecycleReview.js'

const source = { evidence_status: 'unlinked', linked_evidence: [] }
const rowReview = {
  status: 'needs_review', record_type: 'plan', lifecycle_phase: 'operating', transition_intent: 'maintain', transition_state: 'planned',
  scope_defined: true, decision_conditions_described: true, sequence_described: true, capacity_considered: true,
  operating_model_change_described: false, guardrails_described: true, continuity_described: false,
  reported_transition: false, observation_on: null, review_on: '2026-12-01', review_due: false, source_review: source,
  growth_rate_calculated: false, lifecycle_stage_assigned: false, transition_recommended: false,
  transition_executed: false, exit_authorized: false, outcome_verified: false,
}

test('scaling lifecycle review accepts founder-described choices and forbids automated authority', () => {
  assert.equal(isScalingLifecycleReview(rowReview), true)
  for (const key of ['growth_rate_calculated', 'lifecycle_stage_assigned', 'transition_recommended', 'transition_executed', 'exit_authorized', 'outcome_verified']) {
    assert.equal(isScalingLifecycleReview({ ...rowReview, [key]: true }), false, key)
  }
  assert.equal(isScalingLifecycleReview({ ...rowReview, reported_transition: true }), false)
  assert.equal(isScalingLifecycleReview({ ...rowReview, private_context: { framework: 'hidden' } }), false)
})

test('scaling lifecycle result has an exact safe envelope and typed relations', () => {
  const value = { kind: 'scaling_lifecycle', items: [{ id: 'change', title: 'Keep service resilient', status: 'needs_review', issues: [], field_errors: {}, next_action: 'Review the plan.',
    evidence_status: 'unlinked', linked_evidence: [], dependency_review: { status: 'not_provided', items: [] }, scaling_lifecycle_review: rowReview }],
    evaluated_on: '2026-10-14', next_item_id: 'change', malformed: false, launch_authorized: false }
  assert.equal(isScalingLifecycleResult(value), true)
  assert.equal(isScalingLifecycleResult({ ...value, launch_authorized: true }), false)
  assert.equal(isScalingLifecycleResult({ ...value, private_context: { concepts: ['growth'] } }), false)
})
