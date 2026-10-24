import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { messages, translate } from '../i18n.js'
import { deletionConfirmationText, buildDeletionRecovery, buildSecureDeletionRecoveryUnavailable } from './privacyDeletionRecovery.js'
import { deletionRecoveryCopy, PRIVACY_RECOVERY_COPY } from './privacyCopy.js'

const page = readFileSync(new URL('./PrivacyPage.jsx', import.meta.url), 'utf8')
const confirmation = readFileSync(new URL('./AccountDeletionConfirmationPage.jsx', import.meta.url), 'utf8')
const placeholders = value => [...value.matchAll(/\{([a-zA-Z][a-zA-Z0-9]*)\}/g)].map(match => match[1]).sort()
const translator = locale => (key, values) => translate(locale, key, values)

for (const locale of ['en', 'nl']) {
  for (const kind of Object.keys(PRIVACY_RECOVERY_COPY)) {
    test(`${locale}: recovery ${kind} has complete safe copy without changing authority`, () => {
      const recovery = Object.freeze({ kind, title: 'untrusted-private-error', message: 'untrusted-private-error',
        nextAction: 'untrusted-private-error', actionLabel: 'untrusted-private-error',
        safeToRetry: false, preserveOperationId: true })
      const before = JSON.stringify(recovery)
      const copy = deletionRecoveryCopy(recovery, translator(locale))
      assert.deepEqual(Object.keys(copy).sort(), ['actionLabel', 'message', 'nextAction', 'title'])
      assert.equal(JSON.stringify(recovery), before)
      assert.doesNotMatch(JSON.stringify(copy), /untrusted-private-error|privacy\.(?:recovery|deletion)/)
      for (const value of Object.values(copy)) assert.ok(typeof value === 'string' && value.length > 5)
    })
  }
}

test('all privacy translations preserve exact interpolation names and counts', () => {
  const keys = Object.keys(messages.en).filter(key => key.startsWith('privacy.'))
  assert.ok(keys.length >= 80)
  for (const key of keys) {
    assert.equal(typeof messages.nl[key], 'string', key)
    assert.deepEqual(placeholders(messages.en[key]), placeholders(messages.nl[key]), key)
  }
})

test('the destructive confirmation token stays unchanged for either display language', () => {
  assert.equal(deletionConfirmationText(), 'DELETE MY ACCOUNT')
  for (const locale of ['en', 'nl']) {
    assert.match(translate(locale, 'privacy.delete.confirm', { confirmation: deletionConfirmationText() }), /DELETE MY ACCOUNT/)
    assert.doesNotMatch(translate(locale, 'privacy.delete.confirm', { confirmation: deletionConfirmationText() }), /\{confirmation\}/)
    assert.match(translate(locale, 'privacy.delete.retryIn', { seconds: 17 }), /17s/)
    assert.match(translate(locale, 'privacy.recovery.checkIn', { seconds: 29 }), /29s/)
  }
  assert.match(page, /placeholder=\{deletionConfirmationText\(\)\}/)
  assert.match(page, /confirm: deletionConfirmationText\(\)/)
})

test('known and unknown recovery failures never render raw server or transport details', () => {
  for (const result of [null, { status: 409, data: { code: 'active_subscription', error: 'private-server-detail' } },
    { status: 503, data: { code: 'deletion_cache_boundary_unconfirmed', error: 'private-server-detail' } },
    { status: 500, error: 'private-server-detail' }]) {
    const recovery = buildDeletionRecovery(result)
    for (const locale of ['nl', 'en']) {
      assert.doesNotMatch(JSON.stringify(deletionRecoveryCopy(recovery, translator(locale))), /private-server-detail/)
    }
  }
  for (const kind of ['future-state', '__proto__', undefined]) {
    const copy = deletionRecoveryCopy({ kind, message: 'private-server-detail' }, translator('en'))
    assert.equal(copy.title, translate('en', 'privacy.recovery.unconfirmed.title'))
    assert.doesNotMatch(JSON.stringify(copy), /private-server-detail/)
  }
  assert.doesNotMatch(page, /set(?:Export|Connections)Error\(res\.error/)
  assert.match(page, /deletionRecoveryCopy\(deleteRecovery, t\)/)
  assert.match(confirmation, /deletionRecoveryCopy\(recovery, t\)/)
})

test('pre-send and post-send failures stay materially different in either language', () => {
  const pre = buildSecureDeletionRecoveryUnavailable()
  const post = buildSecureDeletionRecoveryUnavailable({ requestSent: true })
  assert.equal(pre.safeToRetry, false)
  assert.equal(post.safeToRetry, false)
  assert.match(deletionRecoveryCopy(pre, translator('en')).message, /No deletion request was sent/)
  assert.match(deletionRecoveryCopy(post, translator('en')).message, /earlier deletion request was sent/)
  assert.match(deletionRecoveryCopy(pre, translator('nl')).message, /geen verwijderingsaanvraag verstuurd/)
  assert.match(deletionRecoveryCopy(post, translator('nl')).message, /eerdere verwijderingsaanvraag is verstuurd/)
})

test('execution waiting is not translated into completion, cancellation, or retry authority', () => {
  for (const code of ['ai_execution_stop_pending', 'ai_execution_reconciliation_pending']) {
    const recovery = buildDeletionRecovery({ status: 409, data: { code } })
    assert.equal(recovery.safeToRetry, false)
    assert.equal(recovery.preserveOperationId, true)
    const en = deletionRecoveryCopy(recovery, translator('en'))
    const nl = deletionRecoveryCopy(recovery, translator('nl'))
    assert.match(en.message, /not complete/)
    assert.match(nl.message, /niet voltooid/)
    assert.match(en.nextAction, /Do not submit account deletion again/)
    assert.match(nl.nextAction, /Dien accountverwijdering niet opnieuw in/)
  }
  const unknown = deletionRecoveryCopy({ kind: 'ai_execution_pending', messageKey: 'privacy.receipt.title' }, translator('en'))
  assert.equal(unknown.message, translate('en', 'privacy.deletion.execution.earlier'))
})

test('export, connection removal and saved receipts avoid unsupported success or current-owner claims', () => {
  assert.match(page, /t\('privacy\.export\.requested'\)/)
  assert.doesNotMatch(page, /Export downloaded successfully|Will be revoked on account deletion|Download all your personal data/)
  assert.match(translate('en', 'privacy.export.requested'), /download was requested/)
  assert.match(translate('nl', 'privacy.export.requested'), /controleer bij je downloads/)
  assert.match(translate('en', 'privacy.connections.localRemoval'), /Provider-side access revocation is not confirmed/)
  assert.match(translate('nl', 'privacy.connections.localRemoval'), /externe provider wordt hier niet bevestigd/)
  assert.match(translate('en', 'privacy.receipt.description'), /says nothing about any account currently signed in/)
  assert.match(translate('nl', 'privacy.receipt.description'), /zegt niets over een account dat nu eventueel is ingelogd/)
  assert.match(confirmation, /t\('privacy\.receipt\.title'\)/)
  assert.doesNotMatch(confirmation, /Your session has ended|Account deleted/)
  assert.match(confirmation, /formatDate\(receipt.deleted_at/)
  assert.match(page, /formatDate\(c.connected_at/)
})
