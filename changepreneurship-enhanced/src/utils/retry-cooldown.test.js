import assert from 'node:assert/strict'
import test from 'node:test'

import {
  MAX_RETRY_AFTER_SECONDS,
  createRetryDeadline,
  normalizeRetryAfterSeconds,
  persistRetryDeadline,
  readRetryDeadline,
  secondsUntilRetry,
} from './retryCooldown.js'

test('retry cooldown values are rounded up and bounded', () => {
  assert.equal(normalizeRetryAfterSeconds(undefined), 0)
  assert.equal(normalizeRetryAfterSeconds('not-a-number', 60), 60)
  assert.equal(normalizeRetryAfterSeconds(0), 1)
  assert.equal(normalizeRetryAfterSeconds(1.1), 2)
  assert.equal(
    normalizeRetryAfterSeconds(MAX_RETRY_AFTER_SECONDS + 1),
    MAX_RETRY_AFTER_SECONDS,
  )
})

test('retry deadlines count down without becoming negative', () => {
  const deadline = createRetryDeadline(30, 1_000)
  assert.equal(deadline, 31_000)
  assert.equal(secondsUntilRetry(deadline, 1_000), 30)
  assert.equal(secondsUntilRetry(deadline, 30_500), 1)
  assert.equal(secondsUntilRetry(deadline, 31_000), 0)
})

test('retry deadlines survive navigation and expired values are removed', () => {
  const values = new Map()
  const storage = {
    getItem: key => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
    removeItem: key => values.delete(key),
  }

  assert.equal(persistRetryDeadline('ai-insights:user-1', 31_000, storage, 1_000), true)
  assert.equal(readRetryDeadline('ai-insights:user-1', storage, 1_000), 31_000)
  assert.equal(readRetryDeadline('ai-insights:user-2', storage, 1_000), null)
  assert.equal(readRetryDeadline('ai-insights:user-1', storage, 31_000), null)
  assert.equal(values.has('ai-insights:user-1'), false)
})
