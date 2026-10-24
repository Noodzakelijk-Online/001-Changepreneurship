import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { translate } from '../i18n.js'

import {
  buildSecureDeletionRecoveryUnavailable,
  buildDeletionRecovery,
  isDeletionOutcomeAmbiguous,
  requestDeletionReceiptRecovery,
} from './privacyDeletionRecovery.js'
import {
  consumeDeletionOperationRetryClassification,
  readDeletionOperationState,
  storeDeletionOperationId,
  storeDeletionOperationRetryClassification,
} from '../lib/accountDeletionState.js'

const privacySource = readFileSync(new URL('./PrivacyPage.jsx', import.meta.url), 'utf8')
const confirmationSource = readFileSync(
  new URL('./AccountDeletionConfirmationPage.jsx', import.meta.url),
  'utf8',
)
const navigationSource = readFileSync(new URL('../contexts/NavigationContext.jsx', import.meta.url), 'utf8')
const authSource = readFileSync(new URL('../contexts/AuthContext.jsx', import.meta.url), 'utf8')
const appSource = readFileSync(new URL('../App.jsx', import.meta.url), 'utf8')
const recoverySource = readFileSync(
  new URL('./privacyDeletionRecovery.js', import.meta.url),
  'utf8',
)

class MemoryStorage {
  constructor() {
    this.values = new Map()
  }

  getItem(key) { return this.values.get(key) ?? null }
  removeItem(key) { this.values.delete(key) }
  setItem(key, value) { this.values.set(key, String(value)) }
}

const deletionOwnerSession = Object.freeze({
  hasActiveSession: true,
  ownerId: '17',
  sessionGeneration: '11111111-1111-4111-8111-111111111111',
})

test('ambiguous deletion blocks resubmission after automatic receipt lookup', () => {
  const recovery = buildDeletionRecovery({
    success: false,
    error: 'Failed to fetch',
  })

  assert.equal(recovery.kind, 'ambiguous_network')
  assert.equal(recovery.safeToRetry, false)
  assert.equal(recovery.requiresManualAction, false)
  assert.equal(recovery.canCheckStatus, true)
  assert.match(recovery.message, /may already have completed/i)
  assert.match(recovery.nextAction, /checked the durable recovery receipt automatically/i)
  assert.match(recovery.nextAction, /do not resubmit account deletion/i)
  assert.equal(isDeletionOutcomeAmbiguous({ error: 'Failed to fetch' }), true)
  assert.equal(
    isDeletionOutcomeAmbiguous({ success: false, stale: true, status: 200 }),
    true,
  )
  assert.equal(isDeletionOutcomeAmbiguous({ status: 500, data: { code: 'deletion_status_unknown' } }), true)
  assert.equal(isDeletionOutcomeAmbiguous({ status: 500 }), false)
})

test('billing conflicts name the required external action before retry', () => {
  const subscription = buildDeletionRecovery({
    status: 409,
    data: {
      code: 'active_subscription',
      error: 'Cancel the active recurring billing agreement before deleting this account.',
    },
  })
  const pendingCheckout = buildDeletionRecovery({
    status: 409,
    data: {
      code: 'pending_credit_checkout',
      error: 'A credit checkout is awaiting reconciliation.',
    },
  })

  assert.equal(subscription.safeToRetry, false)
  assert.equal(subscription.actionHref, '/billing')
  assert.match(subscription.nextAction, /cancel the recurring agreement/i)
  assert.match(subscription.nextAction, /payment provider/i)
  assert.equal(pendingCheckout.safeToRetry, false)
  assert.match(pendingCheckout.nextAction, /do not submit deletion again yet/i)
  assert.match(pendingCheckout.nextAction, /complete or expire/i)
})

test('cache-boundary failures preserve protected same-operation retry authorization', () => {
  for (const code of [
    'deletion_incomplete_cache_fenced',
    'deletion_cache_boundary_unconfirmed',
  ]) {
    const recovery = buildDeletionRecovery({
      status: 500,
      data: {
        code,
        error: 'Account deletion did not complete.',
      },
    })

    assert.equal(recovery.safeToRetry, true)
    assert.equal(recovery.preserveOperationId, true)
    assert.equal(recovery.retryClassification, code)
    assert.equal(recovery.requiresManualAction, false)
    assert.match(recovery.nextAction, /same protected deletion operation ID/i)
    assert.match(recovery.nextAction, /do not start a new deletion operation/i)
  }
})

test('deletion POST rate limiting preserves the same operation while recovery lookup does not authorize resubmission', () => {
  const deletionRequest = buildDeletionRecovery({
    status: 429,
    data: { error: 'Too many deletion requests.' },
    retryAfterSeconds: 37,
  }, { deletionRequest: true, now: 1_000 })
  const recoveryLookup = buildDeletionRecovery({
    status: 429,
    data: { error: 'Too many receipt checks.' },
    retryAfterSeconds: 37,
  }, { now: 1_000 })

  assert.equal(deletionRequest.safeToRetry, true)
  assert.equal(deletionRequest.preserveOperationId, true)
  assert.equal(deletionRequest.retryClassification, 'deletion_rate_limited')
  assert.equal(deletionRequest.retryNotBefore, 38_000)
  assert.match(deletionRequest.nextAction, /retry the same protected deletion operation ID/i)
  assert.equal(recoveryLookup.safeToRetry, false)
  assert.equal(recoveryLookup.canCheckStatus, true)
  assert.equal(recoveryLookup.preserveOperationId, undefined)
  assert.equal(recoveryLookup.retryClassification, undefined)
  assert.equal(recoveryLookup.recoveryRetryNotBefore, 38_000)
  assert.match(recoveryLookup.nextAction, /do not resubmit account deletion/i)
})

test('receipt recovery captures Retry-After without authorizing deletion retry', async () => {
  const operationId = '123e4567-e89b-42d3-a456-426614174000'
  const recovered = await requestDeletionReceiptRecovery(operationId, {
    fetchImpl: async () => ({
      headers: { get: name => (name === 'Retry-After' ? '120' : null) },
      json: async () => ({
        error: 'Too many receipt checks.',
        retry_after_seconds: 37,
      }),
      ok: false,
      status: 429,
    }),
  })

  assert.equal(recovered.receipt, null)
  assert.equal(recovered.result.status, 429)
  assert.equal(recovered.result.retryAfterSeconds, 37)
  const recovery = buildDeletionRecovery(recovered.result, { now: 1_000 })
  assert.equal(recovery.recoveryRetryNotBefore, 38_000)
  assert.equal(recovery.safeToRetry, false)
  assert.equal(recovery.canCheckStatus, true)
  assert.equal(recovery.retryClassification, undefined)
})

test('persisted cache-boundary authorization reconstructs same-ID retry after remount and receipt 404', () => {
  const recovery = buildDeletionRecovery({
    status: 404,
    data: { error: 'Deletion receipt not found.' },
  }, { retryClassification: 'deletion_cache_boundary_unconfirmed' })

  assert.equal(recovery.safeToRetry, true)
  assert.equal(recovery.preserveOperationId, true)
  assert.equal(
    recovery.retryClassification,
    'deletion_cache_boundary_unconfirmed',
  )
  assert.match(recovery.nextAction, /same protected deletion operation ID/i)
})

test('a protected retry consumes authorization before an ambiguous request and only an explicit safe failure restores it', () => {
  const storage = new MemoryStorage()
  const operationId = '123e4567-e89b-42d3-a456-426614174000'
  storeDeletionOperationId(
    operationId,
    deletionOwnerSession,
    storage,
    1_000,
  )
  storeDeletionOperationRetryClassification(
    'deletion_incomplete_cache_fenced',
    deletionOwnerSession,
    { storage, now: 1_001 },
  )
  const authorized = readDeletionOperationState(
    deletionOwnerSession,
    storage,
    1_002,
  )
  assert.equal(authorized.retryClassification, 'deletion_incomplete_cache_fenced')
  assert.equal(
    consumeDeletionOperationRetryClassification(
      authorized.retryClassification,
      deletionOwnerSession,
      { storage, now: 1_003 },
    ),
    operationId,
  )

  const consumed = readDeletionOperationState(
    deletionOwnerSession,
    storage,
    1_004,
  )
  const ambiguous = buildDeletionRecovery(
    { success: false, error: 'Failed to fetch' },
    {
      retryClassification: consumed.retryClassification,
      retryNotBefore: consumed.retryNotBefore,
      now: 1_004,
    },
  )
  assert.equal(ambiguous.kind, 'ambiguous_network')
  assert.equal(ambiguous.safeToRetry, false)
  assert.equal(ambiguous.canCheckStatus, true)

  const explicitSafeFailure = buildDeletionRecovery({
    status: 500,
    data: {
      code: 'deletion_incomplete_cache_fenced',
      error: 'Account deletion did not complete.',
    },
  }, { deletionRequest: true, now: 1_005 })
  assert.equal(explicitSafeFailure.safeToRetry, true)
  assert.equal(
    storeDeletionOperationRetryClassification(
      explicitSafeFailure.retryClassification,
      deletionOwnerSession,
      { storage, now: 1_005 },
    ),
    'deletion_incomplete_cache_fenced',
  )
})

test('receipt recovery is public, credential-free, and validates minimal proof', async () => {
  const operationId = '123e4567-e89b-42d3-a456-426614174000'
  const calls = []
  const recovered = await requestDeletionReceiptRecovery(operationId, {
    apiBaseUrl: '/api/',
    fetchImpl: async (url, options) => {
      calls.push({ url, options })
      return {
        ok: true,
        status: 200,
        json: async () => ({
          deleted_at: '2026-08-01T10:30:00+00:00',
          is_complete: true,
          receipt_id: `del_${'a'.repeat(32)}`,
        }),
      }
    },
  })

  assert.deepEqual(recovered.receipt, {
    deleted_at: '2026-08-01T10:30:00.000Z',
    receipt_id: `del_${'a'.repeat(32)}`,
  })
  assert.equal(calls[0].url, '/api/v1/privacy/delete-account/recover')
  assert.equal(calls[0].options.credentials, 'omit')
  assert.equal(calls[0].options.headers.Authorization, undefined)
  assert.deepEqual(JSON.parse(calls[0].options.body), {
    deletion_operation_id: operationId,
  })
})

test('stalled public recovery times out and leaves an immediate checking-state escape', async () => {
  const operationId = '123e4567-e89b-42d3-a456-426614174000'
  let requestSignal = null
  const recovered = await requestDeletionReceiptRecovery(operationId, {
    timeoutMs: 1,
    fetchImpl: async (_url, options) => {
      requestSignal = options.signal
      return new Promise(() => {})
    },
  })

  assert.equal(requestSignal?.aborted, true)
  assert.equal(recovered.receipt, null)
  assert.equal(recovered.result.error, 'Deletion recovery timed out.')
  assert.equal(isDeletionOutcomeAmbiguous(recovered.result), true)
  assert.match(
    confirmationSource,
    /checking \? \([\s\S]*t\('privacy\.receipt\.checking'\)[\s\S]*onClick=\{finish\}[\s\S]*t\('privacy\.receipt\.home'\)[\s\S]*\) : \(/,
  )
  assert.match(
    confirmationSource,
    /const finish = \(\) => \{[\s\S]*recoverySequence\.current \+= 1[\s\S]*navigate\('\/'/,
  )
})

test('PrivacyPage wires recovery state into the destructive-action guard', () => {
  assert.match(privacySource, /buildDeletionRecovery\(res, \{ deletionRequest: true \}\)/)
  assert.match(privacySource, /deleteRecovery && !deleteRecovery\.safeToRetry/)
  assert.match(privacySource, /data-testid=\{`deletion-recovery-\$\{deleteRecovery\.kind\}`\}/)
  assert.match(privacySource, /createDeletionOperationId\(\)/)
  assert.match(privacySource, /deletion_operation_id: operationId/)
  assert.match(recoverySource, /\/v1\/privacy\/delete-account\/recover/)
  assert.match(privacySource, /t\('privacy\.recovery\.check'\)/)
  assert.doesNotMatch(privacySource, /prepare one retry/)
  assert.match(
    privacySource,
    /const recovery = buildDeletionRecovery\(res, \{ deletionRequest: true \}\)[\s\S]*if \(!recovery\.preserveOperationId\) \{[\s\S]*clearDeletionOperationId\(\)/,
  )
  assert.match(privacySource, /storeDeletionOperationRetryClassification\(/)
  assert.match(privacySource, /retryClassification: operationState\.retryClassification/)
  assert.match(privacySource, /consumeDeletionOperationRetryClassification\(/)
  assert.match(privacySource, /useRetryCooldown\(/)
  assert.match(privacySource, /deleteRetryCooldownSeconds > 0/)
  assert.match(privacySource, /t\('privacy\.delete\.retryIn', \{ seconds: deleteRetryCooldownSeconds \}\)/)
  assert.match(privacySource, /operationState\.recoveryRetryNotBefore/)
  assert.match(privacySource, /storeDeletionRecoveryRetryDeadline\(/)
  assert.match(privacySource, /recoveryRetryCooldownSeconds > 0/)
  assert.match(privacySource, /t\('privacy\.recovery\.checkIn', \{ seconds: recoveryRetryCooldownSeconds \}\)/)
  assert.ok(
    privacySource.indexOf('consumeDeletionRetryClassification(operationState)')
      < privacySource.indexOf("apiService.request('/v1/privacy/delete-account'"),
    'retry authorization must be consumed before the protected POST starts',
  )
})

test('PrivacyPage exposes storage failure and returns before sending deletion', () => {
  const storageFailure = privacySource.indexOf(
    'if (!storeDeletionOperationId(operationId, ownerSession))',
  )
  const deletionRequest = privacySource.indexOf(
    "apiService.request('/v1/privacy/delete-account'",
    storageFailure,
  )
  const failureBranch = privacySource.slice(storageFailure, deletionRequest)

  assert.ok(storageFailure >= 0)
  assert.ok(deletionRequest > storageFailure)
  assert.match(failureBranch, /setDeleteRecovery\(buildSecureDeletionRecoveryUnavailable\(\)\)/)
  assert.match(failureBranch, /return/)
})

test('secure deletion recovery copy distinguishes pre-send from post-send loss', () => {
  const preSend = buildSecureDeletionRecoveryUnavailable()
  assert.equal(preSend.kind, 'secure_recovery_unavailable')
  assert.equal(preSend.safeToRetry, false)
  assert.match(preSend.message, /No deletion request was sent\./)
  assert.match(preSend.nextAction, /Allow session storage for this site/)

  const postSend = buildSecureDeletionRecoveryUnavailable({ requestSent: true })
  assert.equal(postSend.kind, 'secure_recovery_lost_after_request')
  assert.equal(postSend.safeToRetry, false)
  assert.equal(postSend.actionHref, '/help')
  assert.match(postSend.message, /earlier account deletion request was sent/i)
  assert.match(postSend.nextAction, /Do not start a new deletion operation\./)
  assert.doesNotMatch(postSend.message, /No deletion request was sent/i)
  assert.doesNotMatch(postSend.nextAction, /reload.*try again/i)

  const cooldownPersistenceLost = buildDeletionRecovery({
    recoveryStatePersistenceFailed: true,
    status: 429,
  })
  assert.equal(
    cooldownPersistenceLost.kind,
    'secure_recovery_lost_after_request',
  )
  assert.equal(cooldownPersistenceLost.canCheckStatus, undefined)
  assert.match(
    cooldownPersistenceLost.nextAction,
    /Do not start a new deletion operation\./,
  )

  assert.equal(
    [...privacySource.matchAll(
      /buildSecureDeletionRecoveryUnavailable\(\{\s*requestSent: true,\s*\}\)/g,
    )].length,
    3,
    'every lost same-operation recovery branch must use truthful post-send copy',
  )
})

test('PrivacyPage fences deletion recovery and completion to the bound owner session', () => {
  assert.match(
    privacySource,
    /const session = apiService\.captureSession\(\)[\s\S]*return createDeletionSessionBinding\([\s\S]*session/,
  )
  assert.match(
    privacySource,
    /const completeDeletion = useCallback\(\(receipt, operationId\) => \{[\s\S]*getDeletionOperation\(operationId\) !== operationId[\s\S]*return false/,
  )
  assert.ok(
    [...privacySource.matchAll(/getDeletionOperation\(operationId\) !== operationId/g)]
      .length >= 3,
    'the recovery request, response, and completion boundaries must all be fenced',
  )
  assert.match(privacySource, /if \(recovered\.quarantined\) return/)
  assert.match(
    authSource,
    /const login = async \(credentials\) => \{[\s\S]*?apiService\.login\(credentials\)[\s\S]*?if \(result\.success && result\.data\?\.user\) \{[\s\S]*?rotateDeletionSessionGeneration\(\);/,
  )
  assert.match(
    authSource,
    /const register = async \(userData\) => \{[\s\S]*?apiService\.register\(userData\)[\s\S]*?if \(result\.success && result\.data\?\.user\) \{[\s\S]*?rotateDeletionSessionGeneration\(\);/,
  )
})

test('completed deletion validates minimal proof, opens confirmation, then broadcasts sign-out', () => {
  assert.match(privacySource, /sanitizeCompletedDeletionReceipt\(res\.data\)/)
  assert.match(
    privacySource,
    /clearDeletionOperationId\(\)[\s\S]*clearOwnerState\(\)[\s\S]*storeDeletionReceipt\(receipt, undefined, receiptStoredAt\)[\s\S]*navigate\('\/account-deleted'[\s\S]*apiService\.invalidateSession\('Account deletion completed'\)/,
  )
  assert.match(navigationSource, /clearOwnerScopedUiStorage\(\)/)
  assert.match(navigationSource, /setPath\(null\)/)
  assert.match(navigationSource, /setProgress\(\{\}\)/)
  assert.match(appSource, /readDeletionReceipt\(\)/)
  assert.match(confirmationSource, /readDeletionReceipt\(\)/)
  assert.match(confirmationSource, /t\('privacy\.receipt\.clear'\)/)
  assert.match(confirmationSource, /t\('privacy\.receipt\.retained'\)/)
  assert.match(confirmationSource, /t\('privacy\.receipt\.erasureScope'\)/)
  const retained = translate('en', 'privacy.receipt.retained')
  assert.match(retained, /minimal pseudonymized deletion receipt/)
  assert.match(retained, /they are not anonymous/)
  assert.match(retained, /detached Stripe lifecycle rows/)
  assert.match(translate('en', 'privacy.receipt.erasureScope'), /removed or anonymized/)
  assert.doesNotMatch(confirmationSource, /non-identifying proof/)
  assert.match(confirmationSource, /clearDeletionReceipt\(\)/)
  assert.doesNotMatch(confirmationSource, /counts|retained_note|email/)
})

test('founder deletion copy discloses retained linkable pseudonymized rows', () => {
  assert.doesNotMatch(privacySource, /Permanently removes all your personal data/)
  assert.match(privacySource, /t\('privacy\.delete\.description'\)/)
  const description = translate('en', 'privacy.delete.description')
  assert.match(description, /direct identifying founder data and content/i)
  assert.match(description, /minimal pseudonymized deletion receipt/i)
  assert.match(description, /detached Stripe lifecycle rows/i)
  assert.match(description, /retained rows are linkable by the service and are not anonymous/i)
  assert.match(translate('nl', 'privacy.delete.description'), /gepseudonimiseerd/)
  assert.match(translate('nl', 'privacy.delete.description'), /niet anoniem/)
})

test('an erased session routes its pending operation through public confirmation recovery', () => {
  assert.match(appSource, /hasPendingDeletionRecovery\(\)/)
  assert.match(
    appSource,
    /readDeletionReceipt\(\) \|\| hasPendingDeletionRecovery\(\) \? "\/account-deleted" : "\/"/,
  )
  assert.match(confirmationSource, /requestDeletionReceiptRecovery\(operationId/)
  assert.match(
    confirmationSource,
    /getDeletionOperationState\(operationId\)\?\.operationId !== operationId/,
  )
  assert.match(confirmationSource, /operationState\.recoveryRetryNotBefore/)
  assert.match(confirmationSource, /storeDeletionRecoveryRetryDeadline\(/)
  assert.match(confirmationSource, /recoveryRetryCooldownSeconds > 0/)
  assert.match(
    confirmationSource,
    /t\('privacy\.recovery\.checkIn', \{ seconds: recoveryRetryCooldownSeconds \}\)/,
  )
  assert.match(
    confirmationSource,
    /clearDeletionOperationId\(\)[\s\S]*clearOwnerState\(\)[\s\S]*storeDeletionReceipt\(recovered\.receipt/,
  )
})
