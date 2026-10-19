// Page-local editor state only. Never write founder answers to browser storage.
const copy = value => structuredClone(value)

function sameValue(left, right) {
  if (Object.is(left, right)) return true
  if (!left || !right || typeof left !== 'object' || typeof right !== 'object') return false
  if (Array.isArray(left) !== Array.isArray(right)) return false
  const keys = Object.keys(left)
  return keys.length === Object.keys(right).length
    && keys.every(key => Object.hasOwn(right, key) && sameValue(left[key], right[key]))
}

export function draftFromComponent(component) {
  const inputs = component.draft_inputs || {}
  return {
    values: copy(inputs),
    savedValues: copy(inputs),
    baseVersion: component.state.version,
    result: copy(component.last_result || null),
    analysisReview: copy(component.analysis_review || null),
    stale: false,
    error: null,
    notice: '',
  }
}

export function createComponentDrafts(components) {
  return Object.fromEntries(components.map(component => [component.id, draftFromComponent(component)]))
}

export function getSuggestedComponent(components, suggestedId, selectedId) {
  if (typeof suggestedId !== 'string' || !suggestedId || suggestedId === selectedId || !Array.isArray(components)) return null
  return components.find(component => component?.id === suggestedId) || null
}

export function isComponentDraftDirty(draft) {
  return Boolean(draft) && !sameValue(draft.values, draft.savedValues)
}

export function unsavedComponentCount(drafts) {
  return Object.values(drafts).filter(isComponentDraftDirty).length
}

export function editComponentDraft(draft, key, value) {
  return { ...draft, values: { ...draft.values, [key]: copy(value) }, result: null, notice: '' }
}

// A catalogue refresh can discover a conflict, but cannot accept a newer base
// version on the founder's behalf or replace an answer currently being edited.
export function reconcileComponentDrafts(drafts, components) {
  const next = { ...drafts }
  for (const component of components) {
    const previous = drafts[component.id]
    if (!previous) next[component.id] = draftFromComponent(component)
    else if (component.state.version !== previous.baseVersion) {
      next[component.id] = { ...previous, stale: true, result: null,
        analysisReview: copy(component.analysis_review || null), notice: 'facts_changed' }
    } else if (!previous.stale && !isComponentDraftDirty(previous)) {
      // Source freshness can change a goal review without a component write.
      // Refresh advisory results without rebasing or replacing editable inputs.
      next[component.id] = { ...previous, result: copy(component.last_result || null),
        analysisReview: copy(component.analysis_review || null) }
    }
  }
  return next
}

export function applyCoverageToDraft(draft, component, savedBaseVersion) {
  const currentFacts = {
    current_state: component.state.current_state || '',
    accountable_owner: component.state.accountable_owner || '',
  }
  const sameBase = !draft.stale && savedBaseVersion === draft.baseVersion
  return {
    ...draft,
    values: { ...draft.values, ...currentFacts },
    savedValues: copy(component.draft_inputs || {}),
    baseVersion: sameBase ? component.state.version : draft.baseVersion,
    stale: !sameBase,
    result: sameBase && component.analysis_review?.status === 'needs_review'
      ? copy(component.last_result || draft.result || null)
      : null,
    analysisReview: copy(component.analysis_review || null),
    error: sameBase ? null : draft.error,
    notice: sameBase ? 'coverage_saved' : 'facts_changed',
  }
}

// A successful request saves the submitted snapshot, not edits made while the
// request was in flight. Keep the revision fence and report that distinction.
export function applyComposedDraft(draft, response, unchangedSinceSubmit) {
  const saved = draftFromComponent(response.component)
  return {
    ...saved,
    values: unchangedSinceSubmit ? saved.values : draft.values,
    result: unchangedSinceSubmit ? copy(response) : null,
    notice: unchangedSinceSubmit ? 'saved' : 'saved_with_new_edits',
  }
}

export function failComponentDraft(draft, error, status, conflictKind) {
  return {
    ...draft,
    error,
    // A changed linked source can be explicitly re-reviewed in this draft.
    // Unknown conflicts remain fail-closed; never clear existing staleness.
    stale: draft.stale || (status === 409 && conflictKind !== 'linked_evidence'),
    result: status === 409 ? null : draft.result,
    notice: '',
  }
}

export function isBuilderCatalogue(data) {
  return Boolean(data) && Array.isArray(data.components)
    && data.components.every(component => component && typeof component.id === 'string'
      && typeof component.title === 'string' && typeof component.phase === 'string'
      && Array.isArray(component.inputs) && Number.isSafeInteger(component.state?.version)
      && component.state.version >= 0)
    && new Set(data.components.map(component => component.id)).size === data.components.length
}
