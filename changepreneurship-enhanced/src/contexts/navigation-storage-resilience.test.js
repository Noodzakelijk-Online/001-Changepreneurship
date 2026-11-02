import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const source = file => readFileSync(new URL(file, import.meta.url), 'utf8');
const navBody = source('./NavigationContext.jsx').match(/export const NavigationProvider = \(\{ children \}\) => \{([\s\S]*?)\n {2}return \(/)?.[1];
const app = source('../App.jsx');
const openPhaseBody = app.match(/const openPhase = \(phaseId\) => \{([\s\S]*?)\n {2}\};/)?.[1];
const resetPhaseBody = app.match(/\/\/ --- Phase 1:[\s\S]*?useEffect\(\(\) => \{([\s\S]*?)\n {2}\/\/ eslint-disable-next-line/)?.[1];
const bannerBody = source('../components/dashboard/StaleDataBanner.jsx').match(/useEffect\(\(\) => \{([\s\S]*?)\n {2}\}, \[\]\)/)?.[1];
for (const body of [navBody, openPhaseBody, resetPhaseBody, bannerBody]) assert.ok(body);

function denyStorage(t, kind, operation) {
  const previous = Object.getOwnPropertyDescriptor(globalThis, kind);
  const storage = Object.fromEntries(['getItem', 'setItem', 'removeItem'].map(name => [name, () => {
    if (name === operation) throw new DOMException('Synthetic storage failure', 'SecurityError');
    return null;
  }]));
  Object.defineProperty(globalThis, kind, {
    configurable: true,
    get() {
      if (operation === 'getter') throw new DOMException('Synthetic storage denial', 'SecurityError');
      return storage;
    },
  });
  t.after(() => {
    if (previous) Object.defineProperty(globalThis, kind, previous);
    else delete globalThis[kind];
  });
}

function navigationEffects(progress = {}) {
  const effects = [];
  const changes = [];
  let state = 0;
  // Execute actual effect declarations, not JSX or React rendering. Only the
  // hook scheduler/path engine are controlled; storage statements are original.
  new Function('useState', 'useEffect', 'useCallback', 'getNavigationStructure',
    'fromCode', 'toCode', 'normalizePath', 'clearOwnerScopedUiStorage', navBody)(
    () => {
      const index = state++;
      return [[[{ id: 'phase-a' }], { phaseId: 'phase-a' }, progress][index],
        value => changes.push([index, value])];
    },
    effect => effects.push(effect), callback => callback, () => Promise.resolve([]),
    () => ({}), () => '1.1.1.1', () => ({ phaseId: 'fallback' }), () => {},
  );
  return { effects, changes };
}

for (const operation of ['getter', 'getItem']) {
  test(`navigation chooses its normalized default when stored location ${operation} is denied`, t => {
    denyStorage(t, 'localStorage', operation);
    const { effects, changes } = navigationEffects();
    assert.doesNotThrow(() => effects[1]());
    assert.deepEqual(changes, [[1, { phaseId: 'fallback' }]]);
  });
}

test('navigation persistence cannot break an active path or visited-question state', t => {
  denyStorage(t, 'localStorage', 'setItem');
  const { effects } = navigationEffects({ question: true });
  assert.doesNotThrow(() => effects[2]());
  assert.doesNotThrow(() => effects[3]());
});

test('empty navigation progress remains usable when preference removal is denied', t => {
  denyStorage(t, 'localStorage', 'removeItem');
  assert.doesNotThrow(() => navigationEffects().effects[3]());
});

test('a phase opens and its blocked message clears even if phase-preference writing fails', t => {
  denyStorage(t, 'localStorage', 'setItem');
  const calls = [];
  const open = new Function('setSelectedPhase', 'updatePhase', 'setBlockedPhaseId',
    `return phaseId => {${openPhaseBody}};`)(
    value => calls.push(['select', value]), value => calls.push(['phase', value]),
    value => calls.push(['blocked', value]),
  );
  assert.doesNotThrow(() => open('phase-a'));
  assert.deepEqual(calls, [['select', 'phase-a'], ['phase', 'phase-a'], ['blocked', null]]);
});

test('the plain assessment picker reset tolerates denied preference removal', t => {
  denyStorage(t, 'localStorage', 'removeItem');
  const originalWindow = globalThis.window;
  globalThis.window = { location: { search: '' } };
  t.after(() => { globalThis.window = originalWindow; });
  const calls = [];
  const reset = new Function('slugPhaseId', 'setSelectedPhase', 'setBlockedPhaseId',
    'setPendingRequestedPhaseId', 'updatePhase', 'PHASE_NUMBER_TO_ID', resetPhaseBody);
  assert.doesNotThrow(() => reset(null, value => calls.push(value), value => calls.push(value),
    value => calls.push(value), value => calls.push(value), {}));
  assert.deepEqual(calls, [null, null, null, null]);
});

for (const operation of ['getter', 'getItem', 'setItem']) {
  test(`reentry effect still requests its advisory when session-marker ${operation} fails`, async t => {
    denyStorage(t, 'sessionStorage', operation);
    const calls = [];
    const snapshots = [];
    const effect = new Function('apiService', 'setSnapshot', bannerBody)(
      { request: endpoint => {
        calls.push(endpoint);
        return Promise.resolve({ success: true, data: { inactivity_level: 1 } });
      } }, value => snapshots.push(value),
    );
    // Creating the Function above executes the real effect immediately.
    assert.equal(effect, undefined);
    await Promise.resolve();
    assert.deepEqual(calls, ['/v1/routing/reentry']);
    assert.deepEqual(snapshots, [{ inactivity_level: 1 }]);
  });
}
