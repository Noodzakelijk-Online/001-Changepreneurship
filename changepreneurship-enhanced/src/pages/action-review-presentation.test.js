import assert from 'node:assert/strict'
import { existsSync, readFileSync } from 'node:fs'
import test from 'node:test'

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8').replace(/\r\n/g, '\n')
const source = read('./ActionCenterPage.jsx')
const policyUrl = new URL('../lib/actionReview.js', import.meta.url)
const policy = existsSync(policyUrl) ? await import(policyUrl.href) : {}

// Execute the actual component's pre-JSX controller with hook/API spies.
// This is a handler seam, not a React render, browser or provider test.
function controller(action) {
  const start = source.indexOf('function ActionCard(')
  const end = source.indexOf('\n  return (\n    <>', start)
  assert.ok(start >= 0 && end > start)
  const calls = []
  const notices = []
  const deps = {
    ...policy,
    useI18n: () => ({ t: key => key, formatDate: String }),
    useState: value => [typeof value === 'function' ? value() : value, () => {}],
    useEffect: () => {},
    useActionReview: value => policy.actionApprovalReview?.(value),
    ACTION_META: {}, ICON_COLORS: {}, Activity: null,
    emailReviewPayload: () => null,
    commitmentTypeForAction: () => null,
    apiService: { request: async (...args) => {
      calls.push(args)
      return { success: true, data: {} }
    } },
  }
  const build = Function(...Object.keys(deps), `${source.slice(start, end)}
    return { submitApproval, handleApprove, isApproved, isExecuting, isQueued }; }
    return ActionCard;`)
  return {
    ...build(...Object.values(deps))({ action, onRefresh() {}, onMutationFailure: value => notices.push(value) }),
    calls, notices,
  }
}

for (const [name, action] of [
  ['expired proposal', { expires_at: '2000-01-01T00:00:00Z' }],
  ['stale proposal', { is_stale: true }],
  ['workspace proposal on personal screen', { workspace_id: 7 }],
]) {
  test(`Action Center submit blocks ${name} before an approval request`, async () => {
    const instance = controller({ id: 42, action_type: 'DRAFT_DOCUMENT', approval_status: 'PROPOSED', ...action })
    await instance.submitApproval()
    assert.equal(instance.calls.length, 0, 'must not POST a known-ineligible approval')
    assert.ok(instance.notices.some(Boolean), 'explain the review blocker')
  })
}

test('current personal proposal can still be approved without executing', async () => {
  const instance = controller({ id: 42, action_type: 'DRAFT_DOCUMENT', approval_status: 'PROPOSED', expires_at: '2999-01-01T00:00:00Z' })
  await instance.submitApproval()
  assert.equal(instance.calls.length, 1)
  assert.equal(instance.calls[0][0], '/v1/actions/42/approve')
})

test('proposal expiring after the controller was read is checked again at submit', async t => {
  let now = Date.parse('2026-10-23T12:00:00Z')
  t.mock.method(Date, 'now', () => now)
  const instance = controller({ id: 42, action_type: 'DRAFT_DOCUMENT', approval_status: 'PROPOSED', expires_at: '2026-10-23T12:00:00.001Z' })
  now += 1
  await instance.submitApproval()
  assert.equal(instance.calls.length, 0)
  assert.ok(instance.notices.includes('action.review.expired'))
})

test('requested APPROVED work and legacy QUEUED work do not expose another execute control', () => {
  for (const approval_status of ['APPROVED', 'QUEUED']) {
    const instance = controller({ id: 42, action_type: 'DRAFT_DOCUMENT', approval_status, queued_at: '2026-10-23T12:00:00Z' })
    assert.equal(instance.isApproved, false)
    assert.equal(instance.isQueued, true)
  }
  const approved = controller({ id: 42, action_type: 'DRAFT_DOCUMENT', approval_status: 'APPROVED', queued_at: null, expires_at: '2000-01-01T00:00:00Z' })
  assert.equal(approved.isApproved, true, 'old review deadline does not revoke authorized execution')
})

test('the exact held action is surfaced without relying on a paginated history search', () => {
  assert.match(source, /syncHeldActionView\(syncResult/)
  assert.match(source, /heldActionView\.showStandalone && heldActionView\.action/)
  assert.match(source, /<ActionCard action=\{heldActionView\.action\}/)
  assert.match(source, /const handleOutcomeRecorded = useCallback\(async \(\) => \{\s*setSyncResult\(null\)/)
  assert.equal(source.match(/action=\{action\.id === heldActionView\.action\?\.id \? heldActionView\.action : action\}/g)?.length, 2)
})

async function sync(result) {
  const start = source.indexOf('const handleSyncFromState = useCallback(async () => {')
  const end = source.indexOf('\n  }, [load, t])', start)
  assert.ok(start >= 0 && end > start)
  const states = []
  const deps = {
    ...policy, useCallback: callback => callback,
    setSyncing() {}, setSyncResult: value => states.push(value), load() {},
    t: key => key, apiService: { request: async () => result },
  }
  const run = Function(...Object.keys(deps), `${source.slice(start, end)}
    }, []); return handleSyncFromState();`)
  await run(...Object.values(deps))
  return states.at(-1)
}

for (const hold of ['WORKSPACE_REVIEW_REQUIRED', 'ACTION_RESOLUTION_REQUIRED', 'AMBIGUOUS_DELIVERY_REQUIRES_RESOLUTION']) {
  test(`sync presents ${hold} as a hold, not up to date`, async () => {
    const result = await sync({ success: true, data: { created: false, renewal_blocked: hold, source_refresh_required: true } })
    assert.equal(result.tone, 'warning')
    assert.notEqual(result.messageKey, 'action.sync.upToDate')
    assert.ok(result.messageKey)
  })
}

test('sync clears busy and explains a rejected request', async () => {
  const result = await sync({ success: false, error: 'Synthetic failure' })
  assert.equal(result.ok, false)
  assert.equal(result.error, 'Synthetic failure')
})

for (const path of ['./MVPActionReviewPage.jsx', '../components/dashboard/PendingActionsWidget.jsx']) {
  test(`${path} routes to full review rather than blind inline approval`, () => {
    const surface = read(path)
    assert.doesNotMatch(surface, /apiService\.request\(`\/v1\/actions\/\$\{(?:actionId|id)\}\/approve/)
    assert.match(surface, /actionReviewPath/)
  })
}

function workspaceController(action) {
  const page = read('./WorkspaceTeamPage.jsx')
  const start = page.indexOf('async function decideReview(')
  const end = page.indexOf('\n  return (', start)
  assert.ok(start >= 0 && end > start)
  const calls = []
  const errors = []
  const deps = {
    ...policy, selectedWorkspace: { id: 7 }, reviewActions: [action],
    reviewReasons: { 42: 'Synthetic review reason' }, reviewPage: 1,
    setError: message => errors.push(message), t: key => key,
    pageAfterRemoval: () => 1, setWorkspaceSaving() {},
    activeWorkspaceIdRef: { current: 7 }, isCurrentWorkspaceResult: () => true,
    setReviewReasons() {}, setNotice() {}, loadReviewActions() {},
    apiService: { post: async (...args) => { calls.push(args); return { success: true, data: {} } } },
  }
  const build = Function(...Object.keys(deps), `${page.slice(start, end)}; return decideReview;`)
  return { decide: build(...Object.values(deps)), calls, errors }
}

for (const field of [{ expires_at: '2000-01-01T00:00:00Z' }, { is_stale: true }]) {
  test(`team decision cannot approve obsolete work ${JSON.stringify(field)}`, async () => {
    const instance = workspaceController({ id: 42, workspace_id: 7, approval_status: 'PROPOSED', ...field })
    await instance.decide(42, 'approve')
    assert.equal(instance.calls.length, 0)
    assert.ok(instance.errors.some(Boolean))
  })
}

test('team rejection remains available after expiry and current team approval remains separate', async () => {
  const obsolete = workspaceController({ id: 42, workspace_id: 7, approval_status: 'PROPOSED', expires_at: '2000-01-01T00:00:00Z' })
  await obsolete.decide(42, 'reject')
  assert.equal(obsolete.calls.length, 1)
  assert.equal(obsolete.calls[0][1].decision, 'reject')
  const current = workspaceController({ id: 42, workspace_id: 7, approval_status: 'PROPOSED', expires_at: '2999-01-01T00:00:00Z' })
  await current.decide(42, 'approve')
  assert.equal(current.calls.length, 1)
  assert.equal(current.calls[0][1].decision, 'approve')
})

test('a mismatched team row cannot be submitted through the currently selected team', async () => {
  const instance = workspaceController({ id: 42, workspace_id: 8, approval_status: 'PROPOSED', expires_at: '2999-01-01T00:00:00Z' })
  await instance.decide(42, 'approve')
  assert.equal(instance.calls.length, 0)
  assert.ok(instance.errors.includes('action.review.scopeUnavailable'))
})
