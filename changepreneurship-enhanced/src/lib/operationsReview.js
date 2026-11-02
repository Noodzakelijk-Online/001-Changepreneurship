import { OPERATIONS_AUXILIARY,OPERATIONS_ENUMS,OPERATIONS_ISSUES,OPERATIONS_TOPICS } from './operationsCopy.js'
import { EVIDENCE_STATUSES,isEvidenceRecords } from './sourceRecords.js'
import { isStrategyDependencyReview } from './strategyDependencies.js'
import { validComparisonDate } from './alternativeComparisons.js'
import { isOperationsQuantities } from './operationsQuantities.js'
const object=value=>value!==null&&typeof value==='object'&&!Array.isArray(value)
const identity=value=>typeof value==='string'&&/^[A-Za-z0-9_-]{1,80}$/.test(value)
const exact=(value,keys)=>object(value)&&Object.keys(value).length===keys.length&&keys.every(key=>Object.hasOwn(value,key))
const WRAPPER_KEYS=['kind','items','evaluated_on','next_item_id','malformed','launch_authorized']
const ROW_KEYS=['id','title','status','issues','field_errors','next_action','evidence_status','linked_evidence','dependency_review','operations_review']
export const OPERATIONS_DATES=["starts_on","ends_on","resource_observed_on","delivery_on","acceptance_on","maintenance_on","maintenance_due_on","control_observed_on","improvement_on","observed_on","review_on"]
export const OPERATIONS_FACTS=["work_scope","output_unit","resource_scope","reporting_window","demand_basis","planning_assumptions","resource_observation","delivery_observation","acceptance_party","acceptance_criteria","acceptance_scope","acceptance_observation","maintenance_observation","control_observation","exception_observation","improvement_observation","measurement_method","observation_limits","version_label","document_reference"]
export const OPERATIONS_EXECUTION_FLAGS=['delivery_executed','resource_reserved','inventory_updated','automation_authorized']
const CONDITION_KEYS=[...Object.keys(OPERATIONS_ENUMS),...OPERATIONS_DATES,...OPERATIONS_FACTS,'finding','period_ended','review_due',...OPERATIONS_EXECUTION_FLAGS,'quantities']
const ISSUES=new Set([...Object.keys(OPERATIONS_ISSUES),'dependency_unavailable','dependency_needs_review','dependency_structure_malformed','mixed_findings','contradiction_reported','finding_not_established','review_due','needs_evidence','needs_input'])
const FIELDS=new Set([...OPERATIONS_TOPICS,...OPERATIONS_AUXILIARY,'evidence_links','dependency_relation_ids'])
const eventFields={resource:['resource_observation','resource_observed_on'],delivery:['delivery_observation','delivery_on'],acceptance:['acceptance_observation','acceptance_on'],maintenance:['maintenance_observation','maintenance_on'],control:['control_observation','control_observed_on'],improvement:['improvement_observation','improvement_on']}
const reportedStates={resource:['reported_available','limited','unavailable'],delivery:['in_progress','reported_delivered','failed','cancelled'],acceptance:['reported_accepted','rejected','disputed'],maintenance:['reported_completed'],control:['reported_tested','reported_effective','reported_failed','mixed'],improvement:['in_test','reported_result']}
export function isOperationsConditions(value,evaluatedOn,issues,errors,evidenceStatus){
 if(!exact(value,CONDITION_KEYS)||!Object.entries(OPERATIONS_ENUMS).every(([key,choices])=>typeof value[key]==='string'&&Object.hasOwn(choices,value[key]))
 ||typeof value.finding!=='string'||!['unknown','supports','mixed','contradicts'].includes(value.finding)
 ||!OPERATIONS_DATES.every(key=>typeof value[key]==='string'&&validComparisonDate(value[key]))
 ||!OPERATIONS_FACTS.every(key=>typeof value[key]==='string'&&value[key].length<=2000)
 ||typeof value.period_ended!=='boolean'||typeof value.review_due!=='boolean'||OPERATIONS_EXECUTION_FLAGS.some(key=>value[key]!==false))return false
 if(!isOperationsQuantities(value.quantities,value,evidenceStatus,issues,errors,evaluatedOn))return false
 const due=Boolean(value.review_on&&value.review_on<=evaluatedOn),ended=Boolean(value.ends_on&&value.ends_on<=evaluatedOn)
 if(value.period_ended!==ended||value.review_due!==due)return false
 const events=Object.fromEntries(Object.entries(eventFields).map(([key,[text,date]])=>[key,reportedStates[key].includes(value[key+'_state'])||Boolean(value[text]||value[date])]))
 const dates=Object.values(eventFields).map(([,date])=>value[date]).filter(Boolean)
 if(value.observed_on)dates.push(value.observed_on)
 const beforeEvent=Boolean(value.review_on&&Object.values(eventFields).some(([,date])=>value[date]&&value.review_on<value[date]))
 const reversed=Boolean(value.starts_on&&value.ends_on&&value.ends_on<value.starts_on)
 const pairs=[
 ['record_type_unknown',value.record_type==='unknown'],['acceptance_delivery_review',value.acceptance_state==='reported_accepted'&&value.delivery_state!=='reported_delivered'],
 ['review_before_event',beforeEvent],['end_before_start',reversed],
 ['observation_before_start',Boolean(value.starts_on&&dates.some(date=>date<value.starts_on))],
 ['observation_after_end',Boolean(value.ends_on&&dates.some(date=>date>value.ends_on))],
 ['period_ended',ended],['maintenance_due',Boolean(value.maintenance_due_on&&value.maintenance_due_on<=evaluatedOn)],
 ['review_date_missing',!value.review_on],['review_due',due]
 ]
 for(const[key,states]of Object.entries({resource:['limited','unavailable'],delivery:['failed','cancelled'],acceptance:['rejected','disputed'],maintenance:['overdue'],control:['reported_failed','mixed'],improvement:['withdrawn']}))for(const state of states)pairs.push([key+'_'+state,value[key+'_state']===state])
 for(const[key,[text,date]]of Object.entries(eventFields)){
  const future=Boolean(value[date]&&value[date]>evaluatedOn)
  pairs.push([key+'_observation_missing',events[key]&&(!value[text]||!value[date])],[key+'_future',future])
  if(future&&!Object.hasOwn(errors,date))return false
 }
 if(pairs.some(([key,required])=>issues.includes('operations_'+key)!==Boolean(required))||issues.includes('review_due')!==due)return false
 if(reversed&&!Object.hasOwn(errors,'ends_on'))return false
 if((beforeEvent||(value.observed_on&&value.review_on&&value.review_on<value.observed_on))&&!Object.hasOwn(errors,'review_on'))return false
 if(value.observed_on&&value.observed_on>evaluatedOn&&!Object.hasOwn(errors,'observed_on'))return false
 const required=(condition,key)=>!condition||issues.includes('operations_'+key)
 const observed=Object.values(events).some(Boolean)||Boolean(value.exception_observation||value.observed_on||value.quantities.values.observed_output_units||value.quantities.values.observed_work_hours)
 const resourceContext=events.resource||value.resource_state!=='unknown'||Boolean(value.resource_scope||value.quantities.values.capacity_units)
 const planningContext=resourceContext||Boolean(value.reporting_window||value.quantities.values.demand_units)
 const acceptanceContext=events.acceptance||value.acceptance_state!=='unknown'||Boolean(value.acceptance_party||value.acceptance_criteria||value.acceptance_scope)
 const measurementContext=Boolean(value.measurement_method||value.observation_limits||value.quantities.values.observed_output_units||value.quantities.values.observed_work_hours)
 if(!required(resourceContext&&!value.resource_scope,'resource_context_missing')
 ||!required(planningContext&&(!value.work_scope||!value.output_unit||!value.resource_scope||!value.reporting_window),'planning_context_missing')
 ||!required(acceptanceContext&&(!value.acceptance_party||!value.acceptance_criteria||!value.acceptance_scope),'acceptance_context_missing')
 ||!required((value.document_reference||value.version_label)&&(!value.document_reference||!value.version_label),'documentation_context_missing')
 ||!required(measurementContext&&['work_scope','output_unit','resource_scope','reporting_window','measurement_method','observation_limits'].some(key=>!value[key]),'measurement_context_missing')
 ||!required(observed&&(!value.observed_on||!value.measurement_method||!value.observation_limits),'observation_context_missing')
 ||issues.includes('operations_observation_finding_missing')!==(observed&&value.finding==='unknown')
 ||issues.includes('operations_observation_needs_evidence')!==(observed&&(evidenceStatus!=='current'||value.finding!=='supports')))return false
 return true
}
export function isOperationsReview(value){
 if(!exact(value,WRAPPER_KEYS) || value.kind!=='operations' || value.malformed!==false || value.launch_authorized!==false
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
  && isOperationsConditions(row.operations_review,value.evaluated_on,row.issues,row.field_errors,row.evidence_status))
}
