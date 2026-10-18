import test from 'node:test'
import assert from 'node:assert/strict'
import { isQualityManagementReview } from './qualityManagementReview.js'

const evidence = { evidence_status:'unlinked', linked_evidence:[] }
const quality = { status:'needs_review', areas:{assurance:{status:'planned',reported_state:'planned',observation_on:null,source_review:evidence,execution_authorized:false,certification_claimed:false}},
  quality_scope:'Release process', accountable_owner:'Founder', observed_areas:[], quality_management_system_certified:false, requirements_confirmed:false, approval_or_release_authorized:false }
const row = { id:'quality', title:'Release checks', status:'needs_review', issues:['finding_not_established'], field_errors:{}, next_action:'Describe the next quality check.', evidence_status:'unlinked', linked_evidence:[], dependency_review:{status:'not_provided',items:[]}, quality_management_review:quality }
const fixture = () => ({kind:'quality_management',items:[structuredClone(row)],evaluated_on:'2026-09-23',next_item_id:'quality',malformed:false,launch_authorized:false})

test('accepts only the bounded non-certifying quality review shape', () => {
  assert.equal(isQualityManagementReview(fixture()), true)
  for (const mutate of [
    value => { value.items[0].quality_management_review.areas.assurance.approval = true },
    value => { value.items[0].quality_management_review.areas.assurance.execution_authorized = true },
    value => { value.items[0].quality_management_review.quality_management_system_certified = true },
    value => { value.items[0].quality_management_review.areas.unlisted = {} },
    value => { value.items[0].quality_management_review.areas.assurance.reported_state = 'approved' },
    value => { value.launch_authorized = true },
    value => { value.kind = 'supply_chain' },
  ]) { const value=fixture(); mutate(value); assert.equal(isQualityManagementReview(value),false) }
})

test('validates each quality area source independently and rejects malformed dates or source metadata', () => {
  const value=fixture()
  value.items[0].quality_management_review.areas.assurance.source_review={evidence_status:'current',linked_evidence:[{
    id:1,basis:'a'.repeat(64),description:'Peer review record',strength:'DIRECT',condition:'current',collected_at:'2026-09-01',stale_at:'2027-09-01T00:00:00Z'}]}
  assert.equal(isQualityManagementReview(value),true)
  value.items[0].quality_management_review.areas.assurance.source_review.linked_evidence[0].strength='INFERENCE'
  assert.equal(isQualityManagementReview(value),false)
  const invalid=fixture(); invalid.evaluated_on='2026-02-31'; assert.equal(isQualityManagementReview(invalid),false)
})
