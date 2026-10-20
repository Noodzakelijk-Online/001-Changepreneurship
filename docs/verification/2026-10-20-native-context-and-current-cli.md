# Native context checks and current CLI tools — 2026-10-20

Status: **focused native evidence, not a replacement for the red Linux gate**.
Tested repository head: `eabef729017a20736c987a0022a8a499111d51f1`.
Tracked and untracked source status was clean before and after the checks.
Robert's light-only restriction remains in force: no container/image/build,
full source export, broad rerun, database or live SMTP/provider operation ran.

## Five original context cases

The five failed deployment/context cases from the 98104d2 broad run passed
unchanged in the actual Windows checkout: **5 passed, 33 deselected**, in
**10.08 seconds**, zero failures/errors/skips. This includes real Compose
resolution, the reminder application's production-environment import, tracked
`.gitleaksignore`, ignored local override and first-value CI configuration.
No Git or Docker executable was faked, and the original 30/60-second subprocess
limits were unchanged. The only intervening edits to that test module were
the separate nginx/ClamAV pin assertions, not these five test bodies.

This result used the existing host Git 2.53.0.windows.2 and Compose 5.3.1.
It does not fix or pass the earlier UID1000 Linux environment: that archive
had no `.git`, and its Docker child environment could not use Compose while
reporting inaccessible `/root/.docker/config.json`.

## Current isolated CLI tools

Official GitHub latest-release metadata was refreshed. Stable, non-prerelease
releases were **Git for Windows 2.56.0.windows.2** (published October5) and
**Compose 5.6.0** (published October2). Their Windows artifacts were downloaded
to a fresh task-owned tools directory outside Git and checked before execution.
MinGit archive paths were checked before extraction. Nothing was copied into
Program Files, the user Docker configuration, registry or persistent PATH.

| Official artifact | SHA256 |
| --- | --- |
| `MinGit-2.56.0.2-64-bit.zip` | `da35e72aa21c005a5a0d298cfbae110bc1609a815730ea0dde84b01a1b3cd3be` |
| `docker-compose-windows-x86_64.exe` | `8aeaa0055e660e12cf07cd70680dc8333957fe6718528b91ec3da084eab62483` |
| Compose `checksums.txt` | `40d09e5c4e2f2e24f99c0520cbd29c02d816b58800b4e11070318cffe03c6fbd` |

Both executable payloads matched the release asset digests; Compose also
matched the publisher checksum list. This verifies consistency with official
HTTPS metadata, not an independent source/security audit or signed attestation.
The initial checksum-list parser rejected its standard GNU `*filename` marker;
the exact published hash and binary marker were then matched. No mismatch in
the actual binary digest was accepted or bypassed.

The child verification process prepended only the isolated MinGit directory
to PATH and used a new Docker config containing only the Compose plugin.
No host registry credentials/configuration were copied. Docker was pointed
at the deliberately unreachable `tcp://127.0.0.1:1`, with context/TLS overrides
removed for that process. Version commands confirmed both exact new versions.

With those tools, **54 passed, 33 deselected**, zero failures/errors/skips,
in **24.69 seconds** (JUnit24.494): all49 snapshot-exporter cases plus the same
five deployment/context cases. Config resolution succeeded without a usable
Docker daemon. The exporter cases use tiny synthetic repositories; this is
not an export of the full project or a Linux/read-only-source proof.

The ordinary host Compose still reports5.3.1 outside that isolated process.
The tools remain available outside Git for subsequent explicit use; default
system tool selection has not changed and automatic updates were not enabled.

## SMTP diagnostic, without a provider connection

All four parameter cases of
`test_isolated_smtp_process_round_trips_bounded_delivery_result` passed in
**2.43 seconds**, using real spawned processes and the unchanged five-second
budget. The tiny target only sets a shared event and sends a bounded result;
it performs no SMTP/DNS/network delivery. The original failing parameter was
retained. No retry loop, production change or relaxed timeout was added.

This is a separate Windows/Python3.12 observation. It does not explain or
exonerate the original Python3.15/Linux timeout under the broad workload.
Application process management was not modified on the strength of a pass
that did not reproduce that failure.

## Native runtime and evidence limits

These small checks used Python3.12.14/pytest9.1.1 and an older native backend
environment: Flask3.1.3, SQLAlchemy2.0.41, psycopg3.3.6, redis5.0.8,
Stripe14.4.0, OpenAI1.58.1 and PyYAML6.0.3. **This is not the new locked
Python3.15 application environment.** The successful production import checks
startup/configuration behavior in that native environment, not compatibility
with all current candidate dependencies or deployed services.

| Retained report | SHA256 |
| --- | --- |
| First five-context JUnit | `d4a6d94de295769bbbf73446847aaa72e70a049303aeedbc6d7d2a9253723c6f` |
| First five-context log | `070f793a7e6cf57e0723e5f6e67dfef0922a85b8731d5302c734c4de84a9cde4` |
| Current-CLI54-case JUnit | `5e3e63154ec999d8b352a12f0c7f10a834d1eb3869c1ca01ec37e898586b11b8` |
| Current-CLI54-case log | `0e711777c0f2104e8b39eb3341639ef50e41402a38af1c8d298f34423d12537b` |
| SMTP four-case JUnit | `5479459c060833bac6d9966e88ff55fa064ee4092d4d72145b51352ed21b718c` |
| SMTP four-case log | `a1666dd35c632b61a765bff791f5145c9365355142a4a28537219e96c7aad452` |

The selections overlap; do not sum them into a unique application pass count.
Raw logs, tools and test fixtures stay outside Git. No customer data, provider
credentials, database or backup was removed, imported or published.

## Required next gate

The original frozen broad **6475/6** and PostgreSQL **144/2** verdicts remain
red. Before the next resource-appropriate Linux run, preflight the real Git
commit/index/ignore consumers and Compose resolution **as the actual test UID**,
with private accessible HOME/config/plugin paths and no host credentials/socket.
Use the genuine snapshot exporter rather than fake Git or skipped assertions.
Then reproduce the three timing-sensitive SMTP/PostgreSQL cases unchanged and
complete exact-candidate release coverage. Native context passes do not close
those gates. Main remains separate; the daily version heartbeat stays PAUSED.

Primary sources checked:
[Git release](https://github.com/git-for-windows/git/releases/tag/v2.56.0.windows.2),
[Compose release](https://github.com/docker/compose/releases/tag/v5.6.0),
[Docker config selection](https://docs.docker.com/reference/cli/docker/#configuration-files).
