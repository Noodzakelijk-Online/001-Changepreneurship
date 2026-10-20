import test from 'node:test'
import assert from 'node:assert/strict'
import {
  applyComposedDraft, applyCoverageToDraft, createComponentDrafts, draftFromComponent,
  editComponentDraft, failComponentDraft, getSuggestedComponent, isBuilderCatalogue, isComponentDraftDirty,
  reconcileComponentDrafts, unsavedComponentCount,
} from './ventureBuilderDrafts.js'

const component = (id = 'identity', version = 1) => ({
  id, title: id, phase: 'Direction', inputs: [],
  state: { version, current_state: 'Saved situation', accountable_owner: 'Founder' },
  draft_inputs: { current_state: 'Saved situation', accountable_owner: 'Founder', desired_state: 'Saved outcome' },
  last_result: { status: 'ready_for_review', decision: 'Review the evidence' },
})

test('recommended next component resolves only to a known, different component', () => {
  const first = component('first')
  const second = component('second')
  assert.equal(getSuggestedComponent([first, second], 'second', 'first'), second)
  assert.equal(getSuggestedComponent([first, second], 'first', 'first'), null)
  assert.equal(getSuggestedComponent([first, second], 'missing', 'first'), null)
  assert.equal(getSuggestedComponent([first], null, 'first'), null)
  assert.equal(getSuggestedComponent(null, 'second', 'first'), null)
})

test('opening a saved component does not create an unsaved draft', () => {
  const draft = draftFromComponent(component())
  assert.equal(isComponentDraftDirty(draft), false)
  assert.equal(draft.baseVersion, 1)
  assert.equal(draft.result.decision, 'Review the evidence')
})

test('component switching retains independent drafts, base versions and results', () => {
  const drafts = createComponentDrafts([component('first'), component('second', 7)])
  drafts.first = editComponentDraft(drafts.first, 'desired_state', 'Keep this first edit')
  drafts.second = editComponentDraft(drafts.second, 'desired_state', 'Keep this second edit')
  assert.equal(drafts.first.values.desired_state, 'Keep this first edit')
  assert.equal(drafts.first.baseVersion, 1)
  assert.equal(drafts.second.values.desired_state, 'Keep this second edit')
  assert.equal(drafts.second.baseVersion, 7)
  assert.equal(drafts.first.result, null)
  assert.equal(unsavedComponentCount(drafts), 2)
})

test('nested goal-register answers never share writable data with catalogue or saved baseline', () => {
  const source = component()
  source.draft_inputs.goal_register = { goals: [{ title: 'Original goal', sources: [1, 2] }] }
  const draft = draftFromComponent(source)
  draft.values.goal_register.goals[0].title = 'Local edit'
  assert.equal(source.draft_inputs.goal_register.goals[0].title, 'Original goal')
  assert.equal(draft.savedValues.goal_register.goals[0].title, 'Original goal')
  assert.equal(isComponentDraftDirty(draft), true)
  const newValue = { goals: [{ title: 'Updated goal' }] }
  const updated = editComponentDraft(draft, 'goal_register', newValue)
  newValue.goals[0].title = 'Mutation outside editor'
  assert.equal(updated.values.goal_register.goals[0].title, 'Updated goal')
})

test('reverting an edit removes its unsaved warning and object key order is irrelevant', () => {
  const draft = draftFromComponent(component())
  const edited = editComponentDraft(draft, 'desired_state', 'Temporary edit')
  const reverted = editComponentDraft(edited, 'desired_state', 'Saved outcome')
  assert.equal(isComponentDraftDirty(reverted), false)
  assert.equal(isComponentDraftDirty({ ...draft, values: {
    desired_state: 'Saved outcome', accountable_owner: 'Founder', current_state: 'Saved situation',
  } }), false)
})

test('catalogue refresh preserves dirty answers and marks changed versions stale without rebasing', () => {
  const drafts = createComponentDrafts([component()])
  drafts.identity = editComponentDraft(drafts.identity, 'desired_state', 'Unsaved outcome')
  const refreshed = reconcileComponentDrafts(drafts, [component('identity', 4), component('new')])
  assert.equal(refreshed.identity.values.desired_state, 'Unsaved outcome')
  assert.equal(refreshed.identity.baseVersion, 1)
  assert.equal(refreshed.identity.stale, true)
  assert.equal(refreshed.identity.result, null)
  assert.equal(refreshed.new.baseVersion, 1)
  assert.equal(drafts.identity.stale, false)
})

test('an unchanged catalogue does not reset a conflict, error or saved result', () => {
  const saved = draftFromComponent(component())
  const failed = failComponentDraft(saved, 'Venture facts changed', 409)
  const refreshed = reconcileComponentDrafts({ identity: failed }, [component()])
  assert.equal(refreshed.identity, failed)
  assert.equal(refreshed.identity.error, 'Venture facts changed')
  assert.equal(refreshed.identity.stale, true)
})

test('refreshing a clean component updates source-dependent advice without rebasing inputs', () => {
  const draft = draftFromComponent(component())
  const updated = component()
  updated.last_result = { status: 'needs_review', decision: 'A linked source has expired' }
  const refreshed = reconcileComponentDrafts({ identity: draft }, [updated])
  assert.equal(refreshed.identity.result.status, 'needs_review')
  assert.equal(refreshed.identity.values, draft.values)
  assert.equal(refreshed.identity.baseVersion, 1)
  assert.equal(isComponentDraftDirty(refreshed.identity), false)
})

test('coverage save advances a matching base and keeps unrelated analysis edits', () => {
  const draft = editComponentDraft(draftFromComponent(component()), 'desired_state', 'Still unsaved')
  const updated = component('identity', 2)
  updated.state.current_state = 'Partner delivers'
  updated.draft_inputs.current_state = 'Partner delivers'
  const next = applyCoverageToDraft(draft, updated, 1)
  assert.equal(next.values.current_state, 'Partner delivers')
  assert.equal(next.values.desired_state, 'Still unsaved')
  assert.equal(next.baseVersion, 2)
  assert.equal(next.stale, false)
  assert.equal(next.result, null)
  assert.equal(isComponentDraftDirty(next), true)
})

test('coverage save retains prior analysis only when the server explicitly marks it for review', () => {
  const draft = draftFromComponent(component())
  const updated = component('identity', 2)
  updated.analysis_review = { status: 'needs_review', changed_fields: ['evidence'] }
  const next = applyCoverageToDraft(draft, updated, 1)
  assert.equal(next.result.decision, 'Review the evidence')
  assert.deepEqual(next.analysisReview, updated.analysis_review)
})

test('coverage reload cannot silently rebase an analysis and later coverage save cannot clear staleness', () => {
  const draft = draftFromComponent(component())
  const reloaded = applyCoverageToDraft(draft, component('identity', 9), null)
  assert.equal(reloaded.baseVersion, 1)
  assert.equal(reloaded.stale, true)
  assert.equal(applyCoverageToDraft(reloaded, component('identity', 10), 1).stale, true)
})

test('confirmed compose adopts actual saved values and result, without marking evidence verified', () => {
  const draft = editComponentDraft(draftFromComponent(component()), 'desired_state', ' New outcome ')
  const saved = component('identity', 2)
  saved.draft_inputs.desired_state = 'New outcome'
  const response = { component: saved, status: 'needs_input', missing_inputs: ['Evidence'], decision: 'Add evidence' }
  const next = applyComposedDraft(draft, response, true)
  assert.equal(next.values.desired_state, 'New outcome')
  assert.equal(next.baseVersion, 2)
  assert.equal(next.result.status, 'needs_input')
  assert.equal(isComponentDraftDirty(next), false)
  assert.equal(next.notice, 'saved')
})

test('compose completion cannot claim newer in-flight edits were saved', () => {
  const draft = editComponentDraft(draftFromComponent(component()), 'desired_state', 'Newer local answer')
  const saved = component('identity', 2)
  saved.draft_inputs.desired_state = 'Submitted earlier'
  const next = applyComposedDraft(draft, { component: saved, status: 'ready_for_review' }, false)
  assert.equal(next.values.desired_state, 'Newer local answer')
  assert.equal(next.savedValues.desired_state, 'Submitted earlier')
  assert.equal(next.baseVersion, 2)
  assert.equal(next.result, null)
  assert.equal(isComponentDraftDirty(next), true)
  assert.equal(next.notice, 'saved_with_new_edits')
})

test('request failures preserve drafts and only a conflict makes them stale', () => {
  const draft = editComponentDraft(draftFromComponent(component()), 'current_state', 'Local answer')
  const failed = failComponentDraft(draft, 'Unavailable', 503)
  assert.equal(failed.values.current_state, 'Local answer')
  assert.equal(failed.baseVersion, 1)
  assert.equal(failed.stale, false)
  const conflict = failComponentDraft(failed, 'Changed facts', 409)
  assert.equal(conflict.stale, true)
  assert.equal(conflict.result, null)
  assert.equal(conflict.values.current_state, 'Local answer')
})

test('linked-evidence conflict preserves the editable draft and never rebases or clears a component conflict', () => {
  const draft = editComponentDraft(draftFromComponent(component()), 'current_state', 'Local answer')
  const failed = failComponentDraft(draft, 'Review the changed source', 409, 'linked_evidence')
  assert.equal(failed.stale, false)
  assert.equal(failed.result, null)
  assert.equal(failed.values.current_state, 'Local answer')
  assert.equal(failed.baseVersion, draft.baseVersion)
  assert.equal(failComponentDraft(failed, 'Unknown conflict', 409, 'other').stale, true)
  assert.equal(failComponentDraft({ ...draft, stale: true }, 'Changed source', 409, 'linked_evidence').stale, true)
})

test('explicit reload creates a clean editor from the server without carrying the old conflict', () => {
  const stale = failComponentDraft(editComponentDraft(draftFromComponent(component()), 'current_state', 'Old edit'), 'Conflict', 409)
  const reloaded = draftFromComponent(component('identity', 6))
  assert.equal(stale.values.current_state, 'Old edit')
  assert.equal(reloaded.values.current_state, 'Saved situation')
  assert.equal(reloaded.baseVersion, 6)
  assert.equal(reloaded.error, null)
  assert.equal(reloaded.stale, false)
  assert.equal(isComponentDraftDirty(reloaded), false)
})

test('catalogue validation accepts empty data and rejects malformed or ambiguous identities', () => {
  assert.equal(isBuilderCatalogue({ components: [component()] }), true)
  assert.equal(isBuilderCatalogue({ components: [] }), true)
  for (const data of [null, {}, { components: [null] }, { components: [component(), component()] },
    { components: [{ ...component(), state: null }] }, { components: [{ ...component(), inputs: {} }] }]) {
    assert.equal(isBuilderCatalogue(data), false)
  }
})
