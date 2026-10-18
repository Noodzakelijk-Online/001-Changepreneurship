import test from 'node:test'
import assert from 'node:assert/strict'
import { isPerformanceLearningReview, isPerformanceLearningResult } from './performanceLearningReview.js'

const valid = {
  status:'needs_review', purpose_defined:true, measure_defined:true, reported_observation:false,
  observation_on:null, review_on:null, source_review:{ evidence_status:'unlinked', linked_evidence:[] },
  causality_established:false, impact_verified:false, individual_performance_assessed:false, decision_authorized:false,
}

test('performance review accepts a descriptive venture-level summary with explicit boundaries', () => {
  assert.equal(isPerformanceLearningReview(valid), true)
})

test('performance review rejects causal, impact, person-performance and authorization claims', () => {
  for (const key of ['causality_established','impact_verified','individual_performance_assessed','decision_authorized']) {
    assert.equal(isPerformanceLearningReview({ ...valid, [key]:true }), false, key)
  }
})

test('performance review rejects malformed status, dates and source structure', () => {
  assert.equal(isPerformanceLearningReview({ ...valid, status:'successful' }), false)
  assert.equal(isPerformanceLearningReview({ ...valid, observation_on:'tomorrow' }), false)
  assert.equal(isPerformanceLearningReview({ ...valid, source_review:{ evidence_status:'current', linked_evidence:{} } }), false)
  assert.equal(isPerformanceLearningReview({ ...valid, extra:true }), false)
})

test('complete result projection rejects malformed issue and dependency rows before rendering', () => {
  const result = { kind:'performance_learning', evaluated_on:'2026-10-14', next_item_id:'measure', malformed:false, launch_authorized:false,
    items:[{ id:'measure', title:'Pilot', status:'needs_review', issues:[], field_errors:{}, next_action:'Review the report.',
      evidence_status:'unlinked', linked_evidence:[], dependency_review:{status:'not_provided',items:[]}, performance_learning_review:valid }] }
  assert.equal(isPerformanceLearningResult(result), true)
  assert.equal(isPerformanceLearningResult({ ...result, items:[{ ...result.items[0], issues:'unsafe' }] }), false)
})
