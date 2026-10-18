import test from 'node:test'
import assert from 'node:assert/strict'
import {
  claimFromFoundation, createFoundationDraft, dirtyFoundationCount, editFoundationDraft,
  failFoundationDraft, isFoundationDraftDirty, isFoundationDraftStale,
  replaceFoundationDraft, retainFoundationDraft,
} from './foundationDrafts.js'

const criterion = (id = 'boundary', version = 1, basis = 'facts-v1') => ({
  id, title: id, question: 'What supports this answer?', base_version: version, basis,
  status: 'documented', reasons: [], component_facts: [{ id: 'identity', facts: { current_state: 'Saved facts' } }],
  claim: { statement: 'Saved answer', evidence_summary: 'Observed behavior', source_reference: 'Interview',
    observed_on: '2026-09-10', review_on: '2026-10-10', assessment: 'uncertain', evidence_links: [{ id: 4, basis: 'source-v1' }] },
})

test('opening an existing report is clean and preserves its source and version snapshot', () => {
  const draft = createFoundationDraft(criterion())
  assert.equal(isFoundationDraftDirty(draft), false)
  assert.equal(draft.editor.base_version, 1)
  assert.equal(draft.editor.basis, 'facts-v1')
  assert.deepEqual(draft.claim.evidence_links, [{ id: 4, basis: 'source-v1' }])
})

test('criterion switching retains all unsaved claims and their captured snapshots', () => {
  let drafts = retainFoundationDraft({}, criterion('first'))
  drafts.first = editFoundationDraft(drafts.first, 'statement', 'Unsaved first answer')
  drafts = retainFoundationDraft(drafts, criterion('second', 3))
  drafts.second = editFoundationDraft(drafts.second, 'source_reference', 'Unsaved source')
  const previous = drafts.first
  drafts = retainFoundationDraft(drafts, criterion('first', 7, 'new facts'))
  assert.equal(drafts.first, previous)
  assert.equal(drafts.first.claim.statement, 'Unsaved first answer')
  assert.equal(drafts.first.editor.base_version, 1)
  assert.equal(drafts.first.editor.basis, 'facts-v1')
  assert.equal(drafts.second.editor.base_version, 3)
  assert.equal(dirtyFoundationCount(drafts), 2)
})

test('returning to a previously opened clean criterion also cannot silently accept newer facts', () => {
  const drafts = retainFoundationDraft({}, criterion())
  const revisited = retainFoundationDraft(drafts, criterion('boundary', 2, 'changed facts'))
  assert.equal(revisited.boundary.editor.basis, 'facts-v1')
  assert.equal(isFoundationDraftStale(revisited.boundary, criterion('boundary', 2, 'changed facts')), true)
})

test('draft edits do not mutate source reports, saved baselines or external linked-source arrays', () => {
  const source = criterion()
  const draft = createFoundationDraft(source)
  draft.claim.evidence_links[0].basis = 'local source version'
  draft.editor.component_facts[0].facts.current_state = 'local snapshot edit'
  assert.equal(source.claim.evidence_links[0].basis, 'source-v1')
  assert.equal(draft.savedClaim.evidence_links[0].basis, 'source-v1')
  assert.equal(source.component_facts[0].facts.current_state, 'Saved facts')
  const links = [{ id: 8, basis: 'source-v2' }]
  const edited = editFoundationDraft(draft, 'evidence_links', links)
  links[0].basis = 'outside mutation'
  assert.equal(edited.claim.evidence_links[0].basis, 'source-v2')
})

test('reverting changes clears the dirty state without pretending the report is verified', () => {
  const draft = createFoundationDraft(criterion())
  const edit = editFoundationDraft(draft, 'statement', 'Temporary answer')
  assert.equal(isFoundationDraftDirty(edit), true)
  const reverted = editFoundationDraft(edit, 'statement', 'Saved answer')
  assert.equal(isFoundationDraftDirty(reverted), false)
  assert.equal(reverted.claim.assessment, 'uncertain')
})

test('selecting or acknowledging a new evidence identity remains an unsaved edit', () => {
  const draft = createFoundationDraft(criterion())
  const edited = editFoundationDraft(draft, 'evidence_links', [{ id: 4, basis: 'reviewed-source-v2' }])
  assert.equal(isFoundationDraftDirty(edited), true)
  assert.equal(edited.editor.basis, 'facts-v1')
  assert.equal(edited.savedClaim.evidence_links[0].basis, 'source-v1')
})

test('changed or unavailable canonical criteria block saving old snapshots', () => {
  const draft = createFoundationDraft(criterion())
  assert.equal(isFoundationDraftStale(draft, criterion()), false)
  assert.equal(isFoundationDraftStale(draft, criterion('boundary', 2)), true)
  assert.equal(isFoundationDraftStale(draft, criterion('boundary', 1, 'new facts')), true)
  assert.equal(isFoundationDraftStale(draft, undefined), true)
  assert.equal(isFoundationDraftStale(null, criterion()), false)
})

test('save failure preserves the answers and a conflict survives switching until explicit reload', () => {
  const edited = editFoundationDraft(createFoundationDraft(criterion()), 'statement', 'Do not lose this')
  const failed = failFoundationDraft(edited, 'Venture facts changed', { mustReload: true })
  assert.equal(failed.claim.statement, 'Do not lose this')
  assert.equal(isFoundationDraftDirty(failed), true)
  assert.equal(isFoundationDraftStale(failed, criterion()), true)
  const drafts = retainFoundationDraft({ boundary: failed }, criterion())
  assert.equal(drafts.boundary.error, 'Venture facts changed')
  assert.equal(drafts.boundary.mustReload, true)
})

test('ordinary request failure does not mark unchanged canonical facts stale', () => {
  const failed = failFoundationDraft(createFoundationDraft(criterion()), 'Temporarily unavailable')
  assert.equal(isFoundationDraftStale(failed, criterion()), false)
})

test('superseded save confirmation cannot claim the current editor is saved or silently rebase it', () => {
  const edited = editFoundationDraft(createFoundationDraft(criterion()), 'statement', 'Unsaved answer')
  const superseded = failFoundationDraft(edited, null, { mustReload: true, notice: 'Reload before editing again' })
  assert.equal(isFoundationDraftDirty(superseded), true)
  assert.equal(superseded.editor.base_version, 1)
  assert.equal(isFoundationDraftStale(superseded, criterion()), true)
})

test('explicit reload or confirmed save replaces only the selected criterion', () => {
  const drafts = {
    first: editFoundationDraft(createFoundationDraft(criterion('first')), 'statement', 'Unsaved first'),
    second: editFoundationDraft(createFoundationDraft(criterion('second')), 'statement', 'Unsaved second'),
  }
  const replaced = replaceFoundationDraft(drafts, criterion('first', 4, 'new facts'), 'Saved report loaded')
  assert.equal(replaced.first.claim.statement, 'Saved answer')
  assert.equal(replaced.first.editor.base_version, 4)
  assert.equal(replaced.first.notice, 'Saved report loaded')
  assert.equal(isFoundationDraftDirty(replaced.first), false)
  assert.equal(replaced.second, drafts.second)
  assert.equal(dirtyFoundationCount(replaced), 1)
})

test('blank criteria start clean and malformed historic evidence links use the existing safe filter', () => {
  const blank = criterion()
  blank.claim = null
  assert.equal(isFoundationDraftDirty(createFoundationDraft(blank)), false)
  const malformed = criterion()
  malformed.claim.evidence_links = [null, { id: -1, basis: 'bad' }, { id: 4, basis: 'kept' }, { id: 5, basis: 99 }]
  assert.deepEqual(claimFromFoundation(malformed).evidence_links, [{ id: 4, basis: 'kept' }])
})
