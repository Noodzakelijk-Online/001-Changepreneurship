import { CUSTOMER_SUCCESS_AUXILIARY, CUSTOMER_SUCCESS_ENUMS, CUSTOMER_SUCCESS_ISSUES, CUSTOMER_SUCCESS_TOPICS } from './customerSuccessCopy.js'
import { EVIDENCE_STATUSES, isEvidenceRecords } from './sourceRecords.js'
import { isStrategyDependencyReview } from './strategyDependencies.js'
import { validComparisonDate } from './alternativeComparisons.js'
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const identity = value => typeof value === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(value)
const exact = (value,keys) => object(value) && Object.keys(value).length === keys.length && keys.every(key=>Object.hasOwn(value,key))
const WRAPPER_KEYS = ['kind','items','evaluated_on','next_item_id','malformed','launch_authorized']
const ROW_KEYS = ['id','title','status','issues','field_errors','next_action','evidence_status','linked_evidence','dependency_review','customer_success_review']
export const CUSTOMER_SUCCESS_DATES = ['starts_on','target_on','acceptance_on','acceptance_until','activation_on','adoption_on','issue_on','renewal_on','offboarding_on','privacy_on','observed_on','review_on']
export const CUSTOMER_SUCCESS_FACTS = ['acceptance_scope','acceptance_origin','activation_observation','adoption_observation','issue_observation','service_target','service_observation','renewal_observation','offboarding_scope','offboarding_observation','privacy_scope','privacy_observation']
export const CUSTOMER_SUCCESS_EXECUTION_FLAGS = ['onboarding_executed','notification_sent','service_recovery_executed','privacy_export_executed','privacy_deletion_executed','offboarding_executed','monitoring_active']
const CONDITION_KEYS = [...Object.keys(CUSTOMER_SUCCESS_ENUMS),...CUSTOMER_SUCCESS_DATES,...CUSTOMER_SUCCESS_FACTS,'acceptance_expired','review_due',...CUSTOMER_SUCCESS_EXECUTION_FLAGS]
const ISSUES = new Set([...Object.keys(CUSTOMER_SUCCESS_ISSUES),'dependency_unavailable','dependency_needs_review','dependency_structure_malformed','mixed_findings','contradiction_reported','finding_not_established','review_due','needs_evidence','needs_input'])
const FIELDS = new Set([...CUSTOMER_SUCCESS_TOPICS,...CUSTOMER_SUCCESS_AUXILIARY,'evidence_links','dependency_relation_ids'])
export function isCustomerSuccessConditions(value,evaluatedOn,issues,errors,evidenceStatus) {
 if (!exact(value,CONDITION_KEYS)
  || !Object.entries(CUSTOMER_SUCCESS_ENUMS).every(([key,choices])=>typeof value[key] === 'string' && Object.hasOwn(choices,value[key]))
  || !CUSTOMER_SUCCESS_DATES.every(key=>typeof value[key] === 'string' && validComparisonDate(value[key]))
  || !CUSTOMER_SUCCESS_FACTS.every(key=>typeof value[key] === 'string' && value[key].length <= 2000)
  || typeof value.acceptance_expired !== 'boolean' || typeof value.review_due !== 'boolean'
  || CUSTOMER_SUCCESS_EXECUTION_FLAGS.some(key=>value[key] !== false)) return false
 const expired=Boolean(value.acceptance_until && value.acceptance_until <= evaluatedOn)
 const due=Boolean(value.review_on && value.review_on <= evaluatedOn)
 if(value.acceptance_expired !== expired || value.review_due !== due) return false
 const events = {
 acceptance:value.acceptance_state === 'reported_accepted' || Boolean(value.acceptance_on),
 activation:['in_progress','reported_active','blocked'].includes(value.activation_state) || Boolean(value.activation_observation || value.activation_on),
 adoption:['reported_adopting','limited','not_adopting'].includes(value.adoption_state) || Boolean(value.adoption_observation || value.adoption_on),
 issue:value.issue_state !== 'unknown' || Boolean(value.issue_observation || value.issue_on),
 renewal:['reported_requested','reported_renewed','declined'].includes(value.renewal_state) || Boolean(value.renewal_observation || value.renewal_on),
 offboarding:['requested','in_progress','reported_completed','cancelled'].includes(value.offboarding_state) || Boolean(value.offboarding_observation || value.offboarding_on),
 privacy:['requested','in_progress','reported_completed','disputed'].includes(value.privacy_state) || Boolean(value.privacy_observation || value.privacy_on),
 }
 const eventKeys=Object.keys(events).map(prefix=>prefix+'_on')
 const beforeEvent=Boolean(value.review_on && eventKeys.some(key=>value[key] && value.review_on < value[key]))
 const reversedAcceptance=Boolean(value.acceptance_on && value.acceptance_until && value.acceptance_until < value.acceptance_on)
 const visibleObserved=Object.values(events).some(Boolean) || Boolean(value.service_observation || value.observed_on) || value.process_state === 'in_use'
 const pairs=[
 ['customer_success_record_type_unknown',value.record_type === 'unknown'],
 ['customer_success_process_state_unknown',value.record_type === 'process' && value.process_state === 'unknown'],
 ['customer_success_record_scope_needs_review',value.record_type === 'process' && (Object.values(events).some(Boolean) || Boolean(value.service_observation))],
 ['customer_success_process_paused',value.process_state === 'paused'],['customer_success_process_retired',value.process_state === 'retired'],
 ['customer_success_start_missing',!value.starts_on],
 ['customer_success_target_before_start',Boolean(value.target_on && value.starts_on && value.target_on < value.starts_on)],
 ['customer_success_target_review_due',Boolean(value.target_on && value.target_on <= evaluatedOn)],
 ['customer_success_acceptance_restricted',value.acceptance_state === 'restricted'],['customer_success_acceptance_withdrawn',value.acceptance_state === 'withdrawn'],
 ['customer_success_acceptance_expired',expired],['customer_success_acceptance_end_before_event',reversedAcceptance],
 ['customer_success_privacy_state_unresolved',['unknown','not_requested'].includes(value.privacy_state) && Boolean(value.privacy_observation || value.privacy_on)],
 ['customer_success_observation_before_start',Boolean(value.observed_on && value.starts_on && value.observed_on < value.starts_on)],
 ['customer_success_review_before_event',beforeEvent],['customer_success_review_date_missing',!value.review_on],
 ['customer_success_review_due',due],['review_due',due],
 ['customer_success_acceptance_needs_evidence',value.acceptance_state === 'reported_accepted' && evidenceStatus !== 'current'],
 ]
 for(const [prefix,reported] of Object.entries(events)){
  const key=prefix+'_on'
  const missing=reported && (!value[key] || (prefix !== 'acceptance' && !value[prefix+'_observation']))
  const future=Boolean(value[key] && value[key] > evaluatedOn)
  pairs.push(['customer_success_'+prefix+'_observation_missing',missing],['customer_success_'+prefix+'_observation_future',future])
  if(future && !Object.hasOwn(errors,key)) return false
 }
 for(const [prefix,states] of Object.entries({activation:['blocked'],adoption:['limited','not_adopting'],issue:['reported_open','in_progress','disputed'],renewal:['declined'],offboarding:['requested','in_progress','reported_completed','cancelled'],privacy:['requested','in_progress','reported_completed','disputed']})){
  for(const state of states) pairs.push(['customer_success_'+prefix+'_'+state,value[prefix+'_state'] === state])
 }
 if(pairs.some(([issue,required])=>issues.includes(issue) !== Boolean(required))) return false
 if(reversedAcceptance && !Object.hasOwn(errors,'acceptance_until')) return false
 if((beforeEvent || (value.observed_on && value.review_on && value.review_on < value.observed_on)) && !Object.hasOwn(errors,'review_on')) return false
 if(value.observed_on && value.observed_on > evaluatedOn && !Object.hasOwn(errors,'observed_on')) return false
 const acceptanceContext=value.acceptance_state !== 'unknown' || Boolean(value.acceptance_on || value.acceptance_until)
 if((issues.includes('customer_success_acceptance_unconfirmed') && value.acceptance_state !== 'unknown')
  || (acceptanceContext && value.acceptance_state === 'unknown' && !issues.includes('customer_success_acceptance_unconfirmed'))) return false
 if(acceptanceContext && (!value.acceptance_scope || !value.acceptance_origin) && !issues.includes('customer_success_acceptance_context_missing')) return false
 const privacyContext=!['unknown','not_requested'].includes(value.privacy_state) || value.privacy_request_kind !== 'unknown' || events.privacy
 if((issues.includes('customer_success_privacy_kind_unknown') && value.privacy_request_kind !== 'unknown')
  || (privacyContext && value.privacy_request_kind === 'unknown' && !issues.includes('customer_success_privacy_kind_unknown'))) return false
 if(privacyContext && !value.privacy_scope && !issues.includes('customer_success_privacy_context_missing')) return false
 if((value.offboarding_state !== 'unknown' || events.offboarding) && !value.offboarding_scope && !issues.includes('customer_success_offboarding_context_missing')) return false
 // Source findings, measurement details and owners are not all in this projection.
 // Require visible implications without inventing the omitted context.
 if(visibleObserved && !value.observed_on && !issues.includes('customer_success_observation_context_missing')) return false
 if(visibleObserved && evidenceStatus !== 'current' && !issues.includes('customer_success_observation_needs_evidence')) return false
 if((value.issue_state !== 'unknown' || Boolean(value.service_observation || value.issue_observation || value.issue_on)) && !value.service_target && !issues.includes('customer_success_service_context_missing')) return false
 return true
}
export function isCustomerSuccessReview(value){
 if(!exact(value,WRAPPER_KEYS) || value.kind !== 'customer_success' || value.malformed !== false || value.launch_authorized !== false
  || typeof value.evaluated_on !== 'string' || !value.evaluated_on || !validComparisonDate(value.evaluated_on)
  || !Array.isArray(value.items) || value.items.length > 50 || new Set(value.items.map(row=>row?.id)).size !== value.items.length
  || !(value.next_item_id === null || (identity(value.next_item_id) && value.items.some(row=>row?.id === value.next_item_id)))) return false
 return value.items.every(row=>exact(row,ROW_KEYS) && identity(row.id) && typeof row.title === 'string' && row.title.length <= 2000
  && ['needs_input','needs_review'].includes(row.status) && typeof row.next_action === 'string'
  && Array.isArray(row.issues) && new Set(row.issues).size === row.issues.length && row.issues.every(issue=>ISSUES.has(issue))
  && object(row.field_errors) && Object.entries(row.field_errors).every(([key,error])=>FIELDS.has(key) && typeof error === 'string')
  && row.status === (Object.keys(row.field_errors).length ? 'needs_input' : 'needs_review')
  && EVIDENCE_STATUSES.includes(row.evidence_status) && isEvidenceRecords(row.linked_evidence,20)
  && (row.evidence_status === 'unlinked' ? !row.linked_evidence.length : row.evidence_status === 'unavailable' || row.linked_evidence.length > 0)
  && (row.evidence_status !== 'current' || row.linked_evidence.every(source=>source.condition === 'current' && ['DIRECT','BEHAVIORAL'].includes(source.strength) && source.collected_at !== null && source.stale_at !== null))
  && isStrategyDependencyReview(row.dependency_review)
  && isCustomerSuccessConditions(row.customer_success_review,value.evaluated_on,row.issues,row.field_errors,row.evidence_status))
}
