# MAO target and lower-bound arithmetic — 2026-10-23

Status: a reproduced product reporting defect is repaired and scoped tests
pass. Issue #118 and the full 17-message / 44-component / 13-foundation scope
remain open; this does not complete MAO, venture attribution or release acceptance.

## Actual defect and minimal repair

The real `MeaningfulActionOutcomeMetricsService.calculate()` rounded the
observed rate to four decimal places before comparing it with the established
40% target. For 4,000 observed founders / 10,001 activated founders, it
incorrectly returned `LOWER_BOUND_MEETS_TARGET`. Another boundary, 1,601/4,003,
also falsely passed. Nearest rounding overstated the displayed lower bound:
4/6 became 0.6667 rather than a conservative 0.6666.

The existing 0.40 target, activation/cohort proxy, consent, suppression,
authorization and SMTP/VOS evidence policies remain unchanged. The service
now compares the exact count fraction against the decimal target using
`Fraction(str(MAO_TARGET_RATE))`, not a rounded display value or binary-float
fraction. Integer floor arithmetic displays at most four decimal places,
without rounding the lower bound upward. Exactly 2/5 still meets the target;
unknown outcomes still remain unknown rather than being called failures.
The [Python rational-number documentation](https://docs.python.org/3.15/library/fractions.html)
and Context7 were consulted for exact decimal-string construction.

## Actual report regression, RED then GREEN

The new five-case test calls the actual complete report calculation with
synthetic repository query results. Its query-I/O fakes do not prove SQL
filtering, persisted consent, delivery or production data; the actual service
cohort/action/receipt intersection and report arithmetic run unmodified.

The intended RED completes 5 cases: 3 failures, 2 passes, no errors/skips,
3.377s. Two failures reproduce false target success; the third reproduces the
overstated lower bound. After changing only service arithmetic, the identical
test/runner completes 5 passes, 3.583s, exit 0/no OOM/cap events, peak
143970304 bytes. Below, equal, above and repeating-fraction cases are covered.

The fixture verifies all eight native SQLAlchemy 2.1.6 modules and uses the
previously verified source/checked-bytecode layout on Python 3.15.1/pytest
9.1.1. It installs nothing. An initial fixture failed before collection because
isolated `-I` did not expose its configured optional observer; explicitly
adding the fixed trusted observer path repaired the harness. That failed
invocation remains retained and is not the intended product RED.

## Existing SQLite and authorization regressions

A serial follow-up runs the five new cases, the existing three MAO integration
cases and the actual platform-MAO authorization route test with the repository
app fixture. All **9 pass**, no failures/errors/skips, 5.032s; exit 0/no OOM,
zero cap events, peak 234942464 bytes. There are 117 existing UTC-naive datetime
deprecation warnings, not a warning-free result.

This exercises persisted synthetic SQLite consent/revocation and SMTP/outreach
rows, cohort suppression, exclusion of insufficient/wrong-venture evidence,
and the authenticated owner-allowlist boundary. It does not send email or
prove PostgreSQL, all venture-ID mappings, real delivery or production analytics.

Two earlier startup attempts remain failed, with no completed JUnit: the first
correctly rejects an undersized synthetic sandbox signing secret; the next
uses a valid test secret but exposes a separate existing in-memory SQLite boot
defect (`pool_size`/`max_overflow` passed to StaticPool). No app guard is weakened.
The final fixture bootstraps through a disposable `/tmp` SQLite file, then
the unchanged app fixture resets to an isolated in-memory database per test.
The in-memory direct-boot defect remains open, not declared repaired by this run.

All runs use the fixed cached diagnostic image, network isolation,
read-only/nonroot execution, dropped capabilities/no-new-privileges, one CPU,
64 pids, noexec temporary filesystems and a 90-second PID1 lifetime bound.
Numeric checks use 256 MiB/no extra swap; the app/SQLite checks use 512 MiB/no
extra swap. Only one fixture runs at a time; all bound input hashes match
before/after. Test helpers/mock provider settings are confined to this
non-production, synthetic, network-isolated fixture. No retained database or
production account configuration is read or modified.

## Retained evidence

Raw logs and JUnit remain outside Git. SHA-256 identities:

- Initial observer-path setup failure: `12ca5950a41f4b86e2f37ffec75951f39dfe24ae97991108e0d0faf38024d5d8`.
- Actual five-case RED log: `c5533f501c030b608c90e34067d3528b788d5e602d17efc61201bcfb72d09bd1`.
- Actual RED JUnit: `d6391bd39e54c2cf3e4d53fa5f65a78c78268191ad750c4f2a00bd5afe0fefe9`.
- Five-case GREEN log: `5fff6b5b30d03d1e9e39e5bd20a4f3c465ac22a7253793f2dff783476da7cccf`.
- Five-case GREEN JUnit: `48f5c7df202e78b435f409acd80a9d601cb8d4f580c38b3251003ab9222c131d`.
- First SQLite fixture startup rejection: `0ed75d70b32d8246d2d90171fba0088b749b3a3346885a59b42095a04220142d`.
- Direct-memory SQLite startup failure: `324cb2f72a591fba9d7628a6f3a37cd83622dbe251c03a78202b0cbf53b4e7bb`.
- Nine-case SQLite GREEN log: `6003e271ed5d1ef25a0141a8681815c59cdbdcf529ecdc65d4d71c6c8fef1a44`.
- SQLite GREEN JUnit: `d0250691fc6a6d38594e282f3d6a60f821e6a12f4af411f859c7e7b65aab969b`.

## Separate remaining work and preserved PR history

Source review identifies a separate venture-attribution concern: action
execution and outcome recording independently select the owner's latest
`VentureRecord`, while MVP action writers use legacy `Venture.id` in
`mvp_venture_id`. `mvp_policies.venture_record_id_for()` explicitly distinguishes
the ID domains. MAO currently compares the raw action ID against canonical
receipt IDs. Add owner-safe ID-domain regressions/shared resolution before
changing this path; do not rewrite historical rows or mix it into the numeric
repair. Source pointers: `user_action_service._run_live_executor`,
`routes/actions.py` outcome recording and this metric's `_action_targets_venture`.

Canonical builds/audits/SBOM/notices, complete regression/restore, Windows/
browser/provider/payment/operator and plan/workbook/resource-hub acceptance
remain open. The separate expanded-build request is pending; C: headroom is
still about 2 GiB. Main and inspection are not promoted; automation stays paused.

The prior PR description reached 63,664 UTF-8 bytes. Its exact LF-normalized,
trimmed body is preserved in the [description archive](archive/2026-10-23-pr136-before-mao-rounding.md),
with source head and SHA-256 `607d3a0f31efdc3ef483dd4715348b78dd4358871c786f27b8f1c3fdb318ac17`.
The PR can now use a concise current handoff linked to this versioned history;
no prior failure or qualification is discarded.
