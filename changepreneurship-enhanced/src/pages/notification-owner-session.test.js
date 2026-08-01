import assert from 'node:assert/strict'
import test from 'node:test'

import {
  notificationOwnerKey,
  runOwnerBoundRequest,
} from './notificationOwnerSession.js'

const deferred = () => {
  let resolve
  const promise = new Promise(next => { resolve = next })
  return { promise, resolve }
}

const sameSession = (left, right) => (
  left.token === right.token && left.generation === right.generation
)

test('notification state keys include both authenticated owner and API generation', () => {
  assert.equal(notificationOwnerKey({
    isAuthenticated: true,
    sessionGeneration: 4,
    userId: 'founder-a',
  }), 'founder-a:4')
  assert.equal(notificationOwnerKey({
    isAuthenticated: false,
    sessionGeneration: 4,
    userId: 'founder-a',
  }), null)
})

test('an outstanding owner A load is discarded after owner B replaces the session', async () => {
  const ownerA = { token: 'owner-a', generation: 10 }
  const ownerB = { token: 'owner-b', generation: 11 }
  let currentSession = ownerA
  const response = deferred()
  const pending = runOwnerBoundRequest({
    isSessionCurrent: session => sameSession(session, currentSession),
    ownerSession: ownerA,
    request: () => response.promise,
  })

  currentSession = ownerB
  response.resolve({
    success: true,
    data: { notifications: [{ id: 1, body: 'private owner A notification' }] },
  })

  assert.deepEqual(await pending, { result: null, stale: true })
})

test('a stale owner action handler cannot issue a replacement-owner write', async () => {
  const ownerA = { token: 'owner-a', generation: 10 }
  const ownerB = { token: 'owner-b', generation: 11 }
  let requestCalls = 0

  const outcome = await runOwnerBoundRequest({
    isSessionCurrent: session => sameSession(session, ownerB),
    ownerSession: ownerA,
    request: async () => {
      requestCalls += 1
      return { success: true }
    },
  })

  assert.deepEqual(outcome, { result: null, stale: true })
  assert.equal(requestCalls, 0)
})
