import assert from 'node:assert/strict'
import test from 'node:test'

import {
  advancePhaseEditRevision,
  canApplyHydratedPhase,
  canEditAssessment,
  capturePhaseEditRevisions,
  createAssessmentHydrationState,
  isAssessmentHydratedForOwner,
  resolveAssessmentHydrationBatch,
} from './assessmentHydrationState.js'

test('slow hydration cannot overwrite a phase edited after the request began', () => {
  const revisions = {}
  const snapshot = capturePhaseEditRevisions(revisions)

  advancePhaseEditRevision(revisions, 'self_discovery')

  assert.equal(
    canApplyHydratedPhase({
      currentRevisions: revisions,
      phase: 'self_discovery',
      snapshotRevisions: snapshot,
    }),
    false,
  )
  assert.equal(
    canApplyHydratedPhase({
      currentRevisions: revisions,
      phase: 'idea_discovery',
      snapshotRevisions: snapshot,
    }),
    true,
  )
})

test('a phase with a failed response load is never committed as an empty phase', () => {
  assert.equal(
    canApplyHydratedPhase({
      currentRevisions: {},
      phase: 'market_research',
      responseLoadSucceeded: false,
      snapshotRevisions: {},
    }),
    false,
  )
})

test('editing stays blocked until hydration succeeds for the active owner', () => {
  const ownerALoading = createAssessmentHydrationState('owner-a')
  const ownerAReady = createAssessmentHydrationState('owner-a', 'ready')
  const ownerANewSession = createAssessmentHydrationState(
    'owner-a',
    'ready',
    'owner-a:2',
  )

  assert.equal(isAssessmentHydratedForOwner(ownerALoading, 'owner-a'), false)
  assert.equal(isAssessmentHydratedForOwner(ownerAReady, 'owner-b'), false)
  assert.equal(isAssessmentHydratedForOwner(ownerAReady, 'owner-a'), true)
  assert.equal(
    isAssessmentHydratedForOwner(ownerANewSession, 'owner-a', 'owner-a:1'),
    false,
  )
  assert.equal(
    canEditAssessment({
      hydrationState: ownerALoading,
      isAuthenticated: true,
      ownerId: 'owner-a',
    }),
    false,
  )
  assert.equal(
    canEditAssessment({
      hydrationState: ownerAReady,
      isAuthenticated: true,
      ownerId: 'owner-a',
    }),
    true,
  )
})

test('one failed phase makes a hydration batch commit nothing', () => {
  const outcome = resolveAssessmentHydrationBatch([
    {
      assessmentId: 10,
      payload: { responses: { general: { q1: 'saved' } } },
      phaseId: 'self_discovery',
      success: true,
    },
    {
      phaseId: 'idea_discovery',
      success: false,
    },
  ])

  assert.deepEqual(outcome, {
    assessmentIds: {},
    phasePayloads: {},
    success: false,
  })
})
