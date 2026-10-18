// Foundation editors retain owner/page-local snapshots only. Nothing here is
// persisted in browser storage or rebased by a background source refresh.
const copy = value => structuredClone(value)

export const emptyFoundationClaim = () => ({
  statement: '', evidence_summary: '', source_reference: '', observed_on: '',
  review_on: '', assessment: 'uncertain', evidence_links: [],
})

export function claimFromFoundation(item) {
  const defaults = emptyFoundationClaim()
  const claim = Object.fromEntries(Object.keys(defaults).map(key => [key, copy(item.claim?.[key] ?? defaults[key])]))
  // Preserve the existing selection contract; malformed historic link entries
  // are not submitted as if they were reviewed source identities.
  claim.evidence_links = Array.isArray(claim.evidence_links)
    ? claim.evidence_links.filter(link => link && Number.isSafeInteger(link.id) && link.id > 0 && typeof link.basis === 'string')
    : []
  return claim
}

export function createFoundationDraft(item) {
  const claim = claimFromFoundation(item)
  return { editor: copy(item), claim, savedClaim: copy(claim), error: null, notice: '', mustReload: false }
}

export function retainFoundationDraft(drafts, item) {
  return Object.hasOwn(drafts, item.id) ? drafts : { ...drafts, [item.id]: createFoundationDraft(item) }
}

export function editFoundationDraft(draft, key, value) {
  return { ...draft, claim: { ...draft.claim, [key]: copy(value) }, notice: '' }
}

function sameValue(left, right) {
  if (Object.is(left, right)) return true
  if (!left || !right || typeof left !== 'object' || typeof right !== 'object') return false
  if (Array.isArray(left) !== Array.isArray(right)) return false
  const keys = Object.keys(left)
  return keys.length === Object.keys(right).length
    && keys.every(key => Object.hasOwn(right, key) && sameValue(left[key], right[key]))
}

export function isFoundationDraftDirty(draft) {
  return Boolean(draft) && !sameValue(draft.claim, draft.savedClaim)
}

export function dirtyFoundationCount(drafts) {
  return Object.values(drafts).filter(isFoundationDraftDirty).length
}

export function isFoundationDraftStale(draft, current) {
  return Boolean(draft) && (draft.mustReload || !current
    || draft.editor.basis !== current.basis || draft.editor.base_version !== current.base_version)
}

export function replaceFoundationDraft(drafts, item, notice = '') {
  return { ...drafts, [item.id]: { ...createFoundationDraft(item), notice } }
}

export function failFoundationDraft(draft, error, { mustReload = false, notice = '' } = {}) {
  return { ...draft, error, notice, mustReload: draft.mustReload || mustReload }
}
