import assert from 'node:assert/strict'
import test from 'node:test'
import { resolveSessionVerification } from './authSessionState.js'

test('session verification distinguishes invalid credentials from a transient outage', () => {
  const cachedUser = { id: 7, username: 'founder' }

  assert.deepEqual(
    resolveSessionVerification({ success: true, data: { user: cachedUser } }),
    { status: 'authenticated', user: cachedUser },
  )
  assert.deepEqual(
    resolveSessionVerification({ success: false, status: 401 }, cachedUser),
    { status: 'invalid', user: null },
  )
  assert.deepEqual(
    resolveSessionVerification({ success: false, status: 503 }),
    { status: 'unavailable', user: null },
  )
  assert.deepEqual(
    resolveSessionVerification({ success: false, status: 503 }, cachedUser),
    { status: 'unavailable', user: null },
  )
})
