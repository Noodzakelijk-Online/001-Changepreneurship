import { EVIDENCE_STATUSES, isEvidenceLinks, isEvidenceRecords } from './sourceRecords.js'
export const SIGNAL_STATES = ['unknown', 'not_observed', 'observed', 'mixed']
export const SIGNAL_PLAN_FIELDS = ['title', 'driver', 'indicator', 'watch_condition', 'limitations']
export const SIGNAL_OBSERVATION_FIELDS = ['latest_observation', 'observed_on', 'source']
export const SIGNAL_RESPONSE_FIELDS = ['possible_consequence', 'planned_response', 'responsible_person', 'review_on']
export const SIGNAL_FIELDS = [...SIGNAL_PLAN_FIELDS, ...SIGNAL_OBSERVATION_FIELDS, ...SIGNAL_RESPONSE_FIELDS]
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const identity = value => typeof value === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(value)
const validRow = row => object(row) && identity(row.id) && Object.keys(row).every(key => ['id', 'reported_state', 'evidence_links', ...SIGNAL_FIELDS].includes(key))
  && (!Object.hasOwn(row, 'reported_state') || SIGNAL_STATES.includes(row.reported_state))
  && SIGNAL_FIELDS.every(key => !Object.hasOwn(row, key) || typeof row[key] === 'string')
  && (!Object.hasOwn(row, 'evidence_links') || isEvidenceLinks(row.evidence_links))
export function signalView(value) {
  if (value === undefined) return { items: [], needsRepair: false }
  if (!Array.isArray(value)) return { items: [], needsRepair: true }
  let needsRepair = value.length > 50
  const seen = new Set()
  const items = value.flatMap(row => {
    if (!validRow(row) || seen.has(row.id)) { needsRepair = true; return [] }
    seen.add(row.id)
    return [{ id: row.id, reported_state: row.reported_state ?? 'unknown', evidence_links: row.evidence_links ?? [], ...Object.fromEntries(SIGNAL_FIELDS.map(key => [key, row[key] ?? ''])) }]
  })
  return { items, needsRepair }
}
export function updateSignal(value, id, field, answer) {
  if (!Array.isArray(value) || signalView(value).needsRepair || !['reported_state', 'evidence_links', ...SIGNAL_FIELDS].includes(field)) return value
  if (field === 'evidence_links' ? !isEvidenceLinks(answer) : typeof answer !== 'string' || (field === 'reported_state' && !SIGNAL_STATES.includes(answer))) return value
  return value.map(row => row.id === id ? { ...row, [field]: answer } : row)
}
export function removeSignal(value, id) {
  return Array.isArray(value) && !signalView(value).needsRepair ? value.filter(row => row.id !== id) : value
}
export function environmentEvidenceCount(register) {
  if (!Array.isArray(register?.items)) return 0
  return register.items.reduce((total, item) => total + (Array.isArray(item?.evidence_links) ? item.evidence_links.length : 0)
    + (Array.isArray(item?.early_warning_signals) ? item.early_warning_signals.reduce((count, signal) => count + (Array.isArray(signal?.evidence_links) ? signal.evidence_links.length : 0), 0) : 0), 0)
}
export function isSignalReview(value) {
  if (!object(value) || !['not_provided', 'needs_input', 'needs_review'].includes(value.status) || !Array.isArray(value.items) || value.items.length > 50
    || new Set(value.items.map(row => row?.id)).size !== value.items.length) return false
  if (!value.items.every(row => object(row) && identity(row.id) && typeof row.title === 'string' && SIGNAL_STATES.includes(row.reported_state)
    && ['needs_input', 'needs_review'].includes(row.status) && typeof row.review_due === 'boolean'
    && Array.isArray(row.issues) && row.issues.every(issue => typeof issue === 'string')
    && object(row.field_errors) && Object.values(row.field_errors).every(error => typeof error === 'string')
    && EVIDENCE_STATUSES.includes(row.evidence_status) && isEvidenceRecords(row.linked_evidence, 20)
    && (row.evidence_status === 'unlinked' ? !row.linked_evidence.length : row.evidence_status === 'unavailable' || row.linked_evidence.length > 0))) return false
  return value.status === (!value.items.length ? 'not_provided' : value.items.some(row => row.status === 'needs_input') ? 'needs_input' : 'needs_review')
}
