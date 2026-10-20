export const ALTERNATIVE_KINDS = ['unknown', 'direct', 'indirect', 'substitute', 'internal', 'do_nothing', 'complementor', 'platform', 'ecosystem']
export const COMPARISON_RESULTS = ['unknown', 'similar', 'different', 'not_comparable']
export const COMPARISON_FIELDS = ['name', 'criterion', 'own_offer', 'alternative_offer', 'source', 'observed_on', 'limitations']
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const identity = value => typeof value === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(value)
export function validComparisonDate(value) {
  if (value === '') return true
  if (typeof value !== 'string' || !/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(value) || value.startsWith('0000')) return false
  const date = new Date(`${value}T00:00:00.000Z`)
  return !Number.isNaN(date.getTime()) && date.toISOString().slice(0, 10) === value
}
const validRow = row => object(row) && identity(row.id) && Object.keys(row).every(key => ['id', 'kind', 'comparison', ...COMPARISON_FIELDS].includes(key))
  && (!Object.hasOwn(row, 'kind') || ALTERNATIVE_KINDS.includes(row.kind)) && (!Object.hasOwn(row, 'comparison') || COMPARISON_RESULTS.includes(row.comparison))
  && COMPARISON_FIELDS.every(key => !Object.hasOwn(row, key) || typeof row[key] === 'string')
export function comparisonView(value) {
  if (value === undefined) return { items: [], needsRepair: false }
  if (!Array.isArray(value)) return { items: [], needsRepair: true }
  let needsRepair = value.length > 50
  const seen = new Set()
  const items = value.flatMap(row => {
    if (!validRow(row) || seen.has(row.id)) { needsRepair = true; return [] }
    seen.add(row.id)
    return [{ id: row.id, kind: row.kind ?? 'unknown', comparison: row.comparison ?? 'unknown', ...Object.fromEntries(COMPARISON_FIELDS.map(key => [key, row[key] ?? ''])) }]
  })
  return { items, needsRepair }
}
export function updateComparison(value, id, field, answer) {
  if (!Array.isArray(value) || comparisonView(value).needsRepair || !['kind', 'comparison', ...COMPARISON_FIELDS].includes(field) || typeof answer !== 'string' || answer.length > 2000
    || (field === 'kind' && !ALTERNATIVE_KINDS.includes(answer)) || (field === 'comparison' && !COMPARISON_RESULTS.includes(answer))) return value
  return value.map(row => row.id === id ? { ...row, [field]: answer } : row)
}
export function removeComparison(value, id) {
  return Array.isArray(value) && !comparisonView(value).needsRepair ? value.filter(row => row.id !== id) : value
}
export function isComparisonReview(value) {
  if (!object(value) || !['not_provided', 'needs_input', 'needs_review'].includes(value.status)
    || !object(value.counts) || Object.keys(value.counts).length !== ALTERNATIVE_KINDS.length
    || !ALTERNATIVE_KINDS.every(kind => Number.isInteger(value.counts[kind]) && value.counts[kind] >= 0 && value.counts[kind] <= 50)
    || !Array.isArray(value.items) || value.items.length > 50 || new Set(value.items.map(item => item?.id)).size !== value.items.length
    || !value.items.every(item => object(item) && identity(item.id) && ALTERNATIVE_KINDS.includes(item.kind) && ['needs_input', 'needs_review'].includes(item.status)
      && Array.isArray(item.issues) && item.issues.every(issue => typeof issue === 'string'))) return false
  if (!ALTERNATIVE_KINDS.every(kind => value.counts[kind] === value.items.filter(item => item.kind === kind).length)) return false
  return value.status === (!value.items.length ? 'not_provided' : value.items.some(item => item.status === 'needs_input') ? 'needs_input' : 'needs_review')
}
