import { BRAND_AUXILIARY, BRAND_ISSUES, BRAND_KINDS, BRAND_PERMISSIONS, BRAND_TOPICS, BRAND_WATCH_STATES } from './brandCopy.js'
import { EVIDENCE_STATUSES, isEvidenceRecords } from './sourceRecords.js'
import { isStrategyDependencyReview } from './strategyDependencies.js'
import { validComparisonDate } from './alternativeComparisons.js'
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const identity = value => typeof value === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(value)
const exact = (value, keys) => object(value) && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key))
const WRAPPER_KEYS = ['kind', 'items', 'evaluated_on', 'next_item_id', 'malformed', 'launch_authorized']
const ROW_KEYS = ['id', 'title', 'status', 'issues', 'field_errors', 'next_action', 'evidence_status', 'linked_evidence', 'dependency_review', 'brand_review']
const CONDITION_KEYS = ['record_kind', 'permission_status', 'permission_expired', 'permission_scope', 'permission_until', 'watch_state', 'watch_observed_on', 'watch_review_due', 'review_on', 'publication_authorized', 'monitoring_active']
const ISSUES = new Set([...Object.keys(BRAND_ISSUES), 'dependency_unavailable', 'dependency_needs_review', 'dependency_structure_malformed', 'mixed_findings', 'contradiction_reported', 'finding_not_established', 'review_due', 'needs_evidence', 'needs_input'])
const FIELDS = new Set([...BRAND_TOPICS, ...BRAND_AUXILIARY, 'evidence_links', 'dependency_relation_ids'])
export function isBrandConditions(value, evaluatedOn, issues, errors) {
  if (!exact(value, CONDITION_KEYS) || typeof value.record_kind !== 'string' || !Object.hasOwn(BRAND_KINDS, value.record_kind) || typeof value.permission_status !== 'string' || !Object.hasOwn(BRAND_PERMISSIONS, value.permission_status)
    || typeof value.watch_state !== 'string' || !Object.hasOwn(BRAND_WATCH_STATES, value.watch_state) || value.publication_authorized !== false || value.monitoring_active !== false
    || typeof value.permission_expired !== 'boolean' || typeof value.watch_review_due !== 'boolean'
    || typeof value.permission_scope !== 'string' || value.permission_scope.length > 2000
    || !['permission_until', 'watch_observed_on', 'review_on'].every(key => typeof value[key] === 'string' && validComparisonDate(value[key]))) return false
  if (value.permission_expired !== Boolean(value.permission_until && value.permission_until <= evaluatedOn)) return false
  const pairs = [['brand_permission_expired', value.permission_expired], ['brand_permission_restricted', value.permission_status === 'restricted'], ['brand_permission_withdrawn', value.permission_status === 'withdrawn'], ['brand_watch_observed_reported', value.watch_state === 'observed'], ['brand_watch_mixed_reported', value.watch_state === 'mixed'], ['brand_watch_review_due', value.watch_review_due]]
  if (pairs.some(([issue, required]) => issues.includes(issue) !== required)) return false
  const dateDue = Boolean(value.review_on && value.review_on <= evaluatedOn)
  if (value.watch_review_due && !dateDue) return false
  if ((value.record_kind === 'watch_report' || value.watch_state !== 'unknown' || value.watch_observed_on) && value.watch_review_due !== dateDue) return false
  const future = Boolean(value.watch_observed_on && value.watch_observed_on > evaluatedOn)
  const before = Boolean(value.watch_observed_on && value.review_on && value.review_on < value.watch_observed_on)
  if (issues.includes('brand_watch_observation_future') !== future || (future && !Object.hasOwn(errors, 'watch_observed_on'))) return false
  if (issues.includes('brand_watch_review_before_observation') !== before || (before && !Object.hasOwn(errors, 'review_on'))) return false
  return true
}
export function isBrandReview(value) {
  if (!exact(value, WRAPPER_KEYS) || value.kind !== 'brand' || value.malformed !== false || value.launch_authorized !== false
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
    && isBrandConditions(row.brand_review, value.evaluated_on, row.issues, row.field_errors))
}
