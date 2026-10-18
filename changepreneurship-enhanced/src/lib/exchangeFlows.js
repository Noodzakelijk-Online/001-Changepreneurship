export const FLOW_KINDS = ['unknown', 'resource', 'information', 'money']
export const FLOW_FIELDS = ['from_party', 'to_party', 'description', 'condition', 'risk_owner']
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const validRow = row => object(row) && typeof row.id === 'string' && /^[a-zA-Z0-9_-]{1,80}$/.test(row.id)
  && Object.keys(row).every(key => ['id', 'kind', ...FLOW_FIELDS].includes(key))
  && (!Object.hasOwn(row, 'kind') || FLOW_KINDS.includes(row.kind))
  && FLOW_FIELDS.every(key => !Object.hasOwn(row, key) || (typeof row[key] === 'string' && row[key].length <= 2000))

// Read-only projection; malformed original rows are never replaced with this.
export function exchangeFlowView(value) {
  if (value === undefined) return { flows: [], needsRepair: false }
  if (!Array.isArray(value)) return { flows: [], needsRepair: true }
  let needsRepair = value.length > 50
  const seen = new Set()
  const flows = value.flatMap(row => {
    if (!validRow(row) || seen.has(row.id)) { needsRepair = true; return [] }
    seen.add(row.id)
    return [{ id: row.id, kind: row.kind ?? 'unknown', ...Object.fromEntries(FLOW_FIELDS.map(key => [key, row[key] ?? ''])) }]
  })
  return { flows, needsRepair }
}
export function updateExchangeFlow(value, id, field, answer) {
  if (!Array.isArray(value) || exchangeFlowView(value).needsRepair || !['kind', ...FLOW_FIELDS].includes(field)
    || typeof answer !== 'string' || answer.length > 2000 || (field === 'kind' && !FLOW_KINDS.includes(answer))) return value
  return value.map(row => row.id === id ? { ...row, [field]: answer } : row)
}
export function removeExchangeFlow(value, id) {
  return Array.isArray(value) && !exchangeFlowView(value).needsRepair ? value.filter(row => row.id !== id) : value
}
