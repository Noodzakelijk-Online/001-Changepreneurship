'use strict';

const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const monitor = require('./ci_monitor.cjs');

const validOptions = Object.freeze({
  repo: 'changepreneurship/platform',
  pr: 12,
  timeoutSeconds: 30,
  intervalSeconds: 5,
  commandTimeoutSeconds: 5,
});

const passingRequiredChecks = () => monitor.REQUIRED_CHECKS.map(identity => ({
  ...identity,
  bucket: 'pass',
}));

test('--help succeeds without invoking GitHub CLI', () => {
  const script = path.join(__dirname, 'ci_monitor.cjs');
  const result = spawnSync(process.execPath, [script, '--help'], {
    encoding: 'utf8',
    timeout: 5000,
    windowsHide: true,
  });

  assert.equal(result.status, 0, result.stderr);
  assert.match(result.stdout, /--repo OWNER\/REPO/);
  assert.match(result.stdout, /--timeout-seconds/);
});

test('arguments require explicit repository, PR, and bounded timing values', () => {
  assert.throws(() => monitor.parseArgs(['--pr', '12']), /--repo and --pr are required/);
  assert.throws(
    () => monitor.parseArgs(['--repo', 'invalid', '--pr', '12']),
    /OWNER\/REPO/,
  );
  for (const [flag, value, expected] of [
    ['--timeout-seconds', '29', /between 30 and 21600/],
    ['--timeout-seconds', '21601', /between 30 and 21600/],
    ['--interval-seconds', '4', /between 5 and 300/],
    ['--interval-seconds', '301', /between 5 and 300/],
    ['--command-timeout-seconds', '4', /between 5 and 120/],
    ['--command-timeout-seconds', '121', /between 5 and 120/],
  ]) {
    assert.throws(
      () => monitor.parseArgs([
        '--repo', 'owner/repo', '--pr', '12', flag, value,
      ]),
      expected,
    );
  }

  const parsed = monitor.parseArgs(['--repo', 'owner/repo', '--pr', '12']);
  assert.equal(parsed.timeoutSeconds, 1800);
  assert.equal(parsed.intervalSeconds, 15);
  assert.equal(parsed.commandTimeoutSeconds, 30);
});

test('GitHub CLI arguments always include an explicit repository and JSON fields', () => {
  assert.deepEqual(monitor.buildGhArgs(validOptions), [
    'pr',
    'checks',
    '12',
    '--repo',
    'changepreneurship/platform',
    '--json',
    monitor.CHECK_FIELDS,
  ]);
});

test('required check identities cover every pull-request-eligible workflow job', () => {
  const workflowRoot = path.join(__dirname, '..', '.github', 'workflows');
  const discovered = [];
  for (const filename of fs.readdirSync(workflowRoot).filter(name => /\.ya?ml$/.test(name))) {
    const source = fs.readFileSync(path.join(workflowRoot, filename), 'utf8');
    if (!/^  pull_request:/m.test(source)) {
      continue;
    }
    const workflowName = source.match(/^name:\s*(.+?)\s*$/m)?.[1];
    assert.ok(workflowName, `${filename} must declare a workflow name`);
    const jobs = source.split(/^jobs:\s*$/m)[1];
    assert.ok(jobs, `${filename} must declare jobs`);
    const jobMatches = [...jobs.matchAll(
      /^  ([A-Za-z0-9_-]+):\s*$([\s\S]*?)(?=^  [A-Za-z0-9_-]+:\s*$|(?![\s\S]))/gm,
    )];
    for (const match of jobMatches) {
      const condition = match[2].match(/^    if:\s*(.+?)\s*$/m)?.[1] || '';
      if (/\bevent_name\s*==\s*['"]push['"]/.test(condition)) {
        continue;
      }
      const explicitName = match[2].match(/^    name:\s*(.+?)\s*$/m)?.[1];
      discovered.push({
        workflow: workflowName,
        name: explicitName || match[1],
      });
    }
  }

  const sortIdentities = identities => [...identities].sort((left, right) => (
    `${left.workflow}/${left.name}`.localeCompare(`${right.workflow}/${right.name}`)
  ));
  assert.deepEqual(
    sortIdentities(monitor.REQUIRED_CHECKS),
    sortIdentities(discovered),
  );
});

test('check summaries classify failures, cancellation variants, and unknown buckets', () => {
  assert.deepEqual(
    monitor.summarizeChecks([
      { name: 'unit', bucket: 'pass' },
      { name: 'optional', bucket: 'skipping' },
      { name: 'build', bucket: 'pending' },
      { name: 'security', bucket: 'fail' },
      { name: 'cancelled-build', bucket: 'cancelled' },
      { name: 'future', bucket: 'unexpected' },
    ]),
    {
      total: 6,
      passed: 2,
      pending: 1,
      failed: 2,
      unknown: 1,
      failures: ['security', 'cancelled-build'],
    },
  );
});

test('monitor polls pending checks and returns only after a passing terminal state', async () => {
  let clock = 0;
  const responses = [
    passingRequiredChecks().map(check => (
      check.workflow === 'CI' && check.name === 'backend'
        ? { ...check, bucket: 'pending' }
        : check
    )),
    passingRequiredChecks(),
  ];
  const result = await monitor.monitorPullRequest(validOptions, {
    now: () => clock,
    sleep: async milliseconds => { clock += milliseconds; },
    fetchChecks: async () => responses.shift(),
    log: () => {},
  });

  assert.equal(result.exitCode, 0);
  assert.equal(result.reason, 'checks-passed');
  assert.equal(clock, 5000);
});

test('monitor does not pass before every required workflow job registers', async () => {
  let clock = 0;
  const responses = [
    [{ workflow: 'CI', name: 'secret-scan', bucket: 'pass' }],
    passingRequiredChecks(),
  ];
  const result = await monitor.monitorPullRequest(validOptions, {
    now: () => clock,
    sleep: async milliseconds => { clock += milliseconds; },
    fetchChecks: async () => responses.shift(),
    log: () => {},
  });

  assert.equal(result.exitCode, 0);
  assert.equal(result.reason, 'checks-passed');
  assert.equal(clock, 5000);
});

test('monitor returns failure immediately when any check fails', async () => {
  const result = await monitor.monitorPullRequest(validOptions, {
    now: () => 0,
    sleep: async () => { throw new Error('must not sleep after failure'); },
    fetchChecks: async () => [{ name: 'security', bucket: 'fail' }],
    log: () => {},
  });

  assert.equal(result.exitCode, 1);
  assert.equal(result.reason, 'checks-failed');
});

test('monitor fails when a required check is skipped', async () => {
  const checks = passingRequiredChecks().map(check => (
    check.workflow === 'Dependency Licenses And SBOM'
      ? { ...check, bucket: 'skipping' }
      : check
  ));
  const result = await monitor.monitorPullRequest(validOptions, {
    now: () => 0,
    sleep: async () => { throw new Error('must not sleep after required skip'); },
    fetchChecks: async () => checks,
    log: () => {},
  });

  assert.equal(result.exitCode, 1);
  assert.equal(result.reason, 'required-checks-skipped');
});

test('monitor times out when no checks ever appear', async () => {
  let clock = 0;
  const result = await monitor.monitorPullRequest(validOptions, {
    now: () => clock,
    sleep: async milliseconds => { clock += milliseconds; },
    fetchChecks: async () => [],
    log: () => {},
  });

  assert.equal(result.exitCode, 3);
  assert.equal(result.reason, 'timeout');
  assert.equal(clock, 30000);
});

test('monitor keeps unknown check buckets nonterminal until timeout', async () => {
  let clock = 0;
  const result = await monitor.monitorPullRequest(validOptions, {
    now: () => clock,
    sleep: async milliseconds => { clock += milliseconds; },
    fetchChecks: async () => [{ name: 'future', bucket: 'new-bucket' }],
    log: () => {},
  });

  assert.equal(result.exitCode, 3);
  assert.equal(result.reason, 'timeout');
  assert.equal(clock, 30000);
});

test('monitor stops after three consecutive query errors', async () => {
  let clock = 0;
  let attempts = 0;
  const result = await monitor.monitorPullRequest(validOptions, {
    now: () => clock,
    sleep: async milliseconds => { clock += milliseconds; },
    fetchChecks: async () => {
      attempts += 1;
      throw new Error('simulated API outage');
    },
    log: () => {},
  });

  assert.equal(result.exitCode, 2);
  assert.equal(result.reason, 'query-failure');
  assert.equal(attempts, 3);
});
