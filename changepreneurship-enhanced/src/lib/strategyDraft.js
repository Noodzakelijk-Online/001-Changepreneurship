import { isEvidenceLinks } from './sourceRecords.js'
export const OPTION_FIELDS = ['title', 'approach', 'expected_outcome', 'trade_off', 'resources_required', 'dependencies', 'risks', 'reversibility', 'selection_criteria']
export const CONDITION_FIELDS = ['title', 'condition', 'observation', 'observed_on', 'source', 'limitations', 'responsible_person', 'review_on']
export const INTENDED_DECISIONS = ['unknown', 'continue', 'reconsider', 'pivot', 'abandon']
export const CONDITION_STATES = ['unknown', 'not_observed', 'observed', 'mixed']
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const identity = value => typeof value === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(value)
const fields = kind => kind === 'options' ? OPTION_FIELDS : CONDITION_FIELDS
const enums = kind => kind === 'options' ? {} : { intended_decision: INTENDED_DECISIONS, reported_state: CONDITION_STATES }
const validRow = (row, kind) => object(row) && identity(row.id) && Object.keys(row).every(key => ['id', 'evidence_links', ...fields(kind), ...Object.keys(enums(kind))].includes(key))
  && fields(kind).every(key => !Object.hasOwn(row, key) || typeof row[key] === 'string')
  && Object.entries(enums(kind)).every(([key, choices]) => !Object.hasOwn(row, key) || choices.includes(row[key]))
  && (!Object.hasOwn(row, 'evidence_links') || isEvidenceLinks(row.evidence_links))
export function strategyRowsView(value, kind) {
  if (value === undefined) return { items: [], needsRepair: false }
  if (!['options', 'conditions'].includes(kind) || !Array.isArray(value)) return { items: [], needsRepair: true }
  let needsRepair = value.length > 50
  const seen = new Set()
  const items = value.flatMap(row => {
    if (!validRow(row, kind) || seen.has(row.id)) { needsRepair = true; return [] }
    seen.add(row.id)
    return [{ id: row.id, evidence_links: row.evidence_links ?? [], ...Object.fromEntries(fields(kind).map(key => [key, row[key] ?? ''])), ...Object.fromEntries(Object.keys(enums(kind)).map(key => [key, row[key] ?? 'unknown'])) }]
  })
  return { items, needsRepair }
}
export function updateStrategyRow(value, id, field, answer, kind) {
  if (!Array.isArray(value) || strategyRowsView(value, kind).needsRepair || !['evidence_links', ...fields(kind), ...Object.keys(enums(kind))].includes(field)) return value
  if (field === 'evidence_links' ? !isEvidenceLinks(answer) : typeof answer !== 'string' || (enums(kind)[field] && !enums(kind)[field].includes(answer))) return value
  return value.map(row => row.id === id ? { ...row, [field]: answer } : row)
}
export function removeStrategyRow(value, id, kind, selectedOptionId = '') {
  return Array.isArray(value) && !strategyRowsView(value, kind).needsRepair && !(kind === 'options' && id === selectedOptionId) ? value.filter(row => row.id !== id) : value
}
export function strategySelectionView(value, options) {
  const view = strategyRowsView(options, 'options')
  const selectedId = value === undefined ? '' : value
  const needsRepair = view.needsRepair || (selectedId !== '' && !identity(selectedId))
  return { selectedId: typeof selectedId === 'string' ? selectedId : '', unavailable: !needsRepair && selectedId !== '' && !view.items.some(row => row.id === selectedId), needsRepair }
}
export function strategyEvidenceCount(register) {
  if (!Array.isArray(register?.items)) return 0
  return register.items.reduce((total, item) => total + (Array.isArray(item?.evidence_links) ? item.evidence_links.length : 0)
    + ['decision_options', 'decision_conditions'].reduce((sum, key) => sum + (Array.isArray(item?.[key]) ? item[key].reduce((n, row) => n + (Array.isArray(row?.evidence_links) ? row.evidence_links.length : 0), 0) : 0), 0), 0)
}
