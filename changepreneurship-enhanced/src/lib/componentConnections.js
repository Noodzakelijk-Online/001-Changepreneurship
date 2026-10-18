const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const identity = value => typeof value === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(value)
const basis = value => typeof value === 'string' && /^[a-f0-9]{64}$/.test(value)
const count = value => Number.isSafeInteger(value) && value >= 0
const reviewDate = value => typeof value === 'string' && (value === '' || (/^\d{4}-\d{2}-\d{2}$/.test(value)
  && !Number.isNaN(Date.parse(value)) && new Date(value).toISOString().slice(0, 10) === value))
export const CONNECTION_TYPES = ['depends_on', 'informed_by', 'conflicts_with']
const review = row => ['current', 'needs_review'].includes(row.status) && Array.isArray(row.issues)
  && row.issues.every(issue => typeof issue === 'string')
const unique = (rows, key) => new Set(rows.map(row => row[key])).size === rows.length
const targetPreview = value => object(value) && typeof value.definition === 'string' && Boolean(value.definition.trim())
  && ['applicability', 'maturity_level', 'confidence_level', 'current_state', 'desired_state', 'accountable_owner']
    .every(key => Object.hasOwn(value, key) && (value[key] === null || typeof value[key] === 'string'))

export function connectionPayloadValid(value, componentId) {
  return object(value) && value.component_id === componentId && Number.isSafeInteger(value.base_version) && value.base_version >= 1
    && typeof value.writable === 'boolean' && value.launch_authorized === false
    && count(value.legacy_count) && count(value.malformed_count)
    && object(value.summary) && ['total', 'needs_review', 'current'].every(key => count(value.summary[key]))
    && Array.isArray(value.relations) && value.relations.every(row => object(row) && identity(row.id)
      && CONNECTION_TYPES.includes(row.type) && identity(row.target_component_id) && row.target_component_id !== componentId
      && typeof row.rationale === 'string' && reviewDate(row.review_on) && basis(row.reviewed_basis)
      && (typeof row.target_title === 'string' || (row.target_title === null && row.current_basis === null && row.status === 'needs_review' && Array.isArray(row.issues) && row.issues.includes('target_unavailable')))
      && (row.current_basis === null || basis(row.current_basis)) && review(row))
    && unique(value.relations, 'id')
    && Array.isArray(value.targets) && value.targets.every(row => object(row) && identity(row.component_id)
      && row.component_id !== componentId && typeof row.title === 'string' && basis(row.basis) && typeof row.applicability === 'string'
      && targetPreview(row.preview))
    && unique(value.targets, 'component_id')
    && Array.isArray(value.incoming) && value.incoming.every(row => object(row) && identity(row.source_component_id)
      && typeof row.source_title === 'string' && identity(row.id) && CONNECTION_TYPES.includes(row.type) && review(row))
}

export function writableConnection(row) {
  return Object.fromEntries(['id', 'type', 'target_component_id', 'rationale', 'review_on', 'reviewed_basis'].map(key => [key, row[key]]))
}

export function connectionDraftFrom(payload) {
  const relations = payload.relations.map(writableConnection)
  return { baseVersion: payload.base_version, relations, savedRelations: structuredClone(relations), stale: false }
}

export function connectionDraftDirty(draft) {
  return Boolean(draft) && JSON.stringify(draft.relations) !== JSON.stringify(draft.savedRelations)
}

export function refreshConnectionDraft(draft, payload) {
  return { ...draft, stale: draft.stale || payload.base_version !== draft.baseVersion }
}

export function connectionFailure(draft, status, kind) {
  return { ...draft, stale: draft.stale || (status === 409 && kind !== 'linked_evidence') }
}

// Connections do not edit analysis answers. Unlike a coverage save, they must
// not copy even common owner/situation fields over unsaved analysis input.
export function applyConnectionsToAnalysis(draft, component, submittedBaseVersion) {
  const sameBase = !draft.stale && submittedBaseVersion === draft.baseVersion
  return { ...draft, savedValues: structuredClone(component.draft_inputs || {}),
    baseVersion: sameBase ? component.state.version : draft.baseVersion,
    stale: !sameBase,
    result: sameBase && component.analysis_review?.status === 'needs_review'
      ? structuredClone(component.last_result || draft.result || null)
      : null,
    analysisReview: structuredClone(component.analysis_review || null),
    error: sameBase ? null : draft.error,
    notice: sameBase ? 'connections_saved' : 'facts_changed' }
}
