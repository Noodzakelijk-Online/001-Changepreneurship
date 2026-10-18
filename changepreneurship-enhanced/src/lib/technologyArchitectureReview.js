import { TECHNOLOGY_ARCHITECTURE_AREAS } from './technologyArchitectureContract.js'
import { EVIDENCE_STATUSES, isEvidenceRecords } from './sourceRecords.js'
import { isStrategyDependencyReview } from './strategyDependencies.js'
const object=value=>value!==null&&typeof value==='object'&&!Array.isArray(value)
const exact=(value,keys)=>object(value)&&Object.keys(value).length===keys.length&&keys.every(key=>Object.hasOwn(value,key))
const date=value=>value===null||typeof value==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(value)&&!Number.isNaN(Date.parse(`${value}T00:00:00Z`))
const evidence=value=>exact(value,['evidence_status','linked_evidence'])&&EVIDENCE_STATUSES.includes(value.evidence_status)&&isEvidenceRecords(value.linked_evidence,20)
  &&(value.evidence_status==='unlinked'?value.linked_evidence.length===0:value.evidence_status==='unavailable'?true:value.linked_evidence.length>0)
const states=new Set(['unknown','planned','reported_in_place','needs_change','mixed','not_applicable'])
const area=value=>exact(value,['status','reported_state','observation_on','source_review','architecture_approved','security_or_privacy_certified','supplier_access_or_configuration_changed'])
  &&['planned','needs_review'].includes(value.status)&&states.has(value.reported_state)&&date(value.observation_on)&&evidence(value.source_review)
  &&value.architecture_approved===false&&value.security_or_privacy_certified===false&&value.supplier_access_or_configuration_changed===false
const review=value=>exact(value,['status','areas','venture_scope','accountable_role','review_on','architecture_approved','security_or_privacy_certified','supplier_access_or_configuration_changed','technical_readiness_score_calculated'])
  &&['not_provided','needs_input','needs_review'].includes(value.status)&&object(value.areas)&&Object.keys(value.areas).every(key=>TECHNOLOGY_ARCHITECTURE_AREAS.includes(key)&&area(value.areas[key]))
  &&(value.venture_scope===null||typeof value.venture_scope==='string')&&(value.accountable_role===null||typeof value.accountable_role==='string')&&date(value.review_on)
  &&value.architecture_approved===false&&value.security_or_privacy_certified===false&&value.supplier_access_or_configuration_changed===false&&value.technical_readiness_score_calculated===false
export function isTechnologyArchitectureReview(value){
  const wrapper=['kind','items','evaluated_on','next_item_id','malformed','launch_authorized'],keys=['id','title','status','issues','field_errors','next_action','evidence_status','linked_evidence','dependency_review','technology_architecture_review']
  return exact(value,wrapper)&&value.kind==='technology_architecture'&&date(value.evaluated_on)&&value.malformed===false&&value.launch_authorized===false&&Array.isArray(value.items)&&value.items.length<=50
    &&new Set(value.items.map(row=>row?.id)).size===value.items.length&&(value.next_item_id===null||value.items.some(row=>row.id===value.next_item_id))
    &&value.items.every(row=>exact(row,keys)&&typeof row.id==='string'&&typeof row.title==='string'&&['needs_input','needs_review'].includes(row.status)&&typeof row.next_action==='string'
      &&Array.isArray(row.issues)&&row.issues.every(issue=>typeof issue==='string')&&object(row.field_errors)&&evidence({evidence_status:row.evidence_status,linked_evidence:row.linked_evidence})
      &&isStrategyDependencyReview(row.dependency_review)&&review(row.technology_architecture_review))
}
