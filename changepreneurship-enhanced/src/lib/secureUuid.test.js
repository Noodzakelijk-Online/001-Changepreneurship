import test from 'node:test'
import assert from 'node:assert/strict'
import { secureUuid } from './secureUuid.js'

test('record IDs use the browser UUID API when available', () => {
  assert.equal(secureUuid({ randomUUID: () => 'browser-uuid' }), 'browser-uuid')
})

test('record IDs use secure random bytes when local HTTP has no randomUUID API', () => {
  let calls = 0
  const id = secureUuid({ getRandomValues(bytes) { calls++; bytes.fill(255); return bytes } })
  assert.equal(id, 'ffffffff-ffff-4fff-bfff-ffffffffffff')
  assert.equal(calls, 1)
  assert.match(id, /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/)
  assert.throws(() => secureUuid({}), /Secure random IDs/)
})
