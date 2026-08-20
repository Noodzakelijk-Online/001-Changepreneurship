import assert from 'node:assert/strict'
import test from 'node:test'

import { canAdvanceWithDeliverable } from './phaseDeliverableLifecycle.js'
import {
  phaseRetryResultsSucceeded,
  runRevisionBoundGeneration,
} from './phaseDeliverableRevision.js'

const deferred = () => {
  let resolve
  const promise = new Promise(next => { resolve = next })
  return { promise, resolve }
}

test('edit, save failure, retry, regeneration, and advance stay revision-bound', async () => {
  let revision = 0
  const staleDeliverable = { decision: 'OLD_RESULT' }
  const staleDeliverableRevision = 0
  let submitCalls = 0

  revision += 1
  const failed = await runRevisionBoundGeneration({
    expectedRevision: revision,
    flush: async () => ({ success: false, error: 'offline' }),
    getCurrentRevision: () => revision,
    submit: async () => {
      submitCalls += 1
      return { success: true }
    },
  })

  assert.equal(failed.success, false)
  assert.equal(failed.error, 'offline')
  assert.equal(submitCalls, 0)
  assert.equal(canAdvanceWithDeliverable({
    deliverable: staleDeliverableRevision === revision
      ? staleDeliverable
      : null,
    saveState: { status: 'error' },
    status: 'error',
  }), false)
  assert.equal(phaseRetryResultsSucceeded([
    [{ success: true }],
    { success: true },
  ]), true)

  const regenerated = await runRevisionBoundGeneration({
    expectedRevision: revision,
    flush: async () => ({ success: true }),
    getCurrentRevision: () => revision,
    submit: async () => {
      submitCalls += 1
      return {
        success: true,
        data: { result: { decision: 'LATEST_RESULT' } },
      }
    },
  })
  const deliverable = regenerated.result.data.result
  const deliverableRevision = revision

  assert.equal(regenerated.success, true)
  assert.equal(submitCalls, 1)
  assert.equal(canAdvanceWithDeliverable({
    deliverable: deliverableRevision === revision ? deliverable : null,
    saveState: { status: 'saved' },
    status: 'ready',
  }), true)
})

test('an edit during generation discards the superseded result and regenerates latest answers', async () => {
  let revision = 4
  const oldSubmit = deferred()
  const oldGeneration = runRevisionBoundGeneration({
    expectedRevision: revision,
    flush: async () => ({ success: true }),
    getCurrentRevision: () => revision,
    submit: () => oldSubmit.promise,
  })

  revision = 5
  oldSubmit.resolve({
    success: true,
    data: { result: { decision: 'SUPERSEDED' } },
  })
  assert.deepEqual(await oldGeneration, { stale: true, success: false })

  const latestGeneration = await runRevisionBoundGeneration({
    expectedRevision: revision,
    flush: async () => ({ success: true }),
    getCurrentRevision: () => revision,
    submit: async () => ({
      success: true,
      data: { result: { decision: 'LATEST' } },
    }),
  })

  assert.equal(latestGeneration.success, true)
  assert.equal(latestGeneration.result.data.result.decision, 'LATEST')
})
