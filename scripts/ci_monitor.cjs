#!/usr/bin/env node
'use strict';

const { spawnSync } = require('node:child_process');

const CHECK_FIELDS = 'name,state,bucket,link,workflow';
const DEFAULTS = Object.freeze({
  timeoutSeconds: 1800,
  intervalSeconds: 15,
  commandTimeoutSeconds: 30,
});
const LIMITS = Object.freeze({
  timeoutSeconds: [30, 21600],
  intervalSeconds: [5, 300],
  commandTimeoutSeconds: [5, 120],
});
const MAX_CONSECUTIVE_ERRORS = 3;
const REQUIRED_CHECKS = Object.freeze([
  { workflow: 'CI', name: 'secret-scan' },
  { workflow: 'CI', name: 'backend' },
  { workflow: 'CI', name: 'frontend' },
  { workflow: 'CI', name: 'compose-config' },
  { workflow: 'CI', name: 'e2e-smoke' },
  { workflow: 'CI', name: 'Repository CI gate' },
  { workflow: 'Container images', name: 'Scan backend image' },
  { workflow: 'Container images', name: 'Scan frontend image' },
  { workflow: 'Dependency Licenses And SBOM', name: 'License policy and SBOM' },
  { workflow: 'MVP Infrastructure Checks', name: 'Backend import check' },
  { workflow: 'MVP Infrastructure Checks', name: 'Frontend build check' },
].map(identity => Object.freeze(identity)));

const HELP = `Usage:
  node scripts/ci_monitor.cjs --repo OWNER/REPO --pr NUMBER [options]

Safely poll the checks for one pull request until they pass, fail, or the
bounded monitoring window expires. This is the repository's supported CI
monitor; it always passes an explicit repository to GitHub CLI and waits for
every checked-in pull-request workflow/job identity to register.

Required:
  --repo OWNER/REPO             Explicit GitHub repository
  --pr NUMBER                   Positive pull-request number

Options:
  --timeout-seconds NUMBER      Overall limit, 30-21600 (default: 1800)
  --interval-seconds NUMBER     Poll interval, 5-300 (default: 15)
  --command-timeout-seconds N   Per-gh limit, 5-120 (default: 30)
  -h, --help                    Show this help without contacting GitHub

Exit codes:
  0  every required check passed; optional reported checks passed or skipped
  1  a check failed/cancelled, or a required check was skipped
  2  invalid input or repeated GitHub CLI/API failure
  3  no terminal result before the overall timeout
`;

class CliError extends Error {}

function parseBoundedInteger(flag, value, [minimum, maximum]) {
  if (!/^\d+$/.test(String(value || ''))) {
    throw new CliError(`${flag} must be an integer`);
  }
  const parsed = Number(value);
  if (!Number.isSafeInteger(parsed) || parsed < minimum || parsed > maximum) {
    throw new CliError(`${flag} must be between ${minimum} and ${maximum}`);
  }
  return parsed;
}

function validateRepository(value) {
  const repository = String(value || '');
  if (!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}\/[A-Za-z0-9_.-]{1,100}$/.test(repository)) {
    throw new CliError('--repo must use the explicit OWNER/REPO form');
  }
  const [, name] = repository.split('/');
  if (name === '.' || name === '..') {
    throw new CliError('--repo contains an invalid repository name');
  }
  return repository;
}

function parseArgs(argv) {
  if (argv.includes('--help') || argv.includes('-h')) {
    return { help: true };
  }

  const values = new Map();
  const supported = new Set([
    '--repo',
    '--pr',
    '--timeout-seconds',
    '--interval-seconds',
    '--command-timeout-seconds',
  ]);
  for (let index = 0; index < argv.length; index += 1) {
    const flag = argv[index];
    if (!supported.has(flag)) {
      throw new CliError(`unknown option: ${flag}`);
    }
    if (values.has(flag)) {
      throw new CliError(`duplicate option: ${flag}`);
    }
    const value = argv[index + 1];
    if (value === undefined || supported.has(value) || value === '--help' || value === '-h') {
      throw new CliError(`${flag} requires a value`);
    }
    values.set(flag, value);
    index += 1;
  }

  if (!values.has('--repo') || !values.has('--pr')) {
    throw new CliError('--repo and --pr are required');
  }

  return {
    help: false,
    repo: validateRepository(values.get('--repo')),
    pr: parseBoundedInteger('--pr', values.get('--pr'), [1, 1_000_000_000]),
    timeoutSeconds: parseBoundedInteger(
      '--timeout-seconds',
      values.get('--timeout-seconds') || DEFAULTS.timeoutSeconds,
      LIMITS.timeoutSeconds,
    ),
    intervalSeconds: parseBoundedInteger(
      '--interval-seconds',
      values.get('--interval-seconds') || DEFAULTS.intervalSeconds,
      LIMITS.intervalSeconds,
    ),
    commandTimeoutSeconds: parseBoundedInteger(
      '--command-timeout-seconds',
      values.get('--command-timeout-seconds') || DEFAULTS.commandTimeoutSeconds,
      LIMITS.commandTimeoutSeconds,
    ),
  };
}

function buildGhArgs(options) {
  return [
    'pr',
    'checks',
    String(options.pr),
    '--repo',
    options.repo,
    '--json',
    CHECK_FIELDS,
  ];
}

function fetchChecksWithGh(options, timeoutMs) {
  const result = spawnSync('gh', buildGhArgs(options), {
    encoding: 'utf8',
    shell: false,
    timeout: Math.max(1, Math.floor(timeoutMs)),
    windowsHide: true,
  });

  if (result.error) {
    const reason = result.error.code === 'ETIMEDOUT' ? 'timed out' : 'could not start';
    throw new Error(`GitHub CLI ${reason}`);
  }

  let checks;
  try {
    checks = JSON.parse(result.stdout || '');
  } catch {
    throw new Error(`GitHub CLI returned no usable check data (exit ${result.status ?? 'unknown'})`);
  }
  if (!Array.isArray(checks)) {
    throw new Error('GitHub CLI returned a non-array check payload');
  }
  return checks;
}

function summarizeChecks(checks) {
  const summary = {
    total: checks.length,
    passed: 0,
    pending: 0,
    failed: 0,
    unknown: 0,
    failures: [],
  };
  for (const check of checks) {
    const bucket = String(check && check.bucket || '').toLowerCase();
    if (bucket === 'pass' || bucket === 'skipping') {
      summary.passed += 1;
    } else if (bucket === 'pending') {
      summary.pending += 1;
    } else if (
      bucket === 'fail'
      || bucket === 'cancel'
      || bucket === 'cancelled'
      || bucket === 'canceled'
    ) {
      summary.failed += 1;
      summary.failures.push(String(check && check.name || 'unnamed check'));
    } else {
      summary.unknown += 1;
    }
  }
  return summary;
}

function checkIdentity(check) {
  return `${String(check && check.workflow || '')}\u0000${String(check && check.name || '')}`;
}

function missingRequiredChecks(checks) {
  const reported = new Set(checks.map(checkIdentity));
  return REQUIRED_CHECKS.filter(identity => (
    !reported.has(checkIdentity(identity))
  ));
}

function skippedRequiredChecks(checks) {
  const required = new Set(REQUIRED_CHECKS.map(checkIdentity));
  return checks.filter(check => (
    required.has(checkIdentity(check))
    && String(check && check.bucket || '').toLowerCase() === 'skipping'
  ));
}

function sleep(milliseconds) {
  return new Promise(resolve => setTimeout(resolve, milliseconds));
}

async function monitorPullRequest(options, dependencies = {}) {
  const now = dependencies.now || Date.now;
  const pause = dependencies.sleep || sleep;
  const fetchChecks = dependencies.fetchChecks || fetchChecksWithGh;
  const log = dependencies.log || (message => process.stdout.write(`${message}\n`));
  const startedAt = now();
  const deadline = startedAt + options.timeoutSeconds * 1000;
  let consecutiveErrors = 0;

  while (now() < deadline) {
    const remainingMs = deadline - now();
    const commandTimeoutMs = Math.min(
      options.commandTimeoutSeconds * 1000,
      remainingMs,
    );
    let checks;
    try {
      checks = await fetchChecks(options, commandTimeoutMs);
      consecutiveErrors = 0;
    } catch (error) {
      consecutiveErrors += 1;
      log(`[ci-monitor] check query failed (${consecutiveErrors}/${MAX_CONSECUTIVE_ERRORS}): ${error.message}`);
      if (consecutiveErrors >= MAX_CONSECUTIVE_ERRORS) {
        return { exitCode: 2, reason: 'query-failure' };
      }
      await pause(Math.min(options.intervalSeconds * 1000, Math.max(0, deadline - now())));
      continue;
    }

    const summary = summarizeChecks(checks);
    const missing = missingRequiredChecks(checks);
    const skippedRequired = skippedRequiredChecks(checks);
    log(
      `[ci-monitor] PR #${options.pr}: total=${summary.total} pass=${summary.passed} `
      + `pending=${summary.pending} fail=${summary.failed} unknown=${summary.unknown}`,
    );
    if (summary.failed > 0) {
      log(`[ci-monitor] failing checks: ${summary.failures.slice(0, 20).join(', ')}`);
      return { exitCode: 1, reason: 'checks-failed', summary };
    }
    if (skippedRequired.length > 0) {
      log(
        `[ci-monitor] required checks were skipped: ${skippedRequired.map(
          check => `${check.workflow}/${check.name}`,
        ).join(', ')}`,
      );
      return { exitCode: 1, reason: 'required-checks-skipped', summary };
    }
    if (missing.length > 0) {
      log(
        `[ci-monitor] waiting for required checks: ${missing.map(
          identity => `${identity.workflow}/${identity.name}`,
        ).join(', ')}`,
      );
    }
    if (
      summary.total > 0
      && summary.pending === 0
      && summary.unknown === 0
      && missing.length === 0
    ) {
      return { exitCode: 0, reason: 'checks-passed', summary };
    }

    await pause(Math.min(options.intervalSeconds * 1000, Math.max(0, deadline - now())));
  }

  log(`[ci-monitor] timed out after ${options.timeoutSeconds} seconds without a terminal result`);
  return { exitCode: 3, reason: 'timeout' };
}

async function main(argv = process.argv.slice(2)) {
  let options;
  try {
    options = parseArgs(argv);
  } catch (error) {
    process.stderr.write(`ci_monitor: ${error.message}\nRun with --help for usage.\n`);
    return 2;
  }
  if (options.help) {
    process.stdout.write(HELP);
    return 0;
  }

  const result = await monitorPullRequest(options);
  return result.exitCode;
}

if (require.main === module) {
  main().then(
    exitCode => { process.exitCode = exitCode; },
    error => {
      process.stderr.write(`ci_monitor: unexpected ${error.name || 'Error'}\n`);
      process.exitCode = 2;
    },
  );
}

module.exports = {
  CHECK_FIELDS,
  CliError,
  REQUIRED_CHECKS,
  buildGhArgs,
  fetchChecksWithGh,
  main,
  missingRequiredChecks,
  monitorPullRequest,
  parseArgs,
  skippedRequiredChecks,
  summarizeChecks,
};
