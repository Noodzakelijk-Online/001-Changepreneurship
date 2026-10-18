import { validComparisonDate } from './alternativeComparisons.js'
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const identity = value => Number.isSafeInteger(value) && value > 0 && value <= 2147483647
const basis = value => typeof value === 'string' && /^[a-f0-9]{64}$/.test(value)
export const EVIDENCE_STATUSES = ['unlinked', 'unavailable', 'stale', 'undated', 'weak', 'changed', 'current']
export function isEvidenceLinks(value) {
  return Array.isArray(value) && value.length <= 20 && new Set(value.map(link => link?.id)).size === value.length
    && value.every(link => object(link) && Object.keys(link).length === 2 && identity(link.id) && basis(link.basis))
}
export function isEvidenceRecords(value, maximum = 50) {
  return Array.isArray(value) && value.length <= maximum && new Set(value.map(row => row?.id)).size === value.length
    && value.every(row => object(row) && identity(row.id) && basis(row.basis) && typeof row.description === 'string' && ['DESK_RESEARCH', 'AI_RESEARCH', 'INDIRECT', 'DIRECT', 'BEHAVIORAL'].includes(row.strength)
      && ['current', 'stale', 'undated', 'weak'].includes(row.condition)
      && (row.collected_at === null || (typeof row.collected_at === 'string' && row.collected_at !== '' && validComparisonDate(row.collected_at)))
      && (row.stale_at === null || (typeof row.stale_at === 'string' && /^\d{4}-\d{2}-\d{2}T/.test(row.stale_at) && validComparisonDate(row.stale_at.slice(0, 10)) && !Number.isNaN(Date.parse(row.stale_at)))))
}
export function isEvidencePage(value, after = null) {
  if (!object(value) || !isEvidenceRecords(value.evidence_options) || (after !== null && !identity(after))
    || !(value.next_evidence_cursor === null || identity(value.next_evidence_cursor))) return false
  const rows = value.evidence_options
  if (rows.some((row, index) => (after !== null && row.id >= after) || (index > 0 && row.id >= rows[index - 1].id))) return false
  return value.next_evidence_cursor === null || (rows.length === 50 && value.next_evidence_cursor === rows.at(-1).id && (after === null || value.next_evidence_cursor < after))
}
