# Verification Artifact Recovery and Retention

**Audit date:** 2026-10-18  
**Scope:** Recovery check after local Changepreneurship cleanup. This record is on `inspection`; it does not modify or certify `main`.

## Recovery result

The deleted local `outputs` and `work` folders are absent. No matching Changepreneurship item was found in the Windows Recycle Bin. Shadow-copy and File History checks could not be completed because Windows returned an administrator-permission error. Therefore, this audit does **not** establish that no system backup exists.

The local cleanup inventory recorded 14 SQLite/database artifacts among the deleted output files. Their individual contents were not preserved or reviewed before deletion. No database was recovered. They must not be recreated from guesses or committed: local databases, test data, and customer data are excluded by the repository's security policy.

## Recovered CI evidence

The GitHub Actions `CI` run [#38773248973](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/38773248973) completed successfully on **2026-10-15** for **`main` at `24af5de86ff3e92e07a2b961b24e7d34515ffb58`**. It is not a run of the current `inspection` tip and must not be used as exact-head evidence for inspection.

Two artifacts were still available and their downloaded ZIP SHA-256 values matched GitHub's artifact metadata:

| Artifact | GitHub artifact ID | ZIP size | SHA-256 | Expiry reported by GitHub |
| --- | ---: | ---: | --- | --- |
| `postgres-verification` | `11991479692` | 3,403 bytes | `ec1b60a3c3d0051bbe7746a8fa2bd294a9da57f916e5408a01e852953ebe2abe` | 2026-10-22 17:02:35 UTC |
| `playwright-ci-report` | `11992542495` | 4,094,626 bytes | `ac57d16f38c91dcb80dd63b2b222ee33c1ce3efc571f1db5f125e65f99c57fa4` | 2026-10-22 17:02:02 UTC |

The PostgreSQL archive contains JUnit XML for **3 migration-path tests, 1 retention test, and 67 runtime-boundary tests**, all with zero failures, errors, or skips, plus a backup/restore drill log. The drill log records a passed disposable live-logical-stream exercise and successful target cleanup (zero remaining target rows). It explicitly records `retained_artifact_verified: false` and `ownership_and_acl_verified: false`; this is **not** proof of a retained backup or a production restore.

The Playwright archive contains an HTML report and screenshots. Those generated UI artifacts were inspected by inventory only and were not added to Git. Downloaded ZIPs were SHA-256 checked and inspected in a temporary directory; no database was recovered from them.

## Existing durable evidence

The [final verification report](FINAL_VERIFICATION_REPORT.md), [acceptance-test record](ACCEPTANCE_TESTS.md), and [test-quality spot audit](TEST_QUALITY_SPOT_AUDIT_2026-10-15.md) already preserve substantial sanitized results and limitations. These are summaries, not substitutes for the raw run artifacts or exact-head CI.

## Retention boundary and next run

- Keep generated databases, build output, Playwright reports, and runtime logs out of Git, consistent with [SECURITY.md](SECURITY.md) and [`.gitignore`](../.gitignore).
- Preserve reproducible test/build commands and meaningful, sanitized results in tracked documentation; retain raw reports as CI artifacts where configured.
- CI artifacts above were scheduled to expire on 2026-10-22. Download them before expiry if raw-run evidence is still needed; do not claim they are permanently archived.
- Before future local cleanup, inventory and classify databases/reports first, record hashes and provenance, and confirm that unique evidence exists in Git history or a durable CI artifact. Do not delete ambiguous items under a blanket “generated data” classification.
- If Windows restore points or File History are to be checked, run the relevant read-only inspection with administrator access. Do not restore over existing files; recover to a separate review folder first.

## Conclusion

Useful verification evidence was partly recoverable from GitHub Actions and is now summarized here. The deleted local database contents and any local-only build/test detail not represented by tracked documentation or retained CI artifacts remain **unrecovered and unverified**. This audit does not claim complete restoration.


The three PostgreSQL JUnit XML reports have since been preserved, unchanged, under [`docs/evidence/ci/2026-10-15-main-24af5de/`](evidence/ci/2026-10-15-main-24af5de/README.md) on this branch. The HTML Playwright report and screenshots remain generated CI artifacts and are not checked into Git.
