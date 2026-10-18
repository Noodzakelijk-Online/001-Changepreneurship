import test from 'node:test'
import assert from 'node:assert/strict'
import { TECHNOLOGY_ARCHITECTURE_AREAS, TECHNOLOGY_ARCHITECTURE_AREA_LABELS, TECHNOLOGY_ARCHITECTURE_ENUMS } from './technologyArchitectureContract.js'
import { TECHNOLOGY_ARCHITECTURE_GROUP_FIELDS, TECHNOLOGY_ARCHITECTURE_SECTIONS, TECHNOLOGY_ARCHITECTURE_SECTIONS_NL } from './technologyArchitectureCopy.js'
import { TECHNOLOGY_ARCHITECTURE_SOURCE_FIELDS, technologyArchitectureEvidenceOccurrences } from './technologyArchitectureDraft.js'
import { isTechnologyArchitectureReview } from './technologyArchitectureReview.js'

test('technology planning shows five bilingual groups and all 23 scoped prompts',()=>{
  assert.equal(TECHNOLOGY_ARCHITECTURE_AREAS.length,5)
  assert.deepEqual(Object.keys(TECHNOLOGY_ARCHITECTURE_SECTIONS),TECHNOLOGY_ARCHITECTURE_AREAS)
  assert.deepEqual(Object.keys(TECHNOLOGY_ARCHITECTURE_SECTIONS_NL),TECHNOLOGY_ARCHITECTURE_AREAS)
  assert.equal(Object.values(TECHNOLOGY_ARCHITECTURE_GROUP_FIELDS).flat().filter(key=>!key.endsWith('_state')&&!key.endsWith('_observation')&&!key.endsWith('_on')&&!key.endsWith('_evidence_links')&&key!=='reviewed_on').length,23)
  assert.equal(TECHNOLOGY_ARCHITECTURE_AREA_LABELS.data_and_integration[1],'Informatie en integratie')
  assert.equal(TECHNOLOGY_ARCHITECTURE_ENUMS.purpose_and_scope_state.planned[1],'Gepland')
})

test('scoped evidence stays bounded across reports and is counted across all areas',()=>{
  assert.equal(TECHNOLOGY_ARCHITECTURE_SOURCE_FIELDS.length,5)
  assert.equal(technologyArchitectureEvidenceOccurrences({items:[{evidence_links:[1],purpose_and_scope_evidence_links:[2,3],review_and_connections_evidence_links:[4]}]}),4)
  assert.equal(technologyArchitectureEvidenceOccurrences({items:'malformed'}),0)
})

test('technology review projection rejects unsafe approval or configuration claims',()=>{
  const row={id:'plan',title:'System plan',status:'needs_review',issues:[],field_errors:{},next_action:'Review the plan.',evidence_status:'unlinked',linked_evidence:[],dependency_review:{status:'not_provided',items:[]},technology_architecture_review:{status:'not_provided',areas:{},venture_scope:null,accountable_role:null,review_on:null,architecture_approved:false,security_or_privacy_certified:false,supplier_access_or_configuration_changed:false,technical_readiness_score_calculated:false}}
  const response={kind:'technology_architecture',items:[row],evaluated_on:'2026-09-23',next_item_id:'plan',malformed:false,launch_authorized:false}
  assert.equal(isTechnologyArchitectureReview(response),true)
  assert.equal(isTechnologyArchitectureReview({...response,items:[{...row,technology_architecture_review:{...row.technology_architecture_review,security_or_privacy_certified:true}}]}),false)
})
