import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const source = readFileSync(new URL('./GlobalPlatformAlerts.jsx', import.meta.url), 'utf8');
const buildAlertsSource = source.slice(
  source.indexOf('function buildAlerts'),
  source.indexOf('const PHASE_SLUGS'),
);
const buildAlerts = Function(`${buildAlertsSource}; return buildAlerts;`)();

test('surfaces canonical hard blockers above other alerts without dismissal', () => {
  const [alert] = buildAlerts([], [{
    id: 41,
    level: 5,
    severity: 'HARD_STOP',
    what_is_blocked: ['all_platform_activities'],
    unlock_condition: 'Review your stability plan before continuing.',
  }], 2, []);

  assert.deepEqual(alert, {
    id: 'blocker_41',
    type: 'blocker',
    priority: 12,
    message: 'Review your stability plan before continuing.',
    action: 'Review blockers',
    path: '/dashboard',
    dismissKey: null,
  });
});

test('maps canonical BLOCKED phase gates using their entry IDs', () => {
  const [alert] = buildAlerts([{
    id: 'idea_discovery',
    order: 2,
    status: 'BLOCKED',
    lock_reason: 'Complete Self Discovery first',
  }], [], 0, []);

  assert.equal(alert.id, 'phase_blocker_idea_discovery');
  assert.equal(alert.priority, 10);
  assert.equal(alert.dismissKey, null);
  assert.match(alert.message, /Phase 2 is blocked.*Complete Self Discovery first/);
  assert.match(source, /Object\.entries\(phaseGates\)\.map\(\(\[id, gate\]\) => \(\{ \.\.\.gate, id \}\)\)/);
  assert.doesNotMatch(source, /response_count/);
});

test('keeps pending alerts lower priority and safely dismissible', () => {
  const [alert] = buildAlerts([], [], 2, []);

  assert.equal(alert.id, 'pending_actions');
  assert.equal(alert.priority, 3);
  assert.equal(alert.dismissKey, 'pending_dismissed_2');
  assert.equal(alert.message, 'You have 2 pending platform actions waiting for your review.');
});

test('ordinary future prerequisite locks stay on the roadmap without a global crisis alert', () => {
  const phases = [
    { id: 'self_discovery', order: 1, name: 'Self Discovery', status: 'NOT_STARTED' },
    { id: 'idea_discovery', order: 2, status: 'BLOCKED', assessment_id: null, lock_reason: 'Complete Self Discovery first' },
  ];
  assert.equal(buildAlerts(phases, [], 0, []).length, 0);
  phases[1].assessment_id = 9;
  assert.equal(buildAlerts(phases, [], 0, [])[0].type, 'blocker');
  phases[1].assessment_id = null;
  phases[1].lock_reason = 'Gate could not be evaluated safely';
  assert.equal(buildAlerts(phases, [], 0, [])[0].type, 'blocker');
  assert.equal(buildAlerts(phases, [{ severity: 'HARD_STOP', id: 1 }], 0, [])[0].id, 'blocker_1');
});

test('announces asynchronously inserted blockers as alerts', () => {
  assert.match(source, /role=\{top\.type === 'blocker' \? 'alert' : 'status'\}/);
  assert.match(source, /px-4 py-2\.5 flex flex-wrap/);
});
