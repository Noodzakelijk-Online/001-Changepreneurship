import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

import {
  buildDeletionRecovery,
  isDeletionOutcomeAmbiguous,
} from './privacyDeletionRecovery.js'

const privacySource = readFileSync(new URL('./PrivacyPage.jsx', import.meta.url), 'utf8')
const confirmationSource = readFileSync(
  new URL('./AccountDeletionConfirmationPage.jsx', import.meta.url),
  'utf8',
)
const navigationSource = readFileSync(new URL('../contexts/NavigationContext.jsx', import.meta.url), 'utf8')
const appSource = readFileSync(new URL('../App.jsx', import.meta.url), 'utf8')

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

test('PrivacyPage wires recovery state into the destructive-action guard', () => {
  assert.match(privacySource, /buildDeletionRecovery\(res\)/)
  assert.match(privacySource, /deleteRecovery && !deleteRecovery\.safeToRetry/)
  assert.match(privacySource, /data-testid=\{`deletion-recovery-\$\{deleteRecovery\.kind\}`\}/)
  assert.match(privacySource, /createDeletionOperationId\(\)/)
  assert.match(privacySource, /deletion_operation_id: operationId/)
  assert.match(privacySource, /\/v1\/privacy\/delete-account\/recover/)
  assert.match(privacySource, /Check deletion status/)
  assert.doesNotMatch(privacySource, /prepare one retry/)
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
  assert.match(appSource, /readDeletionReceipt\(\) \? "\/account-deleted" : "\/"/)
  assert.match(confirmationSource, /readDeletionReceipt\(\)/)
  assert.match(confirmationSource, /Finish and clear this receipt/)
  assert.match(confirmationSource, /clearDeletionReceipt\(\)/)
  assert.doesNotMatch(confirmationSource, /counts|retained_note|email/)
})
