import { CHANNELS_AUXILIARY, CHANNELS_ENUMS, CHANNELS_ISSUES, CHANNELS_TOPICS } from './channelsCopy.js'
import { EVIDENCE_STATUSES, isEvidenceRecords } from './sourceRecords.js'
import { isStrategyDependencyReview } from './strategyDependencies.js'
import { validComparisonDate } from './alternativeComparisons.js'
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const identity = value => typeof value === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(value)
const exact = (value, keys) => object(value) && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key))
const WRAPPER_KEYS = ['kind', 'items', 'evaluated_on', 'next_item_id', 'malformed', 'launch_authorized']
const ROW_KEYS = ['id', 'title', 'status', 'issues', 'field_errors', 'next_action', 'evidence_status', 'linked_evidence', 'dependency_review', 'channels_review']
const DATES = ['starts_on', 'ends_on', 'observed_on', 'access_until', 'conflict_observed_on', 'review_on']
const FACTS = ['access_basis', 'access_scope', 'access_origin', 'availability_scope', 'capacity_limits', 'access_needs', 'alternative_access', 'planned_costs', 'reported_costs', 'cost_scope', 'reported_performance', 'conflict_observation']
const CONDITION_KEYS = [...Object.keys(CHANNELS_ENUMS), ...DATES, ...FACTS, 'access_expired', 'review_due', 'connection_authorized', 'distribution_executed', 'monitoring_active']
const ISSUES = new Set([...Object.keys(CHANNELS_ISSUES), 'dependency_unavailable', 'dependency_needs_review', 'dependency_structure_malformed', 'mixed_findings', 'contradiction_reported', 'finding_not_established', 'review_due', 'needs_evidence', 'needs_input'])
const FIELDS = new Set([...CHANNELS_TOPICS, ...CHANNELS_AUXILIARY, 'evidence_links', 'dependency_relation_ids'])
export function isChannelsConditions(value, evaluatedOn, issues, errors) {
  if (!exact(value, CONDITION_KEYS) || !Object.entries(CHANNELS_ENUMS).every(([key, choices]) => typeof value[key] === 'string' && Object.hasOwn(choices, value[key]))
    || !DATES.every(key => typeof value[key] === 'string' && validComparisonDate(value[key]))
    || !FACTS.every(key => typeof value[key] === 'string' && value[key].length <= 2000)
    || typeof value.access_expired !== 'boolean' || typeof value.review_due !== 'boolean'
    || value.connection_authorized !== false || value.distribution_executed !== false || value.monitoring_active !== false) return false
  const expired = Boolean(value.access_until && value.access_until <= evaluatedOn)
  const due = Boolean(value.review_on && value.review_on <= evaluatedOn)
  if (value.access_expired !== expired || value.review_due !== due) return false
  const reversed = Boolean(value.starts_on && value.ends_on && value.ends_on < value.starts_on)
  const futureConflict = Boolean(value.conflict_observed_on && value.conflict_observed_on > evaluatedOn)
  const beforeConflict = Boolean(value.conflict_observed_on && value.review_on && value.review_on < value.conflict_observed_on)
  const pairs = [
    ['channels_route_state_unknown', value.route_state === 'unknown'], ['channels_route_suspended', value.route_state === 'suspended'], ['channels_route_retired', value.route_state === 'retired'], ['channels_distribution_mode_unknown', value.distribution_mode === 'unknown'], ['channels_start_missing', !value.starts_on], ['channels_window_reversed', reversed],
    ['channels_access_unconfirmed', value.access_status === 'unknown'], ['channels_access_expired', expired], ['channels_access_restricted', value.access_status === 'restricted'], ['channels_access_withdrawn', value.access_status === 'withdrawn'],
    ['channels_availability_unknown', value.availability_state === 'unknown'], ['channels_availability_limited', value.availability_state === 'limited'], ['channels_availability_unavailable', value.availability_state === 'unavailable'],
    ['channels_conflict_observed_reported', value.conflict_state === 'observed'], ['channels_conflict_mixed_reported', value.conflict_state === 'mixed'], ['channels_review_date_missing', !value.review_on], ['channels_review_due', due], ['review_due', due], ['channels_conflict_observation_future', futureConflict], ['channels_conflict_review_before_observation', beforeConflict],
  ]
  if (pairs.some(([issue, required]) => issues.includes(issue) !== Boolean(required))) return false
  if ((reversed && !Object.hasOwn(errors, 'ends_on')) || (futureConflict && !Object.hasOwn(errors, 'conflict_observed_on')) || (beforeConflict && !Object.hasOwn(errors, 'review_on'))) return false
  if (value.observed_on && value.observed_on > evaluatedOn && !Object.hasOwn(errors, 'observed_on')) return false
  if (value.observed_on && value.review_on && value.review_on < value.observed_on && !Object.hasOwn(errors, 'review_on')) return false
  const beforeStart = Boolean(value.observed_on && value.starts_on && value.observed_on < value.starts_on)
  const afterEnd = Boolean(value.observed_on && value.ends_on && value.observed_on > value.ends_on)
  const visibleObservation = ['reported_available', 'limited', 'unavailable'].includes(value.availability_state) || Boolean(value.reported_performance || value.reported_costs)
  for (const [issue, condition] of [['channels_observation_before_start', beforeStart], ['channels_observation_after_end', afterEnd]]) {
    if (issues.includes(issue) && !condition) return false
    // A saved finding can also activate these checks without appearing in this projection.
    if (condition && visibleObservation && !issues.includes(issue)) return false
  }
  if (issues.includes('channels_access_status_incompatible') && value.access_status !== 'not_applicable') return false
  if (['indirect', 'mixed'].includes(value.distribution_mode) && value.access_status === 'not_applicable' && !issues.includes('channels_access_status_incompatible')) return false
  if (issues.includes('channels_distribution_context_needs_review') && value.distribution_mode !== 'direct') return false
  const conflictReported = value.conflict_state !== 'unknown' || Boolean(value.conflict_observation || value.conflict_observed_on)
  if (conflictReported && (!value.conflict_observation || !value.conflict_observed_on) && !issues.includes('channels_conflict_observation_missing')) return false
  return true
}
export function isChannelsReview(value) {
  if (!exact(value, WRAPPER_KEYS) || value.kind !== 'channels' || value.malformed !== false || value.launch_authorized !== false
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
    && row.issues.includes('channels_conflict_needs_evidence') === ((row.channels_review?.conflict_state !== 'unknown' || Boolean(row.channels_review?.conflict_observation || row.channels_review?.conflict_observed_on)) && row.evidence_status !== 'current')
    && isChannelsConditions(row.channels_review, value.evaluated_on, row.issues, row.field_errors))
}
