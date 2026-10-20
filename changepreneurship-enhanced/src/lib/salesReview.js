import { SALES_AUXILIARY, SALES_ENUMS, SALES_ISSUES, SALES_TOPICS } from './salesCopy.js'
import { EVIDENCE_STATUSES, isEvidenceRecords } from './sourceRecords.js'
import { isStrategyDependencyReview } from './strategyDependencies.js'
import { validComparisonDate } from './alternativeComparisons.js'
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const identity = value => typeof value === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(value)
const exact = (value, keys) => object(value) && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key))
const WRAPPER_KEYS = ['kind','items','evaluated_on','next_item_id','malformed','launch_authorized']
const ROW_KEYS = ['id','title','status','issues','field_errors','next_action','evidence_status','linked_evidence','dependency_review','sales_review']
export const SALES_DATES = ['starts_on','expected_close_on','observed_on','review_on','contact_until','price_approved_on','price_approval_until','discount_approved_on','discount_approval_until','agreement_on','outcome_on','payment_on']
export const SALES_FACTS = ['contact_basis','contact_scope','contact_origin','price_approval_approver','price_approval_scope','price_approval_origin','discount_approval_approver','discount_approval_scope','discount_approval_origin','proposed_price','proposed_discount','terms_scope','agreement_scope','agreement_origin','qualification_observation','observed_progress','outcome_observation','payment_observation','forecast_scope','forecast_method','forecast_assumptions']
const FLAGS = ['contact_expired','price_approval_expired','discount_approval_expired','review_due','send_authorized','agreement_executed','payment_executed','monitoring_active']
const CONDITION_KEYS = [...Object.keys(SALES_ENUMS), ...SALES_DATES, ...SALES_FACTS, ...FLAGS]
const ISSUES = new Set([...Object.keys(SALES_ISSUES),'dependency_unavailable','dependency_needs_review','dependency_structure_malformed','mixed_findings','contradiction_reported','finding_not_established','review_due','needs_evidence','needs_input'])
const FIELDS = new Set([...SALES_TOPICS,...SALES_AUXILIARY,'evidence_links','dependency_relation_ids'])
export function isSalesConditions(value, evaluatedOn, issues, errors, evidenceStatus) {
 if (!exact(value, CONDITION_KEYS)
  || !Object.entries(SALES_ENUMS).every(([key, choices]) => typeof value[key] === 'string' && Object.hasOwn(choices, value[key]))
  || !SALES_DATES.every(key => typeof value[key] === 'string' && validComparisonDate(value[key]))
  || !SALES_FACTS.every(key => typeof value[key] === 'string' && value[key].length <= 2000)
  || !FLAGS.every(key => typeof value[key] === 'boolean')
  || ['send_authorized','agreement_executed','payment_executed','monitoring_active'].some(key => value[key] !== false)) return false
 const expiry = key => Boolean(value[key] && value[key] <= evaluatedOn)
 const due = expiry('review_on')
 if (value.contact_expired !== expiry('contact_until') || value.price_approval_expired !== expiry('price_approval_until') || value.discount_approval_expired !== expiry('discount_approval_until') || value.review_due !== due) return false
 const opportunity = value.record_type === 'opportunity'
 const qualification = value.qualification_state !== 'unknown' || Boolean(value.qualification_observation)
 const agreement = ['reported_agreed','reported_signed','disputed','withdrawn'].includes(value.agreement_state) || Boolean(value.agreement_on)
 const outcome = ['reported_won','reported_lost','abandoned'].includes(value.outcome_state) || Boolean(value.outcome_observation || value.outcome_on)
 const payment = ['reported_received','disputed','refunded'].includes(value.payment_state) || Boolean(value.payment_observation || value.payment_on)
 const approval = ['price','discount'].some(prefix => value[prefix+'_approval_status'] === 'reported_approved' || Boolean(value[prefix+'_approved_on']))
 const observed = Boolean(value.observed_progress || value.observed_on) || qualification || agreement || outcome || payment || approval || value.process_state === 'in_use' || value.opportunity_stage === 'reported_closed'
 const reviewBeforeEvent = Boolean(value.review_on && ['price_approved_on','discount_approved_on','agreement_on','outcome_on','payment_on'].some(key => value[key] && value.review_on < value[key]))
 const pairs = [
 ['sales_record_type_unknown', value.record_type === 'unknown'],
 ['sales_process_state_unknown', value.record_type === 'process' && value.process_state === 'unknown'],
 ['sales_opportunity_stage_unknown', opportunity && value.opportunity_stage === 'unknown'],
 ['sales_record_scope_needs_review', (value.record_type === 'process' && (value.opportunity_stage !== 'unknown' || value.outcome_state !== 'unknown' || agreement || outcome || payment)) || (opportunity && value.process_state !== 'unknown')],
 ['sales_process_paused', value.process_state === 'paused'], ['sales_process_retired', value.process_state === 'retired'], ['sales_start_missing', !value.starts_on],
 ['sales_qualification_observation_missing', qualification && !value.qualification_observation], ['sales_qualification_not_fit_reported', value.qualification_state === 'not_fit'], ['sales_qualification_mixed_reported', value.qualification_state === 'mixed'],
 ['sales_contact_unconfirmed', opportunity && value.contact_status === 'unknown'], ['sales_contact_restricted', value.contact_status === 'restricted'], ['sales_contact_withdrawn', value.contact_status === 'withdrawn'], ['sales_contact_expired', value.contact_expired],
 ['sales_agreement_context_missing', (value.agreement_state !== 'unknown' || agreement || Boolean(value.agreement_scope || value.agreement_origin)) && (!value.agreement_scope || !value.agreement_origin)],
 ['sales_agreement_date_missing', agreement && !value.agreement_on], ['sales_agreement_state_unresolved', agreement && value.agreement_state === 'unknown'],
 ['sales_agreement_disputed', value.agreement_state === 'disputed'], ['sales_agreement_withdrawn', value.agreement_state === 'withdrawn'],
 ['sales_closed_outcome_unresolved', value.opportunity_stage === 'reported_closed' && ['unknown','open'].includes(value.outcome_state)],
 ['sales_outcome_context_missing', outcome && (!value.outcome_observation || !value.outcome_on)],
 ['sales_won_agreement_needs_review', value.outcome_state === 'reported_won' && !['reported_agreed','reported_signed'].includes(value.agreement_state)],
 ['sales_payment_context_missing', payment && (!value.payment_observation || !value.payment_on)],
 ['sales_payment_disputed_reported', value.payment_state === 'disputed'], ['sales_payment_refunded_reported', value.payment_state === 'refunded'],
 ['sales_expected_close_before_start', Boolean(value.expected_close_on && value.starts_on && value.expected_close_on < value.starts_on)],
 ['sales_expected_close_review_due', opportunity && ['unknown','open'].includes(value.outcome_state) && expiry('expected_close_on')],
 ['sales_review_date_missing', !value.review_on], ['sales_review_due', due], ['review_due', due],
 ['sales_review_before_event', reviewBeforeEvent], ['sales_contact_needs_evidence', value.contact_status === 'reported_basis' && evidenceStatus !== 'current'],
 ]
 for (const prefix of ['price','discount']) {
  const status = value[prefix+'_approval_status'], dateKey = prefix+'_approved_on', untilKey = prefix+'_approval_until'
  const approved = value[dateKey], until = value[untilKey]
  const future = Boolean(approved && approved > evaluatedOn), reversed = Boolean(approved && until && until < approved)
  pairs.push(['sales_'+prefix+'_approval_date_missing', status === 'reported_approved' && !approved],
   ['sales_'+prefix+'_approval_restricted', status === 'restricted'], ['sales_'+prefix+'_approval_withdrawn', status === 'withdrawn'],
   ['sales_'+prefix+'_approval_expired', expiry(untilKey)], ['sales_'+prefix+'_approval_future', future],
   ['sales_'+prefix+'_approval_end_before_approval', reversed],
   ['sales_'+prefix+'_approval_needs_evidence', (status === 'reported_approved' || Boolean(approved)) && evidenceStatus !== 'current'])
  if ((future && !Object.hasOwn(errors,dateKey)) || (reversed && !Object.hasOwn(errors,untilKey))) return false
  const visibleContext = Boolean(value['proposed_'+prefix] || approved || until) || status !== 'unknown'
  const code = 'sales_'+prefix+'_approval_unconfirmed'
  if ((issues.includes(code) && status !== 'unknown') || (visibleContext && status === 'unknown' && !issues.includes(code))) return false
  if (visibleContext && ![prefix+'_approval_approver',prefix+'_approval_scope',prefix+'_approval_origin','terms_scope'].every(key => value[key]) && !issues.includes('sales_'+prefix+'_approval_context_missing')) return false
 }
 for (const key of ['agreement_on','outcome_on','payment_on']) {
  const future = Boolean(value[key] && value[key] > evaluatedOn)
  pairs.push(['sales_'+key.slice(0,-3)+'_observation_future',future])
  if (future && !Object.hasOwn(errors,key)) return false
 }
 if (pairs.some(([issue, required]) => issues.includes(issue) !== Boolean(required))) return false
 if ((reviewBeforeEvent || (value.observed_on && value.review_on && value.review_on < value.observed_on)) && !Object.hasOwn(errors,'review_on')) return false
 if (value.observed_on && value.observed_on > evaluatedOn && !Object.hasOwn(errors,'observed_on')) return false
 const beforeStart = Boolean(value.observed_on && value.starts_on && value.observed_on < value.starts_on)
 if (issues.includes('sales_observation_before_start') !== beforeStart) return false
 // Finding and observation limits are not copied into this projection. Do not infer them.
 if (observed && !value.observed_on && !issues.includes('sales_observation_context_missing')) return false
 if (observed && evidenceStatus !== 'current' && !issues.includes('sales_observation_needs_evidence')) return false
 if ((['reported_basis','not_applicable'].includes(value.contact_status) || Boolean(value.contact_basis || value.contact_scope || value.contact_origin || value.contact_until)) && !['contact_basis','contact_scope','contact_origin'].every(key => value[key]) && !issues.includes('sales_contact_context_missing')) return false
 return true
}
export function isSalesReview(value) {
 if (!exact(value,WRAPPER_KEYS) || value.kind !== 'sales' || value.malformed !== false || value.launch_authorized !== false
  || typeof value.evaluated_on !== 'string' || !value.evaluated_on || !validComparisonDate(value.evaluated_on)
  || !Array.isArray(value.items) || value.items.length > 50 || new Set(value.items.map(row => row?.id)).size !== value.items.length
  || !(value.next_item_id === null || (identity(value.next_item_id) && value.items.some(row => row?.id === value.next_item_id)))) return false
 return value.items.every(row => exact(row,ROW_KEYS) && identity(row.id) && typeof row.title === 'string' && row.title.length <= 2000
  && ['needs_input','needs_review'].includes(row.status) && typeof row.next_action === 'string'
  && Array.isArray(row.issues) && new Set(row.issues).size === row.issues.length && row.issues.every(issue => ISSUES.has(issue))
  && object(row.field_errors) && Object.entries(row.field_errors).every(([key,error]) => FIELDS.has(key) && typeof error === 'string')
  && row.status === (Object.keys(row.field_errors).length ? 'needs_input' : 'needs_review')
  && EVIDENCE_STATUSES.includes(row.evidence_status) && isEvidenceRecords(row.linked_evidence,20)
  && (row.evidence_status === 'unlinked' ? !row.linked_evidence.length : row.evidence_status === 'unavailable' || row.linked_evidence.length > 0)
  && (row.evidence_status !== 'current' || row.linked_evidence.every(source => source.condition === 'current' && ['DIRECT','BEHAVIORAL'].includes(source.strength) && source.collected_at !== null && source.stale_at !== null))
  && isStrategyDependencyReview(row.dependency_review)
  && isSalesConditions(row.sales_review,value.evaluated_on,row.issues,row.field_errors,row.evidence_status))
}
