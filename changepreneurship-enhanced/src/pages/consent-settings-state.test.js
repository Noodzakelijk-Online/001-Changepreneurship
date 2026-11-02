import assert from 'node:assert/strict'
import test from 'node:test'
import { CONSENT_CATEGORIES, createConsentSettingsController, parseConsentSnapshot } from './consentSettingsState.js'
import { parsePrivacyExecutionStatus, privacyExecutionMessageKey } from './privacyExecutionStatus.js'
import { translate } from '../i18n.js'

function execution(overrides = {}) {
  return { version: 1, state: 'no_execution_blocker', local_execution_pending: false,
    local_stop_pending: false, reconciliation_pending: false, remote_cancellation_confirmed: false, ...overrides }
}
function snapshot(granted = true, overrides = {}) {
  return { user_id: 17, consent: Object.fromEntries(CONSENT_CATEGORIES.map(({ key }) => [key, { granted }])),
    execution: execution(), ...overrides }
}
function deferred() {
  let resolve
  const promise = new Promise(done => { resolve = done })
  return { promise, resolve }
}
function fixture(responses) {
  const calls = [], states = []
  let generation = 1
  const api = {
    captureSession: () => ({ generation }),
    isSessionCurrent: session => generation === session.generation,
    request: async (path, options) => {
      calls.push({ path, options })
      const response = responses.shift()
      if (response instanceof Error) throw response
      return await response
    },
  }
  const controller = createConsentSettingsController(api, 17, state => states.push(state))
  return { controller, calls, states, changeSession: () => { generation++ }, last: () => states.at(-1) }
}

test('only a complete exact-owner, strict-boolean authoritative snapshot is accepted', () => {
  assert.equal(parseConsentSnapshot(snapshot(), 17).consent.AI_PROCESSING, true)
  for (const bad of [null, snapshot(true, { user_id: 18 }), snapshot(true, { consent: {} }),
    snapshot(true, { consent: { ...snapshot().consent, AI_PROCESSING: { granted: 'GRANTED' } } }),
    snapshot(true, { execution: null })]) {
    assert.throws(() => parseConsentSnapshot(bad, 17))
  }
  assert.throws(() => parseConsentSnapshot(snapshot(), '17'))
})

for (const bad of [null, {}, execution({ version: 2 }), execution({ local_execution_pending: 'false' }),
  execution({ state: 'deleted' }), execution({ local_execution_pending: true }),
  execution({ local_stop_pending: true }), execution({ reconciliation_pending: true }),
  execution({ remote_cancellation_confirmed: true }), execution({ state: 'outcome_pending' })]) {
  test(`runtime rejects unknown or inconsistent wire state ${JSON.stringify(bad)}`, () => {
    assert.throws(() => parsePrivacyExecutionStatus(bad))
  })
}

test('active, stopping, outcome and no-blocker copy remain distinct in both languages', () => {
  const cases = [
    [execution({ state: 'confirmation_pending', local_execution_pending: true }), 'running'],
    [execution({ state: 'confirmation_pending', local_execution_pending: true, local_stop_pending: true }), 'stopping'],
    [execution({ state: 'outcome_pending', reconciliation_pending: true }), 'outcome'],
    [execution(), 'noBlocker'],
  ]
  for (const [value, kind] of cases) {
    assert.equal(privacyExecutionMessageKey(value), `privacy.execution.${kind}`)
    for (const locale of ['en', 'nl']) {
      assert.notEqual(translate(locale, `privacy.execution.${kind}`), `privacy.execution.${kind}`)
      assert.notEqual(translate(locale, 'privacy.execution.limits'), 'privacy.execution.limits')
    }
  }
  assert.match(translate('en', 'privacy.execution.running'), /does not mean a stop/)
  assert.match(translate('nl', 'privacy.execution.running'), /niet dat er een stop/)
  assert.match(translate('en', 'privacy.execution.stopping'), /If you request account deletion/)
  assert.match(translate('nl', 'privacy.execution.stopping'), /Als je accountverwijdering aanvraagt/)
})

test('loading has no invented revoked choices; failed reads stay unknown', async () => {
  const pending = deferred()
  const run = fixture([pending.promise])
  const loaded = run.controller.load()
  assert.equal(run.last().phase, 'loading')
  assert.equal(run.last().consent, null)
  pending.resolve({ success: false, status: 503 })
  assert.equal(await loaded, false)
  assert.equal(run.last().phase, 'unavailable')
  assert.equal(run.last().consent, null)
  assert.equal(run.last().execution, null)
  assert.equal(await run.controller.toggle('AI_PROCESSING'), false)
  assert.equal(run.calls.length, 1)
})

test('server snapshot, not a locally inverted toggle, defines current consent and stop status', async () => {
  const readback = deferred()
  const run = fixture([{ success: true, data: snapshot() }, { success: true }, readback.promise])
  await run.controller.load()
  const changed = run.controller.toggle('AI_PROCESSING')
  assert.equal(run.last().consent.AI_PROCESSING, true)
  assert.equal(run.last().pendingCategory, 'AI_PROCESSING')
  assert.equal(await run.controller.toggle('BENCHMARK_SHARING'), false)
  assert.equal(await run.controller.load(), false)
  await Promise.resolve(); await Promise.resolve()
  assert.equal(run.last().phase, 'loading')
  const status = snapshot(false, { execution: execution({ state: 'confirmation_pending', local_execution_pending: true, local_stop_pending: true }) })
  readback.resolve({ success: true, data: status })
  assert.equal(await changed, true)
  assert.equal(run.last().consent.AI_PROCESSING, false)
  assert.equal(run.last().execution.local_stop_pending, true)
  assert.equal(run.last().pendingCategory, '')
  assert.equal(run.calls.filter(call => call.options?.method === 'POST').length, 1)
  assert.equal(run.calls[1].path, '/v1/consent/revoke')
})

test('save acknowledgement plus lost readback is not a failed save or permission to repeat POST', async () => {
  const run = fixture([{ success: true, data: snapshot() }, { success: true }, new Error('lost readback'),
    { success: true, data: snapshot(false) }])
  await run.controller.load()
  assert.equal(await run.controller.toggle('AI_PROCESSING'), false)
  assert.equal(run.last().notice.key, 'consent.savedStatusUnavailable')
  assert.equal(run.last().consent, null)
  assert.equal(await run.controller.toggle('AI_PROCESSING'), false)
  assert.equal(await run.controller.load(), true)
  assert.equal(run.last().notice.key, 'consent.saved')
  assert.equal(run.last().notice.granted, false)
  assert.equal(run.calls.filter(call => call.options?.method === 'POST').length, 1)
})

test('a concurrent change is reported from the fresh snapshot, not the earlier requested toggle', async () => {
  const run = fixture([{ success: true, data: snapshot() }, { success: true }, { success: true, data: snapshot() }])
  await run.controller.load()
  await run.controller.toggle('AI_PROCESSING')
  assert.equal(run.last().consent.AI_PROCESSING, true)
  assert.equal(run.last().notice.granted, true)
})

test('lost mutation response quarantines old choices until a manual read, never retries the mutation', async () => {
  const run = fixture([{ success: true, data: snapshot() }, new Error('lost mutation ACK'),
    { success: true, data: snapshot(false) }])
  await run.controller.load()
  await run.controller.toggle('AI_PROCESSING')
  assert.equal(run.last().notice.key, 'consent.changeUnconfirmed')
  assert.equal(run.last().consent, null)
  assert.equal(run.calls.length, 2)
  await run.controller.load()
  assert.equal(run.last().notice.key, 'consent.reloaded')
  assert.equal(run.calls.filter(call => call.options?.method === 'POST').length, 1)
})

for (const transition of ['owner-session-change', 'unmount']) {
  test(`late snapshot is quarantined after ${transition}`, async () => {
    const pending = deferred()
    const run = fixture([pending.promise])
    const loaded = run.controller.load()
    const count = run.states.length
    if (transition === 'unmount') run.controller.dispose()
    else run.changeSession()
    pending.resolve({ success: true, data: snapshot() })
    assert.equal(await loaded, false)
    assert.equal(run.states.length, count)
    assert.equal(await run.controller.toggle('AI_PROCESSING'), false)
  })
}

test('late successful mutation ACK from an old session does not refresh or change the new owner', async () => {
  const pending = deferred()
  const run = fixture([{ success: true, data: snapshot() }, pending.promise])
  await run.controller.load()
  const changed = run.controller.toggle('AI_PROCESSING')
  const count = run.states.length
  run.changeSession()
  pending.resolve({ success: true })
  assert.equal(await changed, false)
  assert.equal(run.states.length, count)
  assert.equal(run.calls.length, 2)
})

test('required/unknown categories cannot mutate and the insolvency text version stays explicit', async () => {
  const run = fixture([{ success: true, data: snapshot(false) }, { success: true }, { success: true, data: snapshot() }])
  await run.controller.load()
  assert.equal(await run.controller.toggle('ASSESSMENT_DATA'), false)
  assert.equal(await run.controller.toggle('arbitrary'), false)
  await run.controller.toggle('OUTCOME_INSOLVENCY_REPORTING')
  assert.equal(run.calls[1].path, '/v1/consent/grant')
  assert.deepEqual(JSON.parse(run.calls[1].options.body), {
    categories: ['OUTCOME_INSOLVENCY_REPORTING'], consent_text_version: 'insolvency-v1',
  })
})
