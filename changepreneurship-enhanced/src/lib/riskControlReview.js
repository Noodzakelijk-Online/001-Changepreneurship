import { EVIDENCE_STATUSES, isEvidenceRecords } from './sourceRecords.js'
import { validComparisonDate } from './alternativeComparisons.js'
import { isStrategyDependencyReview } from './strategyDependencies.js'

const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const exact = (value, keys) => object(value) && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value,key))
const statuses = new Set(['not_provided','needs_input','needs_review'])
const validDate = value => value === null || (typeof value === 'string' && validComparisonDate(value))
const validSource = value => exact(value,['evidence_status','linked_evidence']) && EVIDENCE_STATUSES.includes(value.evidence_status)
  && isEvidenceRecords(value.linked_evidence,20)
  && (value.evidence_status === 'unlinked' ? value.linked_evidence.length === 0 : value.evidence_status === 'unavailable' ? true : value.linked_evidence.length > 0)

export function isRiskControlReview(value) {
  return exact(value,['status','risk_defined','consequences_described','controls_described','response_described','reported_observation','review_due','observation_on','review_on','source_review','risk_score_calculated','control_effectiveness_verified','compliance_determined','risk_acceptance_authorized'])
    && statuses.has(value.status)
    && ['risk_defined','consequences_described','controls_described','response_described','reported_observation','review_due','risk_score_calculated','control_effectiveness_verified','compliance_determined','risk_acceptance_authorized'].every(key => typeof value[key] === 'boolean')
    && value.risk_score_calculated === false && value.control_effectiveness_verified === false && value.compliance_determined === false && value.risk_acceptance_authorized === false
    && validDate(value.observation_on) && validDate(value.review_on) && validSource(value.source_review)
}

export function isRiskControlResult(value) {
  const wrapper = ['kind','items','evaluated_on','next_item_id','malformed','launch_authorized']
  const common = ['id','title','status','issues','field_errors','next_action','evidence_status','linked_evidence','dependency_review','risk_control_review']
  const identity = item => typeof item === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(item)
  return exact(value,wrapper) && value.kind === 'risk_control_audit' && validComparisonDate(value.evaluated_on)
    && value.malformed === false && value.launch_authorized === false && Array.isArray(value.items) && value.items.length <= 50
    && new Set(value.items.map(row => row?.id)).size === value.items.length
    && (value.next_item_id === null || (identity(value.next_item_id) && value.items.some(row => row.id === value.next_item_id)))
    && value.items.every(row => exact(row,common) && identity(row.id) && typeof row.title === 'string'
      && ['needs_input','needs_review'].includes(row.status) && typeof row.next_action === 'string'
      && Array.isArray(row.issues) && row.issues.every(issue => typeof issue === 'string')
      && object(row.field_errors) && Object.values(row.field_errors).every(error => typeof error === 'string')
      && validSource({evidence_status:row.evidence_status, linked_evidence:row.linked_evidence})
      && isStrategyDependencyReview(row.dependency_review) && isRiskControlReview(row.risk_control_review))
}
