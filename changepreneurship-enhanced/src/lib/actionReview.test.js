import assert from 'node:assert/strict'
import test from 'node:test'
import { actionApprovalReview, actionReviewDeadline, actionReviewPath, actionSyncResult, createActionReviewClock, syncHeldActionView } from './actionReview.js'
import { translate } from '../i18n.js'

const instant = Date.parse('2026-10-23T12:00:00Z')
const pending = { approval_status: 'PROPOSED', workspace_id: null, expires_at: '2026-10-23T12:00:00Z' }

for (const delta of [-1, 0, 1]) {
  for (const workspaceReview of [false, true]) {
    test(`pending approval exact expiry boundary delta=${delta}, team=${workspaceReview}`, () => {
      assert.equal(actionApprovalReview({ ...pending, workspace_id: workspaceReview ? 7 : null }, { now: instant + delta, workspaceReview }).canApprove, delta < 0)
    })
  }
}

for (const value of ['2026-10-23T12:00:00Z', '2026-10-23T14:00:00+02:00', '2026-10-23T07:00:00-05:00', '2026-10-23T12:00:00', '2026-10-23T12:00:00.000000']) {
  test(`deadline represents UTC regardless of viewer timezone: ${value}`, () => {
    assert.equal(actionReviewDeadline({ expires_at: value }), instant)
  })
}

for (const value of ['', 'not-a-date', 123, {}, '2026-02-30T12:00:00Z', '2026-10-23T24:00:00Z', '2026-10-23T12:60:00Z']) {
  test(`present unreadable review deadline fails closed: ${JSON.stringify(value)}`, () => {
    assert.equal(actionApprovalReview({ ...pending, expires_at: value }, { now: instant - 1 }).reason, 'action.review.unavailable')
  })
}

test('undated legacy proposals remain compatible without a computed 72-hour TTL', () => {
  for (const approval_status of ['PROPOSED', 'REVIEWED']) {
    for (const expires_at of [null, undefined]) {
      assert.equal(actionApprovalReview({ approval_status, expires_at, proposed_at: '2000-01-01' }).canApprove, true)
    }
  }
})

test('workspace approvals require the team surface, independent of an unexpired deadline', () => {
  const action = { ...pending, workspace_id: 7 }
  assert.equal(actionApprovalReview(action, { now: instant - 1 }).reason, 'action.review.workspace')
  assert.equal(actionApprovalReview(action, { now: instant - 1, workspaceReview: true }).canApprove, true)
  assert.equal(actionReviewPath(action), '/workspaces')
  assert.equal(actionReviewPath(pending), '/action-center')
})

test('a personal proposal cannot become a team approval without a team context', () => {
  assert.equal(actionApprovalReview(pending, { now: instant - 1, workspaceReview: true }).reason, 'action.review.scopeUnavailable')
})

test('stale flag blocks both surfaces even with future or missing expiry', () => {
  for (const expires_at of [null, '2999-01-01T00:00:00Z']) {
    for (const workspaceReview of [false, true]) {
      assert.equal(actionApprovalReview({ ...pending, expires_at, is_stale: true }, { workspaceReview }).reason, 'action.review.stale')
    }
  }
})

test('approval eligibility does not manufacture approval for executing or terminal work', () => {
  for (const approval_status of ['APPROVED', 'EXECUTING', 'MANUAL_SEND_REQUIRED', 'EXECUTED', 'STALE', 'EXPIRED', 'QUEUED', 'FAILED', 'REJECTED', 'CANCELLED', 'OUTCOME_RECORDED']) {
    assert.equal(actionApprovalReview({ ...pending, approval_status }).reason, 'action.review.notPending')
  }
})

test('sync holds and unknown hold reasons never become green up-to-date messages', () => {
  for (const renewal_blocked of ['WORKSPACE_REVIEW_REQUIRED', 'ACTION_RESOLUTION_REQUIRED', 'AMBIGUOUS_DELIVERY_REQUIRES_RESOLUTION', 'FUTURE_UNKNOWN_HOLD']) {
    const result = actionSyncResult({ success: true, data: { renewal_blocked, created: false, source_refresh_required: true } })
    assert.equal(result.tone, 'warning')
    assert.equal(result.refreshRequired, true)
    assert.notEqual(result.messageKey, 'action.sync.upToDate')
    for (const locale of ['en', 'nl']) assert.notEqual(translate(locale, result.messageKey), result.messageKey)
  }
})

test('ordinary sync created/replaced/current responses retain their distinct meanings', () => {
  for (const [data, key] of [
    [{ created: true }, 'action.sync.created'],
    [{ created: true, stale_replaced: true }, 'action.sync.staleReplaced'],
    [{ created: false }, 'action.sync.upToDate'],
    [{ created: false, source_refresh_required: true }, 'action.sync.refreshRequired'],
  ]) assert.equal(actionSyncResult({ success: true, data }).messageKey, key)
  assert.equal(actionSyncResult({ success: true }).ok, false)
})

test('malformed sync payloads cannot claim a current proposal or exploit object prototype keys', () => {
  for (const data of [null, [], {}, { created: 'false' }]) assert.equal(actionSyncResult({ success: true, data }).ok, false)
  for (const renewal_blocked of ['toString', 'constructor', false, {}]) {
    const result = actionSyncResult({ success: true, data: { renewal_blocked, created: false } })
    assert.equal(result.tone, 'warning')
    assert.equal(result.messageKey, 'action.sync.unknownHold')
  }
})

test('a held action is displayed once, using refreshed collection state when available', () => {
  const reported = Object.freeze({ id: 42, approval_status: 'MANUAL_SEND_REQUIRED' })
  const refreshed = Object.freeze({ id: 42, approval_status: 'EXECUTED' })
  const result = { hold: 'ACTION_RESOLUTION_REQUIRED', action: reported }
  assert.deepEqual(syncHeldActionView(result), { action: reported, showStandalone: true })
  assert.deepEqual(syncHeldActionView(result, { pending: [refreshed] }), { action: refreshed, showStandalone: false })
  assert.deepEqual(syncHeldActionView(result, { history: [refreshed], showHistory: true }), { action: refreshed, showStandalone: false })
  assert.deepEqual(syncHeldActionView(result, { history: [refreshed], showHistory: false }), { action: refreshed, showStandalone: true })
  assert.deepEqual(syncHeldActionView(result, { pending: [refreshed], loading: true }), { action: reported, showStandalone: false })
  assert.deepEqual(syncHeldActionView(result, { history: [refreshed], historyUnavailable: true }), { action: reported, showStandalone: true })
  assert.deepEqual(syncHeldActionView({ hold: 'UNKNOWN_HOLD', action: {} }), { action: null, showStandalone: false })
})

test('new review and sync copy is translated in English and Dutch', () => {
  for (const key of ['open', 'openWorkspace', 'openJourney', 'scopeUnavailable', 'openHistory', 'dismiss', 'notPending', 'expired', 'stale', 'workspace', 'unavailable']) {
    for (const locale of ['en', 'nl']) assert.notEqual(translate(locale, `action.review.${key}`), `action.review.${key}`)
  }
})

function fakeClock(deadline) {
  let time = instant
  let serial = 0
  const timers = new Map()
  const events = new Map()
  const focusTarget = { addEventListener: (name, fn) => events.set(name, fn), removeEventListener: name => events.delete(name) }
  const store = createActionReviewClock(deadline, {
    now: () => time, setTimer: (fn, delay) => { const id = ++serial; timers.set(id, { fn, delay }); return id },
    clearTimer: id => timers.delete(id), focusTarget, visibilityTarget: focusTarget,
  })
  return { store, timers, events, advance: value => { time = value } }
}

test('external review clock refreshes at the exact deadline, caches snapshots and cleans up', () => {
  const fixture = fakeClock(instant + 100)
  let notifications = 0
  assert.equal(fixture.timers.size, 0)
  const stop = fixture.store.subscribe(() => { notifications++ })
  assert.equal(fixture.timers.size, 1)
  assert.equal([...fixture.timers.values()][0].delay, 100)
  fixture.advance(instant + 100)
  // Time alone does not make getSnapshot return a different value per read.
  assert.equal(fixture.store.getSnapshot(), instant)
  const callback = [...fixture.timers.values()][0].fn
  callback()
  assert.equal(fixture.store.getSnapshot(), instant + 100)
  assert.equal(fixture.timers.size, 0)
  assert.equal(actionApprovalReview(pending, { now: fixture.store.getSnapshot() }).canApprove, false)
  assert.equal(notifications, 2)
  stop()
  assert.equal(fixture.events.size, 0)
  callback() // A queued callback after cleanup cannot restart a timer.
  assert.equal(fixture.timers.size, 0)
})

test('focus and visibility refresh a suspended tab without polling or automatic mutation', () => {
  const fixture = fakeClock(instant + 100)
  const stop = fixture.store.subscribe(() => {})
  fixture.advance(instant + 200)
  fixture.events.get('focus')()
  assert.equal(fixture.store.getSnapshot(), instant + 200)
  assert.equal(fixture.timers.size, 0)
  fixture.advance(instant + 300)
  fixture.events.get('visibilitychange')()
  assert.equal(fixture.store.getSnapshot(), instant + 300)
  stop()
})

test('far-future deadlines use bounded timer chunks and survive subscribe-cleanup-resubscribe', () => {
  const fixture = fakeClock(instant + 2147483647 + 100)
  const stop = fixture.store.subscribe(() => {})
  assert.equal([...fixture.timers.values()][0].delay, 2147483647)
  stop()
  assert.equal(fixture.timers.size, 0)
  assert.equal(fixture.events.size, 0)
  const stopAgain = fixture.store.subscribe(() => {})
  assert.equal(fixture.timers.size, 1)
  assert.equal(fixture.events.size, 2)
  stopAgain()
})
