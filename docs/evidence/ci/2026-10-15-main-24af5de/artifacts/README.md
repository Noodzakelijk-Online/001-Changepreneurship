# Archived CI artifact bundles

Source run: [GitHub Actions run 38773248973](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/38773248973), from `main` at `24af5de86ff3e92e07a2b961b24e7d34515ffb58` (2026-10-15).

These are exact CI artifact ZIPs preserved on the private `inspection` branch at Robert's request. They are historical CI evidence, not current-branch acceptance or production verification. The three XML reports are also stored individually in the parent directory.

| Archive | GitHub artifact ID | SHA-256 | Contents |
| --- | ---: | --- | --- |
| `postgres-verification.zip` | 11991479692 | `ec1b60a3c3d0051bbe7746a8fa2bd294a9da57f916e5408a01e852953ebe2abe` | 4 files: 3 XML reports and a CI backup/restore log; no database dump |
| `playwright-ci-report.zip` | 11992542495 | `ac57d16f38c91dcb80dd63b2b222ee33c1ce3efc571f1db5f125e65f99c57fa4` | 23 files: HTML report, synthetic E2E screenshots, and test results |

The browser screenshots identify themselves as non-production E2E output and use `.test` accounts. A pre-upload check found no common API-key, private-key, or credential patterns. The PostgreSQL log describes disposable CI data and explicitly does not claim verified retained-artifact or ownership/ACL checks.

This one-time archival inclusion of generated Playwright evidence is specifically user-directed; it does not change the repository's default handling of future generated reports.
