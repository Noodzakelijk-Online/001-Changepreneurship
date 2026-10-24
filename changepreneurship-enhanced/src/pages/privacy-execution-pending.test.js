import assert from 'node:assert/strict'
import test from 'node:test'
import {
  ACCOUNT_DELETION_OPERATION_STORAGE_KEY,
  consumeDeletionOperationRetryClassification,
  readDeletionOperationState,
  storeDeletionOperationId,
  storeDeletionOperationRetryClassification,
  storeDeletionExecutionPending,
} from '../lib/accountDeletionState.js'
import { buildDeletionRecovery } from './privacyDeletionRecovery.js'
import { translate } from '../i18n.js'

const owner = { hasActiveSession: true, ownerId: '17', sessionGeneration: '11111111-1111-4111-8111-111111111111' }
const operation = '123e4567-e89b-42d3-a456-426614174000'
const codes = ['ai_execution_stop_pending', 'ai_execution_reconciliation_pending']
class Storage {
  values = new Map()
  getItem(key) { return this.values.get(key) ?? null }
  setItem(key, value) { this.values.set(key, String(value)) }
  removeItem(key) { this.values.delete(key) }
}

for (const code of codes) {
  test(`${code} preserves one protected operation across reload without retry authority`, () => {
    const storage = new Storage()
    storeDeletionOperationId(operation, owner, storage, 1000)
    const expiry = JSON.parse(storage.getItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY)).expires_at
    assert.equal(storeDeletionExecutionPending(code, owner, { storage, now: 1001 }), code)
    const state = readDeletionOperationState({ ...owner }, storage, 1002)
    assert.deepEqual(state, { operationId: operation, executionPending: code,
      retryClassification: null, retryNotBefore: null, recoveryRetryNotBefore: null })
    assert.equal(JSON.parse(storage.getItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY)).expires_at, expiry)
    const direct = buildDeletionRecovery({ status: 409, data: { code, is_complete: false } }, { deletionRequest: true })
    const reloaded = buildDeletionRecovery({ status: 404 }, { executionPending: state.executionPending })
    for (const recovery of [direct, reloaded]) {
      assert.equal(recovery.safeToRetry, false)
      assert.equal(recovery.retryClassification, undefined)
      assert.equal(recovery.preserveOperationId, true)
      assert.equal(recovery.canCheckStatus, true)
      assert.equal(recovery.actionHref, '/consent-settings')
      for (const locale of ['nl', 'en']) {
        for (const key of [recovery.titleKey, recovery.messageKey, recovery.nextActionKey, recovery.actionLabelKey]) {
          assert.notEqual(translate(locale, key), key)
        }
      }
    }
    assert.equal(reloaded.messageKey, 'privacy.deletion.execution.earlier')
    assert.match(reloaded.message, /current status has not been confirmed/)
    assert.equal(consumeDeletionOperationRetryClassification(
      'deletion_incomplete_cache_fenced', owner, { storage, now: 1003 }), null)
    assert.equal(readDeletionOperationState(owner, storage, 1004).operationId, operation)
  })
}

test('pending execution supersedes a previous retry grant, not the original operation key', () => {
  const storage = new Storage()
  storeDeletionOperationId(operation, owner, storage, 1000)
  storeDeletionOperationRetryClassification('deletion_incomplete_cache_fenced', owner, { storage, now: 1001 })
  storeDeletionExecutionPending(codes[0], owner, { storage, now: 1002 })
  assert.equal(readDeletionOperationState(owner, storage, 1003).retryClassification, null)
  assert.equal(consumeDeletionOperationRetryClassification(
    'deletion_incomplete_cache_fenced', owner, { storage, now: 1004 }), null)
})

test('a failed hint write preserves the existing UUID and does not grant retry authority', () => {
  const storage = new Storage()
  storeDeletionOperationId(operation, owner, storage, 1000)
  storage.setItem = () => { throw new Error('storage unavailable') }
  assert.equal(storeDeletionExecutionPending(codes[0], owner, { storage, now: 1001 }), null)
  assert.equal(readDeletionOperationState(owner, storage, 1002).operationId, operation)
  assert.equal(readDeletionOperationState(owner, storage, 1002).retryClassification, null)
})

test('an execution-pending hint cannot cross owner or session-generation boundaries', () => {
  for (const replacement of [{ ...owner, ownerId: '18' },
    { ...owner, sessionGeneration: '22222222-2222-4222-8222-222222222222' }]) {
    const storage = new Storage()
    storeDeletionOperationId(operation, owner, storage, 1000)
    storeDeletionExecutionPending(codes[0], owner, { storage, now: 1001 })
    assert.equal(readDeletionOperationState(replacement, storage, 1002), null)
  }
})

test('unknown or conflicting hint envelopes fail closed; unknown server codes do not enable retry', () => {
  for (const patch of [{ execution_pending: 'complete' },
    { execution_pending: codes[0], retry_classification: 'deletion_incomplete_cache_fenced' }]) {
    const storage = new Storage()
    storeDeletionOperationId(operation, owner, storage, 1000)
    storage.setItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY, JSON.stringify({
      ...JSON.parse(storage.getItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY)), ...patch,
    }))
    assert.equal(readDeletionOperationState(owner, storage, 1002), null)
  }
  assert.equal(buildDeletionRecovery({ status: 409, data: { code: 'ai_new_unknown_code' } }).safeToRetry, false)
})

test('public receipt lookup throttling is not overridden by the private pending hint', () => {
  const recovery = buildDeletionRecovery({ status: 429, retryAfterSeconds: 60 }, { executionPending: codes[0], now: 1000 })
  assert.equal(recovery.kind, 'recovery_rate_limited')
  assert.equal(recovery.recoveryRetryNotBefore, 61000)
  assert.equal(recovery.safeToRetry, false)
})
