import test from 'node:test'
import assert from 'node:assert/strict'
import { isRiskControlReview, isRiskControlResult } from './riskControlReview.js'

const valid = {
  status:'needs_review', risk_defined:true, consequences_described:true, controls_described:false,
  response_described:false, reported_observation:false, review_due:false, observation_on:null, review_on:null,
  source_review:{evidence_status:'unlinked',linked_evidence:[]}, risk_score_calculated:false,
  control_effectiveness_verified:false, compliance_determined:false, risk_acceptance_authorized:false,
}

test('risk review accepts a scoped descriptive summary with human-decision boundaries', () => {
  assert.equal(isRiskControlReview(valid), true)
})

test('risk review rejects score, control, compliance and acceptance claims', () => {
  for (const key of ['risk_score_calculated','control_effectiveness_verified','compliance_determined','risk_acceptance_authorized']) {
    assert.equal(isRiskControlReview({...valid,[key]:true}), false, key)
  }
})

test('risk review rejects malformed status, dates, source and extra properties', () => {
  assert.equal(isRiskControlReview({...valid,status:'low_risk'}), false)
  assert.equal(isRiskControlReview({...valid,review_on:'next month'}), false)
  assert.equal(isRiskControlReview({...valid,source_review:{evidence_status:'current',linked_evidence:{}}}), false)
  assert.equal(isRiskControlReview({...valid,unexpected:true}), false)
})

test('complete result projection rejects malformed rows before rendering', () => {
  const result = {kind:'risk_control_audit',evaluated_on:'2026-10-14',next_item_id:'risk',malformed:false,launch_authorized:false,
    items:[{id:'risk',title:'Supplier pause',status:'needs_review',issues:[],field_errors:{},next_action:'Review the fallback.',
      evidence_status:'unlinked',linked_evidence:[],dependency_review:{status:'not_provided',items:[]},risk_control_review:valid}]}
  assert.equal(isRiskControlResult(result), true)
  assert.equal(isRiskControlResult({...result,items:[{...result.items[0],issues:'unsafe'}]}), false)
})
