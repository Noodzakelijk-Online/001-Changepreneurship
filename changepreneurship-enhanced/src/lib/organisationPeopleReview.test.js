import test from 'node:test'
import assert from 'node:assert/strict'
import { isOrganisationPeopleReview } from './organisationPeopleReview.js'
const emptySource={evidence_status:'unlinked',linked_evidence:[]}
const data={status:'needs_review',areas:{workforce_plan:{status:'planned',reported_state:'planned',observation_on:null,source_review:emptySource,individual_records_processed:false,employment_classification_made:false,automated_people_decision_made:false}},organisation_scope:'Delivery team',accountable_role:'Founder role',review_on:'2026-10-01',individual_records_processed:false,employment_classification_made:false,automated_people_decision_made:false,quantitative_people_metrics_calculated:false}
const row={id:'org',title:'Organisation plan',status:'needs_review',issues:['finding_not_established'],field_errors:{},next_action:'Review the plan.',evidence_status:'unlinked',linked_evidence:[],dependency_review:{status:'not_provided',items:[]},organisation_people_review:data}
const fixture=()=>({kind:'organisation_people',items:[structuredClone(row)],evaluated_on:'2026-09-23',next_item_id:'org',malformed:false,launch_authorized:false})

test('accepts only the bounded organization-level review shape',()=>{
  assert.equal(isOrganisationPeopleReview(fixture()),true)
  for(const mutate of [
    value=>{value.items[0].organisation_people_review.employment_classification_made=true},
    value=>{value.items[0].organisation_people_review.quantitative_people_metrics_calculated=true},
    value=>{value.items[0].organisation_people_review.areas.workforce_plan.individual_records_processed=true},
    value=>{value.items[0].organisation_people_review.areas.personnel={}},
    value=>{value.items[0].organisation_people_review.areas.workforce_plan.reported_state='approved'},
    value=>{value.launch_authorized=true},
  ]){const value=fixture();mutate(value);assert.equal(isOrganisationPeopleReview(value),false)}
})

test('rejects invalid dates and unscoped review sources',()=>{
  const invalid=fixture();invalid.evaluated_on='2026-02-31';assert.equal(isOrganisationPeopleReview(invalid),false)
  const unsafe=fixture();unsafe.items[0].organisation_people_review.areas.workforce_plan.source_review={evidence_status:'current',linked_evidence:[{id:1}]};assert.equal(isOrganisationPeopleReview(unsafe),false)
})
