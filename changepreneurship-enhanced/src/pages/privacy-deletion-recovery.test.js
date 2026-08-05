import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

import {
  buildDeletionRecovery,
  isDeletionOutcomeAmbiguous,
  requestDeletionReceiptRecovery,
} from './privacyDeletionRecovery.js'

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

test('an explicit rollback permits only one cautious retry', () => {
  const recovery = buildDeletionRecovery({
    status: 500,
    data: { error: 'Deletion was not completed; no account data was changed.' },
  })

  assert.equal(recovery.kind, 'rolled_back')
  assert.equal(recovery.safeToRetry, true)
  assert.equal(recovery.requiresManualAction, false)
  assert.match(recovery.nextAction, /retry once/i)
  assert.match(recovery.nextAction, /contact support/i)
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
    /checking \? \([\s\S]*Verifying the saved deletion receipt[\s\S]*onClick=\{finish\}[\s\S]*Return home[\s\S]*\) : \(/,
  )
  assert.match(
    confirmationSource,
    /const finish = \(\) => \{[\s\S]*recoverySequence\.current \+= 1[\s\S]*navigate\('\/'/,
  )
})

test('PrivacyPage wires recovery state into the destructive-action guard', () => {
  assert.match(privacySource, /buildDeletionRecovery\(res\)/)
  assert.match(privacySource, /deleteRecovery && !deleteRecovery\.safeToRetry/)
  assert.match(privacySource, /data-testid=\{`deletion-recovery-\$\{deleteRecovery\.kind\}`\}/)
  assert.match(privacySource, /createDeletionOperationId\(\)/)
  assert.match(privacySource, /deletion_operation_id: operationId/)
  assert.match(recoverySource, /\/v1\/privacy\/delete-account\/recover/)
  assert.match(privacySource, /Check deletion status/)
  assert.doesNotMatch(privacySource, /prepare one retry/)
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
  assert.match(failureBranch, /setDeleteRecovery\(SECURE_DELETION_RECOVERY_UNAVAILABLE\)/)
  assert.match(failureBranch, /return/)
  assert.match(privacySource, /kind: 'secure_recovery_unavailable'/)
  assert.match(privacySource, /No deletion request was sent\./)
  assert.match(privacySource, /Allow session storage for this site/)
})

test('PrivacyPage fences deletion recovery and completion to the bound owner session', () => {
  assert.match(
    privacySource,
    /createDeletionSessionBinding\([\s\S]*apiService\.captureSession\(\)/,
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
  assert.match(confirmationSource, /Finish and clear this receipt/)
  assert.match(confirmationSource, /clearDeletionReceipt\(\)/)
  assert.doesNotMatch(confirmationSource, /counts|retained_note|email/)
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
    /getDeletionOperation\(operationId\) !== operationId/,
  )
  assert.match(
    confirmationSource,
    /clearDeletionOperationId\(\)[\s\S]*clearOwnerState\(\)[\s\S]*storeDeletionReceipt\(recovered\.receipt/,
  )
})
