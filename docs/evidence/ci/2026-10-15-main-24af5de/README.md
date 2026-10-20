# PostgreSQL CI evidence — 2026-10-15

Source: successful GitHub Actions [CI run #38773248973](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/38773248973), on `main` at `24af5de86ff3e92e07a2b961b24e7d34515ffb58`.

This run is **not** the current `inspection` head and is not exact-head verification for `inspection`. The source run uploaded GitHub artifact `postgres-verification` (artifact ID `11991479692`; ZIP SHA-256 `ec1b60a3c3d0051bbe7746a8fa2bd294a9da57f916e5408a01e852953ebe2abe`). Its retention expiry reported by GitHub was 2026-10-22 17:02:35 UTC.

The three original JUnit XML files are preserved here unchanged. Downloaded artifact integrity was checked against GitHub's reported ZIP digest. These XML files contain no captured `system-out` or `system-err` output.

| File | Tests | Failures / errors / skipped | File SHA-256 |
| --- | ---: | --- | --- |
| [migration-path.xml](migration-path.xml) | 3 | 0 / 0 / 0 | `ec925333b4e2dcbec910f883850bba28c6d29670c8dc4ebdd5cf669d29dd4a57` |
| [retention.xml](retention.xml) | 1 | 0 / 0 / 0 | `d1cf7a72005453f4a19e66da2041e6ffdd70b942ba237e1452700e695502497f` |
| [runtime-boundaries.xml](runtime-boundaries.xml) | 67 | 0 / 0 / 0 | `e3c44b9b32e0e4665b2f5eca4dd10806f01c93fbc4d10a2529e34394f0645bb3` |

The paired backup/restore drill log is intentionally not copied: logs are excluded from Git. Its sanitized outcome and limitations are summarized in [the recovery audit](../../../VERIFICATION_ARTIFACT_RECOVERY_2026-10-18.md). In particular, the drill did not verify a retained backup artifact or ownership/ACLs. No database file is included.
