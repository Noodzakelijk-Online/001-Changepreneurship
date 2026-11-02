import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { messages } from '../i18n.js';
import { classifyInsightsExecutionBlock, createInsightsRequestGate } from './insightsExecutionState.js';

const pending = {
  success: false, status: 503,
  data: { error_code: 'AI_EXECUTION_UNCONFIRMED', execution_status: 'pending',
    retryable: false, reconciliation_required: true },
};

// Execute the actual application callback, not a reimplementation of its request
// flow. Setters/transport are controlled; this is not React/browser/API proof.
const pageSource = readFileSync(new URL('./AIInsightsPage.jsx', import.meta.url), 'utf8');
const fetchBody = pageSource.match(/const fetchReport = useCallback\(async \(forceRefresh = false, approvalToken = null\) => \{([\s\S]*?)\n {2}\}, \[[^\n]+\]\);/)?.[1];
assert.ok(fetchBody);
function callbackFixture(getInsightsReport) {
  const state = {};
  const events = [];
  const session = { token: 'synthetic-owner-session', generation: 1 };
  let current = true;
  const gate = createInsightsRequestGate();
  const env = {
    apiService: { isAuthenticated: () => true, captureSession: () => session,
      isSessionCurrent: () => current, getInsightsReport },
    navigate: (...args) => events.push(args), sessionToken: session.token,
    reportRequestGate: gate, retryStorageKey: 'synthetic-cooldown',
    readRetryDeadline: () => null, createRetryDeadline: () => 100,
    persistRetryDeadline: () => {},
    reportRequestSequence: { current: 0 }, mountedRef: { current: true },
  };
  for (const key of ['HasRequested', 'Loading', 'PreparingQuote', 'Error', 'ConsentError',
    'NeedsConsent', 'RequiredConsents', 'Generation', 'CostQuote', 'Report', 'AiConfidence']) {
    env[`set${key}`] = value => { state[key] = value; };
  }
  const fetchReport = new Function(...Object.keys(env),
    `return async (forceRefresh = false, approvalToken = null) => {${fetchBody}};`)(...Object.values(env));
  return { fetchReport, gate, state, events, switchSession: () => { current = false; } };
}

test('actual callback sends once during double click and never retries a pending response', async () => {
  let release;
  let calls = 0;
  const response = new Promise(resolve => { release = resolve; });
  const f = callbackFixture(async () => { calls++; return response; });
  const first = f.fetchReport(true, 'synthetic-approval');
  await f.fetchReport(true, 'synthetic-approval');
  assert.equal(calls, 1);
  release(pending);
  await first;
  assert.equal(f.state.Error.executionBlock.kind, 'execution_pending');
  assert.equal(f.state.Loading, false);
  assert.equal(f.state.CostQuote, null);
  await f.fetchReport(false);
  assert.equal(calls, 1);
});

for (const [name, result] of [
  ['reconciliation', { data: { reconciliation_required: true, retryable: true } }],
  ['nonretryable', { data: { retryable: false, credits_charged: false } }],
  ['unreadable', { outcomeUnconfirmed: true, code: 'INVALID_RESPONSE' }],
  ['conflicting report', { success: true, data: { ...pending.data, report: {} } }],
]) {
  test(`actual callback suppresses generation retry for ${name}`, async () => {
    let calls = 0;
    const f = callbackFixture(async () => { calls++; return result; });
    await f.fetchReport(false);
    assert.ok(f.state.Error.executionBlock);
    assert.equal(f.state.Report, undefined);
    await f.fetchReport(true, 'synthetic-approval');
    assert.equal(calls, 1);
  });
}

test('actual callback treats an approved network exception as unknown and never exposes its details', async () => {
  let calls = 0;
  const f = callbackFixture(async () => { calls++; throw new Error('private transport detail'); });
  await f.fetchReport(true, 'synthetic-approval');
  assert.equal(f.state.Error.executionBlock.kind, 'outcome_unknown');
  assert.doesNotMatch(JSON.stringify(f.state.Error), /private transport detail/);
  await f.fetchReport(true, 'synthetic-approval');
  assert.equal(calls, 1);
});

for (const [name, status, body] of [
  ['proxy HTML', 503, '<html>private proxy detail</html>'],
  ['truncated JSON', 502, '{"private":'],
  ['JSON without retry policy', 500, '{"error":"private server detail"}'],
  ['request timeout', 408, ''],
  ['empty successful object', 200, '{}'],
  ['successful null', 200, 'null'],
  ['successful array', 200, '[]'],
  ['bodyless successful response', 204, null],
]) {
  test(`real API parsing plus actual approved callback blocks ${name}`, async t => {
    const originalWindow = globalThis.window;
    const originalFetch = globalThis.fetch;
    const values = new Map([['changepreneurship_session_token', 'synthetic-owner-session']]);
    let calls = 0;
    globalThis.window = {
      sessionStorage: { getItem: key => values.get(key) ?? null,
        setItem: (key, value) => values.set(key, value), removeItem: key => values.delete(key) },
      localStorage: { removeItem() {} }, dispatchEvent: () => true,
    };
    globalThis.fetch = async (_url, options) => {
      calls++;
      assert.equal(options.method, 'POST');
      assert.equal(JSON.parse(options.body).approval_token, 'synthetic-approval');
      return new Response(body, { status });
    };
    t.after(() => { globalThis.window = originalWindow; globalThis.fetch = originalFetch; });
    const { default: api } = await import(`../services/api.js?insights-execution=${crypto.randomUUID()}`);
    const f = callbackFixture(api.getInsightsReport.bind(api));
    await f.fetchReport(true, 'synthetic-approval');
    assert.equal(f.state.Error.executionBlock?.kind, 'outcome_unknown');
    assert.doesNotMatch(JSON.stringify(f.state.Error), /private|proxy detail/);
    await f.fetchReport(true, 'synthetic-approval');
    assert.equal(calls, 1);
  });
}

test('actual callback keeps stale and old-owner pending results out of the current view', async () => {
  for (const stale of [false, true]) {
    let release;
    const response = new Promise(resolve => { release = resolve; });
    const f = callbackFixture(async () => response);
    const first = f.fetchReport(false);
    if (!stale) f.switchSession();
    release({ ...pending, stale });
    await first;
    assert.equal(f.state.Error, null);
    assert.equal(f.gate.blocked, null);
    assert.equal(f.gate.busy, false);
  }
});

test('actual callback still handles 401, credits, consent and quote without inventing execution', async () => {
  for (const [result, key] of [
    [{ status: 401 }, null],
    [{ status: 402, requiresCredits: true }, 'Error'],
    [{ consentRequired: ['AI_PROCESSING'] }, 'NeedsConsent'],
    [{ status: 428, data: { approval_required: true, quote: { synthetic: true } } }, 'CostQuote'],
  ]) {
    const f = callbackFixture(async () => result);
    await f.fetchReport(false);
    assert.equal(f.gate.blocked, null);
    if (key) assert.ok(f.state[key]);
    else assert.equal(f.events[0][0], '/login');
  }
});

test('known execution uncertainty overrides conflicting success, retry and quote hints', () => {
  for (const result of [pending,
    { ...pending, success: true, data: { ...pending.data, report: {}, retryable: true } },
    { ...pending, status: 428, data: { ...pending.data, approval_required: true } },
    { data: { execution_status: 'pending' } },
    { data: { error_code: 'AI_EXECUTION_UNCONFIRMED' } },
  ]) {
    assert.equal(classifyInsightsExecutionBlock(result).kind, 'execution_pending');
  }
});

test('reconciliation blocks generation even when a retry hint is true', () => {
  for (const data of [
    { reconciliation_required: true, retryable: true },
    { error_code: 'BILLING_RECONCILIATION_REQUIRED' },
  ]) assert.equal(classifyInsightsExecutionBlock({ data }).kind, 'reconciliation_pending');
});

test('explicit nonretryable and unreadable outcomes do not claim running work or a refund', () => {
  assert.equal(classifyInsightsExecutionBlock({ data: { retryable: false, credits_charged: false } }).kind, 'retry_blocked');
  assert.equal(classifyInsightsExecutionBlock({ success: false, outcomeUnconfirmed: true }).kind, 'outcome_unknown');
  for (const result of [null, undefined, {}, { success: false }, { status: 429 },
    { status: 402, requiresCredits: true }, { status: 428, data: { approval_required: true } },
    { data: { retryable: true } }, { data: { retryable: 'false', reconciliation_required: 'true' } },
  ]) assert.equal(classifyInsightsExecutionBlock(result), null);
});

test('display classification contains only whitelisted copy, never wire secrets or authority', () => {
  const block = classifyInsightsExecutionBlock({ ...pending,
    data: { ...pending.data, error: 'private-provider-detail', approval_token: 'private-token',
      safeToRetry: true, messageKey: 'untrusted.key' } });
  assert.deepEqual(Object.keys(block).sort(), ['kind', 'messageKey', 'titleKey']);
  assert.doesNotMatch(JSON.stringify(block), /private-|untrusted/);
  assert.equal(Object.isFrozen(block), true);
});

test('request gate prevents concurrent dispatch, then latches a blocked result', async () => {
  const gate = createInsightsRequestGate();
  let release;
  let dispatches = 0;
  const wire = new Promise(resolve => { release = resolve; });
  const dispatch = async () => {
    if (!gate.begin()) return;
    dispatches++;
    try { gate.observe(await wire); } finally { gate.finish(); }
  };
  const first = dispatch();
  await dispatch();
  assert.equal(dispatches, 1);
  release(pending);
  await first;
  assert.equal(gate.busy, false);
  assert.equal(gate.blocked.kind, 'execution_pending');
  await dispatch();
  assert.equal(dispatches, 1);
});

test('later status, success, cooldown, approval and local no-blocker observations cannot unlock a request', () => {
  const gate = createInsightsRequestGate();
  gate.begin();
  const original = gate.observe(pending);
  gate.finish();
  for (const result of [
    { success: true, data: { state: 'no_execution_blocker' } },
    { success: true, data: { report: {}, retryable: true } },
    { status: 428, data: { approval_required: true, quote: {} } },
    { status: 429, retryAfterSeconds: 0 },
    null,
  ]) {
    assert.equal(gate.observe(result), original);
    gate.finish();
    assert.equal(gate.begin(), false);
  }
  assert.equal(createInsightsRequestGate().blocked, null, 'a new owner page has independent state');
});

test('successful quote and explicitly retryable failure retain the existing manual request path', () => {
  const gate = createInsightsRequestGate();
  for (const result of [{ status: 428, data: { approval_required: true } },
    { success: false, data: { retryable: true } }, { success: true, data: { report: {} } }]) {
    assert.equal(gate.begin(), true);
    assert.equal(gate.observe(result), null);
    gate.finish();
  }
});

test('only locally approved context triggers the conservative server-error/missing-report rule', () => {
  for (const result of [{ success: false, status: 503, data: null },
    { success: false, status: 408 }, { success: true, data: {} }]) {
    assert.equal(classifyInsightsExecutionBlock(result), null);
    assert.equal(classifyInsightsExecutionBlock(result, { approvedRequest: true }).kind, 'outcome_unknown');
    assert.equal(classifyInsightsExecutionBlock({ ...result, approvedRequest: true }), null);
  }
  assert.equal(classifyInsightsExecutionBlock({ success: false, status: 503,
    data: { retryable: true } }, { approvedRequest: true }), null);
  assert.equal(classifyInsightsExecutionBlock({ success: true, data: { report: {} } },
    { approvedRequest: true }), null);
});

test('all waiting and unavailable copy is bilingual and does not authorize cancellation, refund or retry', () => {
  for (const locale of ['en', 'nl']) {
    for (const result of [pending, { data: { reconciliation_required: true } },
      { outcomeUnconfirmed: true }, { data: { retryable: false } }]) {
      const block = classifyInsightsExecutionBlock(result);
      for (const key of [block.titleKey, block.messageKey, 'insights.execution.reviewStatus']) {
        assert.ok(messages[locale][key], `${locale}:${key}`);
        assert.doesNotMatch(messages[locale][key], /\{\w+\}/);
      }
    }
  }
  assert.match(messages.en['insights.execution.pending'], /not confirmed|unconfirmed/);
  assert.match(messages.en['insights.execution.reconciliation'], /reconcil/i);
  assert.match(messages.en['insights.execution.reviewGuidance'], /does not authorize/);
  assert.match(messages.nl['insights.execution.reviewGuidance'], /geen toestemming/);
});

test('the actual page observes current-session responses before success and never renders a retry for blocked work', () => {
  const source = readFileSync(new URL('./AIInsightsPage.jsx', import.meta.url), 'utf8');
  const fetch = source.slice(source.indexOf('const fetchReport = useCallback'), source.indexOf('const grantAiConsent = useCallback'));
  assert.ok(fetch.indexOf('reportRequestGate.begin()') < fetch.indexOf('apiService.getInsightsReport'));
  assert.ok(fetch.indexOf('|| result.stale') < fetch.indexOf('reportRequestGate.observe(result,'));
  assert.ok(fetch.indexOf('reportRequestGate.observe(result,') < fetch.indexOf('result.success && result.data?.report'));
  assert.match(fetch, /setError\(\{ executionBlock \}\)/);
  assert.match(fetch, /reportRequestGate\.finish\(\)/);
  assert.match(fetch, /observe\(\{ outcomeUnconfirmed: true \}\)/);
  assert.match(source, /executionBlock=\{error\.executionBlock\}/);
  const view = source.slice(source.indexOf('const ErrorState ='), source.indexOf('export const CostApprovalState'));
  assert.match(view, /executionBlock \? \([\s\S]*<Link to="\/consent-settings">[\s\S]*\) : requiresCredits/);
  assert.match(view, /t\(executionBlock\.messageKey\)/);
  assert.match(source, /key=\{`\$\{user\?\.id \|\| 'unknown'\}:\$\{sessionGeneration\}`\}/);
});
