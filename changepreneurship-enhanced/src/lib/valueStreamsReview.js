import { VALUE_STREAMS_AUXILIARY, VALUE_STREAMS_ENUMS, VALUE_STREAMS_ISSUES, VALUE_STREAMS_TOPICS } from './valueStreamsCopy.js'
import { EVIDENCE_STATUSES, isEvidenceRecords } from './sourceRecords.js'
import { isStrategyDependencyReview } from './strategyDependencies.js'
import { validComparisonDate } from './alternativeComparisons.js'
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const identity = value => typeof value === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(value)
const exact = (value,keys) => object(value) && Object.keys(value).length === keys.length && keys.every(key=>Object.hasOwn(value,key))
const WRAPPER_KEYS = ['kind','items','evaluated_on','next_item_id','malformed','launch_authorized']
const ROW_KEYS = ['id','title','status','issues','field_errors','next_action','evidence_status','linked_evidence','dependency_review','value_streams_review']
export const VALUE_STREAMS_DATES = ['effective_on','ends_on','document_reviewed_on','control_observed_on','exception_observed_on','improvement_observed_on','observed_on','review_on']
export const VALUE_STREAMS_FACTS = ['version_label','document_reference','review_basis','review_scope','handoff_observation','decision_observation','exception_observation','control_observation','automation_scope','automation_system','observed_activity','observed_outcome','measurement_definition','measurement_window','proposed_change','expected_effect','improvement_result','rollback_plan']
export const VALUE_STREAMS_EXECUTION_FLAGS = ['workflow_executed','automation_authorized','control_verified','notification_sent']
const CONDITION_KEYS = [...Object.keys(VALUE_STREAMS_ENUMS),...VALUE_STREAMS_DATES,...VALUE_STREAMS_FACTS,'effective_period_ended','review_due',...VALUE_STREAMS_EXECUTION_FLAGS]
const ISSUES = new Set([...Object.keys(VALUE_STREAMS_ISSUES),'dependency_unavailable','dependency_needs_review','dependency_structure_malformed','mixed_findings','contradiction_reported','finding_not_established','review_due','needs_evidence','needs_input'])
const FIELDS = new Set([...VALUE_STREAMS_TOPICS,...VALUE_STREAMS_AUXILIARY,'evidence_links','dependency_relation_ids'])
export function isValueStreamsConditions(value,evaluatedOn,issues,errors,evidenceStatus) {
 if(!exact(value,CONDITION_KEYS)
  || !Object.entries(VALUE_STREAMS_ENUMS).every(([key,choices])=>typeof value[key]==='string' && Object.hasOwn(choices,value[key]))
  || !VALUE_STREAMS_DATES.every(key=>typeof value[key]==='string' && validComparisonDate(value[key]))
  || !VALUE_STREAMS_FACTS.every(key=>typeof value[key]==='string' && value[key].length<=2000)
  || typeof value.effective_period_ended!=='boolean' || typeof value.review_due!=='boolean'
  || VALUE_STREAMS_EXECUTION_FLAGS.some(key=>value[key]!==false)) return false
 const ended=Boolean(value.ends_on && value.ends_on<=evaluatedOn)
 const due=Boolean(value.review_on && value.review_on<=evaluatedOn)
 if(value.effective_period_ended!==ended || value.review_due!==due) return false
 const exceptionReported=value.exception_state!=='unknown' || Boolean(value.exception_observation || value.exception_observed_on)
 const controlReported=['reported_tested','reported_effective','reported_failed','mixed'].includes(value.control_state) || Boolean(value.control_observation || value.control_observed_on)
 const improvementReported=value.improvement_state==='reported_result' || Boolean(value.improvement_result || value.improvement_observed_on)
 const documentReported=['reported_reviewed','reported_in_use'].includes(value.document_state) || Boolean(value.document_reviewed_on)
 const visibleObserved=Boolean(value.observed_activity || value.observed_outcome || value.handoff_observation || value.decision_observation || value.observed_on)
  || controlReported || exceptionReported || improvementReported || ['reported_automated','mixed'].includes(value.automation_state) || value.improvement_state==='in_test'
 const eventDates=['document_reviewed_on','control_observed_on','exception_observed_on','improvement_observed_on']
 const beforeEvent=Boolean(value.review_on && eventDates.some(key=>value[key] && value.review_on<value[key]))
 const reversedPeriod=Boolean(value.ends_on && value.effective_on && value.ends_on<value.effective_on)
 const pairs=[
 ['record_type_unknown',value.record_type==='unknown'],['category_unknown',value.process_category==='unknown'],
 ['exception_observation_missing',exceptionReported && (!value.exception_observation || !value.exception_observed_on)],
 ['exception_observed_reported',value.exception_state==='observed'],['exception_mixed_reported',value.exception_state==='mixed'],
 ['control_observation_missing',controlReported && (!value.control_observation || !value.control_observed_on)],
 ['control_reported_failed',value.control_state==='reported_failed'],['control_mixed',value.control_state==='mixed'],
 ['document_superseded',value.document_state==='superseded'],['document_retired',value.document_state==='retired'],
 ['improvement_observation_missing',improvementReported && (!value.improvement_result || !value.improvement_observed_on)],
 ['improvement_withdrawn',value.improvement_state==='withdrawn'],['review_before_event',beforeEvent],
 ['end_before_effective',reversedPeriod],['observation_before_effective',Boolean(value.observed_on && value.effective_on && value.observed_on<value.effective_on)],
 ['observation_after_end',Boolean(value.observed_on && value.ends_on && value.observed_on>value.ends_on)],
 ['effective_period_ended',ended],['review_date_missing',!value.review_on],['review_due',due],
 ['document_review_needs_evidence',documentReported && evidenceStatus!=='current'],
 ]
 for(const key of eventDates){
  const future=Boolean(value[key] && value[key]>evaluatedOn)
  pairs.push([key.slice(0,-3)+'_future',future])
  if(future && !Object.hasOwn(errors,key))return false
 }
 if(pairs.some(([issue,required])=>issues.includes('value_streams_'+issue)!==Boolean(required)))return false
 if(issues.includes('review_due')!==due)return false
 if(reversedPeriod && !Object.hasOwn(errors,'ends_on'))return false
 if((beforeEvent || (value.observed_on && value.review_on && value.review_on<value.observed_on)) && !Object.hasOwn(errors,'review_on'))return false
 if(value.observed_on && value.observed_on>evaluatedOn && !Object.hasOwn(errors,'observed_on'))return false
 const requireIssue=(condition,key)=>!condition || issues.includes('value_streams_'+key)
 // Some context is deliberately editor-only. Require visible implications, but
 // never infer missing owners, permissions or measurements from omitted fields.
 const documentContext=documentReported || value.document_state!=='unknown' || Boolean(value.document_reference || value.review_basis || value.review_scope)
 if(!requireIssue(documentContext && (!value.version_label || !value.document_reference),'document_context_missing')
  || !requireIssue(documentContext && value.document_state==='unknown','document_state_unresolved')
  || (issues.includes('value_streams_document_state_unresolved') && value.document_state!=='unknown')
  || !requireIssue(documentReported && (!value.review_basis || !value.review_scope || !value.document_reviewed_on),'document_review_context_missing'))return false
 const automationContext=['planned','reported_automated','mixed'].includes(value.automation_state) || Boolean(value.automation_scope || value.automation_system)
 if(!requireIssue(automationContext && (!value.automation_scope || !value.automation_system),'automation_context_missing')
  || !requireIssue(automationContext && value.automation_state==='unknown','automation_state_unresolved')
  || (issues.includes('value_streams_automation_state_unresolved') && value.automation_state!=='unknown'))return false
 const improvementContext=improvementReported || value.improvement_state!=='unknown' || Boolean(value.proposed_change || value.expected_effect || value.rollback_plan)
 const measurementContext=visibleObserved || Boolean(value.measurement_definition || value.measurement_window)
 if(!requireIssue(improvementContext && (!value.proposed_change || !value.expected_effect || !value.version_label || !value.rollback_plan),'improvement_context_missing')
  || !requireIssue(measurementContext && (!value.measurement_definition || !value.measurement_window),'measurement_context_missing')
  || !requireIssue(visibleObserved && !value.observed_on,'observation_date_missing')
  || !requireIssue(visibleObserved && evidenceStatus!=='current','observation_needs_evidence'))return false
 return true
}
export function isValueStreamsReview(value){
 if(!exact(value,WRAPPER_KEYS) || value.kind!=='value_streams' || value.malformed!==false || value.launch_authorized!==false
  || typeof value.evaluated_on!=='string' || !value.evaluated_on || !validComparisonDate(value.evaluated_on)
  || !Array.isArray(value.items) || value.items.length>50 || new Set(value.items.map(row=>row?.id)).size!==value.items.length
  || !(value.next_item_id===null || (identity(value.next_item_id) && value.items.some(row=>row?.id===value.next_item_id))))return false
 return value.items.every(row=>exact(row,ROW_KEYS) && identity(row.id) && typeof row.title==='string' && row.title.length<=2000
  && ['needs_input','needs_review'].includes(row.status) && typeof row.next_action==='string'
  && Array.isArray(row.issues) && new Set(row.issues).size===row.issues.length && row.issues.every(issue=>typeof issue==='string' && ISSUES.has(issue))
  && object(row.field_errors) && Object.entries(row.field_errors).every(([key,error])=>FIELDS.has(key) && typeof error==='string')
  && row.status===(Object.keys(row.field_errors).length?'needs_input':'needs_review')
  && EVIDENCE_STATUSES.includes(row.evidence_status) && isEvidenceRecords(row.linked_evidence,20)
  && row.linked_evidence.every(source=>exact(source,['id','basis','description','strength','condition','collected_at','stale_at']))
  && (row.evidence_status==='unlinked'?!row.linked_evidence.length:row.evidence_status==='unavailable'||row.linked_evidence.length>0)
  && (row.evidence_status!=='current' || row.linked_evidence.every(source=>source.condition==='current' && ['DIRECT','BEHAVIORAL'].includes(source.strength) && source.collected_at!==null && source.stale_at!==null))
  && isStrategyDependencyReview(row.dependency_review) && exact(row.dependency_review,['status','items'])
  && row.dependency_review.items.every(link=>exact(link,['id','type','target_component_id','target_title','status','issues']))
  && isValueStreamsConditions(row.value_streams_review,value.evaluated_on,row.issues,row.field_errors,row.evidence_status))
}
