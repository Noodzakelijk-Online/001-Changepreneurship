const isObject = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const metadata = new Set(['id', 'component_id', 'component_name', 'domain', 'version', 'created_at', 'updated_at'])
const privateFields = new Set(['brain_context', 'brain_context_json', 'applied_concepts', 'applied_knowledge', 'version_history',
  'master_concept_ids', 'master_concept_count', 'master_diagnostic_questions', 'knowledge_unit_ids', 'diagnostic_questions',
  'concept_count', 'catalogue_coverage', 'documented_concepts', 'documented_coverage', 'internal_methods', 'framework_stack', 'version_history_json'])

export function isComponentHistory(value, componentId) {
  if (!isObject(value) || value.component_id !== componentId || !Number.isSafeInteger(value.current_version)
    || value.current_version < 1 || value.history_limit !== 30 || !Array.isArray(value.entries)
    || value.entries.length > 30 || !Number.isSafeInteger(value.omitted_entries) || value.omitted_entries < 0
    || typeof value.has_earlier_gap !== 'boolean') return false
  const versions = new Set()
  return value.entries.every(entry => {
    if (!isObject(entry) || !Number.isSafeInteger(entry.version) || entry.version < 1
      || entry.version > value.current_version || versions.has(entry.version)
      || !(entry.event === null || typeof entry.event === 'string') || !(entry.at === null || typeof entry.at === 'string')
      || !isObject(entry.snapshot) || entry.snapshot.component_id !== componentId) return false
    versions.add(entry.version)
    return true
  })
}

// Object-key order is not a change. Array order remains meaningful (e.g. actions).
function canonical(value) {
  if (Array.isArray(value)) return value.map(canonical)
  if (isObject(value)) return Object.fromEntries(Object.keys(value).filter(key => !privateFields.has(key))
    .sort().map(key => [key, canonical(value[key])]))
  return value
}

export function changedHistoryFields(snapshot, previous) {
  if (!isObject(snapshot) || !isObject(previous)) return null
  return [...new Set([...Object.keys(previous), ...Object.keys(snapshot)])]
    .filter(key => !metadata.has(key) && !privateFields.has(key)
      && JSON.stringify(canonical(previous[key] ?? null)) !== JSON.stringify(canonical(snapshot[key] ?? null)))
}

export function historyRecordFields(snapshot) {
  return Object.entries(snapshot || {}).filter(([key]) => !metadata.has(key) && !privateFields.has(key))
}

export function historyValueFields(value) {
  // A nested goal/evidence ID is part of the saved meaning, not snapshot metadata.
  return Object.entries(value || {}).filter(([key]) => !privateFields.has(key.toLowerCase()))
}

export function historyFieldLabel(key, labels = {}) {
  return labels[key] || key.replaceAll('_', ' ').replace(/^./, letter => letter.toUpperCase())
}

export function historyTimestamp(value, locale) {
  if (typeof value !== 'string' || !Number.isFinite(Date.parse(value))) return null
  const hasZone = /(?:Z|[+-]\d{2}:\d{2})$/i.test(value)
  // Older snapshots have no offset: do not silently invent the user's timezone.
  return { label: hasZone ? new Intl.DateTimeFormat(locale === 'nl' ? 'nl-NL' : 'en-GB', {
    dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC',
  }).format(new Date(value)) : value.replace('T', ' '), hasZone }
}
