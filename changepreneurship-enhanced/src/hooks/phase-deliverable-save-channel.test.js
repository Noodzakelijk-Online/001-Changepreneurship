import assert from 'node:assert/strict'
import test from 'node:test'

import {
  clearPhaseDeliverableDirty,
  createPhaseDeliverableSaveChannelRegistry,
  enqueuePhaseDeliverableGeneration,
  enqueuePhaseDeliverableSave,
  isPhaseDeliverableDirty,
  markPhaseDeliverableDirty,
  publishPhaseDeliverableSaveState,
  subscribeToPhaseDeliverableSaveState,
} from './phaseDeliverableSaveChannel.js'
import { resolveDeliverableLoadResult } from './phaseDeliverableLifecycle.js'

const deferred = () => {
  let resolve
  const promise = new Promise(next => { resolve = next })
  return { promise, resolve }
}

test('a remount inherits the same phase save channel and waits for the unmount PATCH', async () => {
  const registry = createPhaseDeliverableSaveChannelRegistry()
  const firstMount = registry.getChannel({
    dataEndpoint: '/v1/phase5/concept-tests',
    sessionGeneration: 9,
  })
  const remount = registry.getChannel({
    dataEndpoint: '/v1/phase5/concept-tests',
    sessionGeneration: 9,
  })
  const patch = deferred()
  const order = []

  const unmountSave = enqueuePhaseDeliverableSave(firstMount, async () => {
    order.push('unmount-patch-started')
    await patch.promise
    order.push('unmount-patch-settled')
    return { success: true }
  })
  const remountBarrier = enqueuePhaseDeliverableSave(remount, async () => {
    order.push('remount-may-load')
    return { success: true }
  })

  await new Promise(resolve => setImmediate(resolve))
  assert.strictEqual(firstMount, remount)
  assert.deepEqual(order, ['unmount-patch-started'])

  patch.resolve()
  await Promise.all([unmountSave, remountBarrier])
  assert.deepEqual(order, [
    'unmount-patch-started',
    'unmount-patch-settled',
    'remount-may-load',
  ])
})

test('save failures and dirty state survive remount until the latest generation succeeds', async () => {
  const registry = createPhaseDeliverableSaveChannelRegistry()
  const channel = registry.getChannel({
    dataEndpoint: '/v1/phase6/business-dev',
    sessionGeneration: 12,
  })
  const observedStates = []
  const unsubscribe = subscribeToPhaseDeliverableSaveState(
    channel,
    state => observedStates.push(state),
  )

  const firstDirtyVersion = markPhaseDeliverableDirty(channel)
  publishPhaseDeliverableSaveState(channel, { status: 'error', error: 'offline' })
  const remountedChannel = registry.getChannel({
    dataEndpoint: '/v1/phase6/business-dev',
    sessionGeneration: 12,
  })

  assert.strictEqual(remountedChannel, channel)
  assert.equal(remountedChannel.state.status, 'error')
  assert.equal(isPhaseDeliverableDirty(remountedChannel), true)

  const newerDirtyVersion = markPhaseDeliverableDirty(channel)
  assert.equal(clearPhaseDeliverableDirty(channel, firstDirtyVersion), false)
  assert.equal(clearPhaseDeliverableDirty(channel, newerDirtyVersion), true)
  assert.equal(isPhaseDeliverableDirty(channel), false)
  assert.deepEqual(observedStates, [
    { status: 'idle' },
    { status: 'error', error: 'offline' },
  ])
  unsubscribe()
})

test('old POST, newer PATCH, and failed replacement POST leave the old result stale on reload', async () => {
  const registry = createPhaseDeliverableSaveChannelRegistry()
  const channel = registry.getChannel({
    dataEndpoint: '/v1/phase7/prototype-test',
    sessionGeneration: 14,
  })
  const oldSubmit = deferred()
  const order = []
  let commitSequence = 0
  let generatedAt = null
  let updatedAt = null
  const nextCommitTime = () => (
    `2026-07-30T10:00:0${++commitSequence}.000000`
  )

  const oldGeneration = enqueuePhaseDeliverableGeneration(channel, async () => {
    order.push('old-submit-started')
    await oldSubmit.promise
    generatedAt = nextCommitTime()
    order.push('old-submit-committed')
    return { success: true }
  })
  const newerSave = enqueuePhaseDeliverableSave(channel, async () => {
    updatedAt = nextCommitTime()
    order.push('newer-patch-committed')
    return { success: true }
  })
  const replacementGeneration = enqueuePhaseDeliverableGeneration(channel, async () => {
    order.push('replacement-submit-started')
    return { success: false, error: 'provider unavailable' }
  })

  await new Promise(resolve => setImmediate(resolve))
  assert.deepEqual(order, ['old-submit-started'])

  oldSubmit.resolve()
  const results = await Promise.all([
    oldGeneration,
    newerSave,
    replacementGeneration,
  ])

  assert.deepEqual(order, [
    'old-submit-started',
    'old-submit-committed',
    'newer-patch-committed',
    'replacement-submit-started',
  ])
  assert.equal(results[2].success, false)
  assert.deepEqual(
    resolveDeliverableLoadResult(
      {
        success: true,
        data: {
          generated_at: generatedAt,
          result: { decision: 'SUPERSEDED' },
        },
      },
      'result',
      {
        success: true,
        data: { updated_at: updatedAt },
      },
    ),
    { status: 'idle', deliverable: null, error: null },
  )
})

test('a hung PATCH aborts, settles, and allows an explicit save retry', async () => {
  const registry = createPhaseDeliverableSaveChannelRegistry()
  const channel = registry.getChannel({
    dataEndpoint: '/v1/phase5/concept-tests',
    sessionGeneration: 15,
  })
  let aborted = false
  let retryCalls = 0

  const hungSave = enqueuePhaseDeliverableSave(
    channel,
    signal => new Promise((resolve) => {
      signal.addEventListener('abort', () => {
        aborted = true
        resolve({ success: false, error: 'request aborted' })
      }, { once: true })
    }),
    { timeoutMs: 10, timeoutError: 'save timed out' },
  )
  const retry = enqueuePhaseDeliverableSave(channel, async () => {
    retryCalls += 1
    return { success: true }
  })

  assert.deepEqual(await hungSave, {
    success: false,
    error: 'save timed out',
    timedOut: true,
  })
  assert.deepEqual(await retry, { success: true })
  assert.equal(aborted, true)
  assert.equal(retryCalls, 1)
})

test('a hung POST aborts, settles, and allows an explicit generation retry', async () => {
  const registry = createPhaseDeliverableSaveChannelRegistry()
  const channel = registry.getChannel({
    dataEndpoint: '/v1/phase6/business-dev',
    sessionGeneration: 16,
  })
  let aborted = false
  let retryCalls = 0

  const hungGeneration = enqueuePhaseDeliverableGeneration(
    channel,
    signal => new Promise((resolve) => {
      signal.addEventListener('abort', () => {
        aborted = true
        resolve({ success: false, error: 'request aborted' })
      }, { once: true })
    }),
    { timeoutMs: 10, timeoutError: 'generation timed out' },
  )
  const retry = enqueuePhaseDeliverableGeneration(channel, async () => {
    retryCalls += 1
    return { success: true }
  })

  assert.deepEqual(await hungGeneration, {
    success: false,
    error: 'generation timed out',
    timedOut: true,
  })
  assert.deepEqual(await retry, { success: true })
  assert.equal(aborted, true)
  assert.equal(retryCalls, 1)
})
