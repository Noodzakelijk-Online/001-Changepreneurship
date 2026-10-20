import { ECONOMIC_AUXILIARY, ECONOMIC_ISSUES, ECONOMIC_TOPICS } from './economicCopy.js'
import { EVIDENCE_STATUSES, isEvidenceRecords } from './sourceRecords.js'
import { isStrategyDependencyReview } from './strategyDependencies.js'
import { validComparisonDate } from './alternativeComparisons.js'
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const identity = value => typeof value === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(value)
const ISSUES = new Set([...Object.keys(ECONOMIC_ISSUES), 'dependency_unavailable', 'dependency_needs_review', 'dependency_structure_malformed', 'mixed_findings', 'contradiction_reported', 'finding_not_established', 'review_due', 'needs_evidence', 'needs_input'])
const FIELDS = new Set([...ECONOMIC_TOPICS, ...ECONOMIC_AUXILIARY, 'evidence_links', 'dependency_relation_ids'])
export function isEconomicArrangementReview(value) {
  if (!object(value) || value.kind !== 'economic' || value.malformed !== false || value.launch_authorized !== false
    || typeof value.evaluated_on !== 'string' || !value.evaluated_on || !validComparisonDate(value.evaluated_on)
    || !Array.isArray(value.items) || value.items.length > 50 || new Set(value.items.map(row => row?.id)).size !== value.items.length
    || !(value.next_item_id === null || (identity(value.next_item_id) && value.items.some(row => row?.id === value.next_item_id)))) return false
  return value.items.every(row => object(row) && identity(row.id) && typeof row.title === 'string'
    && ['needs_input', 'needs_review'].includes(row.status) && typeof row.next_action === 'string'
    && Array.isArray(row.issues) && row.issues.every(issue => ISSUES.has(issue))
    && object(row.field_errors) && Object.entries(row.field_errors).every(([key, error]) => FIELDS.has(key) && typeof error === 'string')
    && row.status === (Object.keys(row.field_errors).length ? 'needs_input' : 'needs_review')
    && EVIDENCE_STATUSES.includes(row.evidence_status) && isEvidenceRecords(row.linked_evidence, 20)
    && (row.evidence_status === 'unlinked' ? !row.linked_evidence.length : row.evidence_status === 'unavailable' || row.linked_evidence.length > 0)
    && (row.evidence_status !== 'current' || row.linked_evidence.every(source => source.condition === 'current' && ['DIRECT', 'BEHAVIORAL'].includes(source.strength) && source.collected_at !== null && source.stale_at !== null))
    && isStrategyDependencyReview(row.dependency_review))
}
