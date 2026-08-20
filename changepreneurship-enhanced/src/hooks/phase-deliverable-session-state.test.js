import assert from 'node:assert/strict'
import test from 'node:test'

import {
  clearSessionBatch,
  collectCurrentSessionBatch,
  isSameSession,
  queueSessionValue,
} from './phaseDeliverableSessionState.js'

test('queued phase answers are bound to the session generation that created them', () => {
  const pending = {}
  const ownerA = { token: 'owner-a', generation: 3 }
  const ownerB = { token: 'owner-b', generation: 4 }

  queueSessionValue(pending, 'q1', 'private answer A', ownerA)
  const ownerBBatch = collectCurrentSessionBatch(pending, ownerB)

  assert.deepEqual(ownerBBatch.responses, {})
  assert.equal(ownerBBatch.discardedStaleValues, true)
  assert.deepEqual(pending, {})
  assert.equal(isSameSession(ownerA, ownerB), false)
})

test('a stale owner render cannot stamp its answer as the replacement session', () => {
  const pending = {}
  const ownerA = { token: 'owner-a', generation: 3 }
  const ownerB = { token: 'owner-b', generation: 4 }

  assert.equal(
    queueSessionValue(
      pending,
      'q1',
      'private answer from the stale owner A screen',
      ownerA,
      ownerB,
    ),
    false,
  )
  assert.deepEqual(pending, {})
})

test('clearing a completed batch never deletes a newer edit', () => {
  const pending = {}
  const owner = { token: 'owner-a', generation: 3 }

  queueSessionValue(pending, 'q1', 'first', owner)
  const firstBatch = collectCurrentSessionBatch(pending, owner)
  queueSessionValue(pending, 'q1', 'newer', owner)
  clearSessionBatch(pending, firstBatch)

  const nextBatch = collectCurrentSessionBatch(pending, owner)
  assert.deepEqual(nextBatch.responses, { q1: 'newer' })
})
