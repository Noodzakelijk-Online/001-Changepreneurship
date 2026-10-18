import { MARKETING_AUXILIARY, MARKETING_ENUMS, MARKETING_ISSUES, MARKETING_TOPICS } from './marketingCopy.js'
import { EVIDENCE_STATUSES, isEvidenceRecords } from './sourceRecords.js'
import { isStrategyDependencyReview } from './strategyDependencies.js'
import { validComparisonDate } from './alternativeComparisons.js'
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const identity = value => typeof value === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(value)
const exact = (value, keys) => object(value) && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key))
const WRAPPER_KEYS = ['kind', 'items', 'evaluated_on', 'next_item_id', 'malformed', 'launch_authorized']
const ROW_KEYS = ['id', 'title', 'status', 'issues', 'field_errors', 'next_action', 'evidence_status', 'linked_evidence', 'dependency_review', 'marketing_review']
const DATES = ['starts_on', 'ends_on', 'observed_on', 'contact_until', 'stop_observed_on', 'review_on']
const FACTS = ['contact_scope', 'contact_basis', 'contact_origin', 'planned_budget', 'reported_spend', 'budget_scope', 'stop_observation']
const CONDITION_KEYS = [...Object.keys(MARKETING_ENUMS), ...DATES, ...FACTS, 'contact_expired', 'review_due', 'send_authorized', 'monitoring_active', 'budget_executed']
const ISSUES = new Set([...Object.keys(MARKETING_ISSUES), 'dependency_unavailable', 'dependency_needs_review', 'dependency_structure_malformed', 'mixed_findings', 'contradiction_reported', 'finding_not_established', 'review_due', 'needs_evidence', 'needs_input'])
const FIELDS = new Set([...MARKETING_TOPICS, ...MARKETING_AUXILIARY, 'evidence_links', 'dependency_relation_ids'])
export function isMarketingConditions(value, evaluatedOn, issues, errors) {
  if (!exact(value, CONDITION_KEYS) || !Object.entries(MARKETING_ENUMS).every(([key, choices]) => typeof value[key] === 'string' && Object.hasOwn(choices, value[key]))
    || !DATES.every(key => typeof value[key] === 'string' && validComparisonDate(value[key]))
    || !FACTS.every(key => typeof value[key] === 'string' && value[key].length <= 2000)
    || typeof value.contact_expired !== 'boolean' || typeof value.review_due !== 'boolean'
    || value.send_authorized !== false || value.monitoring_active !== false || value.budget_executed !== false) return false
  const expired = Boolean(value.contact_until && value.contact_until <= evaluatedOn)
  const due = Boolean(value.review_on && value.review_on <= evaluatedOn)
  if (value.contact_expired !== expired || value.review_due !== due) return false
  const reversed = Boolean(value.starts_on && value.ends_on && value.ends_on < value.starts_on)
  const futureStop = Boolean(value.stop_observed_on && value.stop_observed_on > evaluatedOn)
  const beforeStop = Boolean(value.stop_observed_on && value.review_on && value.review_on < value.stop_observed_on)
  const pairs = [
    ['marketing_activity_state_unknown', value.activity_state === 'unknown'], ['marketing_communication_mode_unknown', value.communication_mode === 'unknown'], ['marketing_window_missing', !value.starts_on || !value.ends_on], ['marketing_window_reversed', reversed],
    ['marketing_contact_expired', expired], ['marketing_contact_restricted', value.contact_status === 'restricted'], ['marketing_contact_withdrawn', value.contact_status === 'withdrawn'], ['marketing_contact_status_incompatible', ['direct_contact', 'mixed'].includes(value.communication_mode) && value.contact_status === 'not_applicable'],
    ['marketing_contact_basis_unconfirmed', ['direct_contact', 'mixed'].includes(value.communication_mode) && value.contact_status === 'unknown'],
    ['marketing_stop_observed_reported', value.stop_state === 'observed'], ['marketing_stop_mixed_reported', value.stop_state === 'mixed'], ['marketing_review_due', due], ['review_due', due], ['marketing_stop_observation_future', futureStop], ['marketing_stop_review_before_observation', beforeStop],
  ]
  if (pairs.some(([issue, required]) => issues.includes(issue) !== Boolean(required))) return false
  if ((reversed && !Object.hasOwn(errors, 'ends_on')) || (futureStop && !Object.hasOwn(errors, 'stop_observed_on')) || (beforeStop && !Object.hasOwn(errors, 'review_on'))) return false
  if (value.observed_on && value.observed_on > evaluatedOn && !Object.hasOwn(errors, 'observed_on')) return false
  if (value.observed_on && value.review_on && value.review_on < value.observed_on && !Object.hasOwn(errors, 'review_on')) return false
  const resultBefore = Boolean(value.observed_on && value.starts_on && value.observed_on < value.starts_on)
  const completionBefore = Boolean(value.activity_state === 'reported_completed' && value.observed_on && value.ends_on && value.observed_on < value.ends_on)
  if (issues.includes('marketing_completion_before_end') !== completionBefore) return false
  if (issues.includes('marketing_result_before_start') && !resultBefore) return false
  // Other result activation inputs remain in the saved activity, not this projection.
  if (resultBefore && (value.reported_spend || value.activity_state === 'reported_completed') && !issues.includes('marketing_result_before_start')) return false
  return true
}
export function isMarketingReview(value) {
  if (!exact(value, WRAPPER_KEYS) || value.kind !== 'marketing' || value.malformed !== false || value.launch_authorized !== false
    || typeof value.evaluated_on !== 'string' || !value.evaluated_on || !validComparisonDate(value.evaluated_on)
    || !Array.isArray(value.items) || value.items.length > 50 || new Set(value.items.map(row => row?.id)).size !== value.items.length
    || !(value.next_item_id === null || (identity(value.next_item_id) && value.items.some(row => row?.id === value.next_item_id)))) return false
  return value.items.every(row => exact(row, ROW_KEYS) && identity(row.id) && typeof row.title === 'string' && row.title.length <= 2000
    && ['needs_input', 'needs_review'].includes(row.status) && typeof row.next_action === 'string'
    && Array.isArray(row.issues) && new Set(row.issues).size === row.issues.length && row.issues.every(issue => ISSUES.has(issue))
    && object(row.field_errors) && Object.entries(row.field_errors).every(([key, error]) => FIELDS.has(key) && typeof error === 'string')
    && row.status === (Object.keys(row.field_errors).length ? 'needs_input' : 'needs_review')
    && EVIDENCE_STATUSES.includes(row.evidence_status) && isEvidenceRecords(row.linked_evidence, 20)
    && (row.evidence_status === 'unlinked' ? !row.linked_evidence.length : row.evidence_status === 'unavailable' || row.linked_evidence.length > 0)
    && (row.evidence_status !== 'current' || row.linked_evidence.every(source => source.condition === 'current' && ['DIRECT', 'BEHAVIORAL'].includes(source.strength) && source.collected_at !== null && source.stale_at !== null))
    && isStrategyDependencyReview(row.dependency_review)
    && isMarketingConditions(row.marketing_review, value.evaluated_on, row.issues, row.field_errors))
}
