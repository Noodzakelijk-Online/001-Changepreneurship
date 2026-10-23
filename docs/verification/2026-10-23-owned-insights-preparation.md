# Owned insights preparation: authentication and context prerequisite

Date: 2026-10-23. Internal, HTTP-unactivated prerequisite for the approved
execution-register/pending-status design. Not whole-request deadline acceptance.

## Reproduced gap and design choice

The actual session-token verifier can block on PostgreSQL before an insights
operation reaches its SDK deadline. A disposable real-PG test holds an exclusive
`user_session` table lock, observes the actual blocked backend through
`pg_blocking_pids`, and demonstrates that the legacy verifier is still pending
after its two-second operation budget plus the unchanged 0.5-second observation
tolerance. The RED is a real authorization wait, not a missing-module failure.
The test releases its lock and joins its owner during cleanup.

Fixed per-I/O timeouts cannot bound DNS, successive calls and local preparation.
An outer timed thread does not stop that work. This increment therefore owns the
actual preparation in a guarded process. Cold process creation has platform
interruption limits: explicit startup/prewarm occurs **before request admission**,
not inside `prepare`. There is no import-time pool or background HTTP activation.

## Implemented internal boundary

`InsightsPreparationRunner` prewarms one fixed sibling worker using isolated
Python, a minimal environment, bounded private pipes and strict protocol frames.
Actual Windows Job assignment / Linux parent-death guard precedes transmission
of private configuration. Fixed model/operation modules load before warm-ready.
One nonblocking admission accepts one token and one absolute monotonic deadline;
reuse, concurrency, protocol errors and missing acknowledgements do not spawn,
reconnect, replay or fall back to in-process business work.

The worker uses actual session authentication, fresh owner/AI-consent checks,
assessment collection, canonical prompt construction, erasure-fenced cache probe
and the shared framing-token pricing quote. Database/Redis work happens in that
owned worker, including injected DNS/connect stalls and a real loopback Redis
client reply stall. No provider generation, reservation, credit settlement,
financial marker or publication is introduced by this phase. Canonical-context
construction can persist its own snapshot: preparation is **not mutation-free**.

The minimal model app never imports `src.main`, starts routes, creates tables or
runs migrations. Its manual Flask request context does **not** execute request
hooks/middleware. Flask documents this distinction in its
[testing guide](https://github.com/pallets/flask/blob/main/docs/testing.rst).
Internal `RATELIMIT_ENABLED=false` is not a bypass for a public endpoint; this
phase does not establish rate-limit, CSRF, origin or HTTP authentication-chain
acceptance. The prepared scalar owner is private data, not transferable
authentication or continuing consent authority.

The parent reserves 0.5 seconds of the supplied budget for observed local exit
and owned-thread/pipe cleanup. Deadline, malformed result, missing ACK and
unconfirmed cleanup yield a payload-free `unconfirmed` observation, never an
automatic refund, retry or remote-cancellation claim. Typed immutable/slotted
outcomes reject implicit truth and default JSON serialization; explicit `.value`
returns a detached private copy. It is not a public report or financial receipt.
Startup failures retain their cleanup owner for explicit later reaping.

Protocol hardening rejects boolean version acknowledgements, extra frames,
invalid semantic results, nonfinite JSON and exponent-overflow numbers. Costs
must match bounded ASCII canonical rational syntax **before** `Fraction` runs;
short exponent strings cannot request gigantic integer allocation. Encoding
failures and values whose encoding crosses the deadline stay unconfirmed. A
failed Windows Job close stays unconfirmed even if a later close is a handleless
no-op. Resource reaping may be retried without replaying work or upgrading an
already returned uncertain observation.

## Verification

The final frozen-source selections passed **118 focused checks**, zero failures,
errors or skips: 106 Linux and 12 Windows. Linux ran these nodes serially:

| Selection | Passed | Seconds |
| --- | ---: | ---: |
| Actual preparation/authentication/context + PostgreSQL | 9 | 37.312 |
| Owned preparation protocol, stdlib subprocesses | 12 | 4.127 |
| Registered publication + PostgreSQL regression | 62 | 10.518 |
| Registered native SDK/PG controller regression | 13 | 28.584 |
| Genuine SDK/offline transport and route regression | 10 | 2.478 |

The four two-second-budget stall cases recorded request execution observations
of 1.520999, 1.518623, 1.518344 and 1.520939 seconds respectively for auth-lock,
injected DNS, injected connect and real Redis-client reply stalls. Startup is
measured separately/outside admission; these observations are not a universal
literal hard-real-time guarantee. Pytest retained those XML properties despite
its xunit2 compatibility warnings. Existing datetime deprecation warnings also
remain: this is not warning-clean or complete backend acceptance.

The immutable fixture used Python 3.15.1, PostgreSQL 18.6, Psycopg 3.3.6 and
Groq 1.7.0, with cached exact dependency inputs, no external network, read-only
non-root filesystem, 512 MiB, one CPU and 96 PIDs. The unchanged 120-second
per-node budget and 716800-KiB free-RAM admission threshold were retained.
Earlier preflights refused startup when RAM was insufficient; the final run
started after 1146984 KiB was available. It exited 0 without OOM and shut the
disposable PostgreSQL down gracefully. No other workload ran concurrently.

The exact final seven Python files passed **12 Windows protocol cases in
3.258 seconds** using Python 3.15.1 and actual owned subprocesses/Windows Jobs.
This is stdlib protocol/process evidence, not Windows Flask/PostgreSQL acceptance.
Earlier protocol RED snapshots retain five failures, then cost-parser/nonfinite
counterexamples; separate cleanup/Job-close REDs preceded their fixes. The cost
counterexample intercepts `Fraction` rather than allocating enormous integers.

The earlier functional source passed nine actual-PG/preparation cases in 33.12
seconds, including valid/missing/expired/revoked controls and three distinct
stall boundaries. It predates final protocol hardening/module-preload changes and
is **not final-revision proof**. The first actual auth-lock GREEN is likewise a
separate earlier snapshot. Injected DNS/connect functions are test-only; the
Redis socket stall uses the real client, not a real Redis server/Lua acceptance
test. No assertions, budgets or resource threshold were relaxed for these runs.

All seven changed Python blobs are byte-compared with **both** final frozen
archives, and parsed without importing/running application modules. Git
whitespace and incremental redacted Gitleaks checks pass separately. A read-only
specialist reviewed the bounded parsing, uncertainty and cleanup repairs; no
specialist workload is counted as tests. The original five-failure Windows RED,
cost/nonfinite RED and actual authorization-lock RED remain retained.
After an earlier 118-check pass, whitespace checking found one redundant blank
line at EOF. It was removed, and both selections were rerun against new uniquely
named `final-clean` snapshots. Only the latter results are counted above.

Raw reports, logs and frozen sources remain outside Git under
`cp-ai-deadline-probes-20261020-qa01`. SHA-256 identifiers:

```text
backend-route-claims-preparation-red-20261023-qa01-lf.tar
8B8D4F03D09994647A5943CA7C7D165AA2E53DDF745E2AF1016755EED9BE56CB
pg-route-claims-preparation-red-20261023-qa01.log
89EBBCAA23C9BD27F668473F8C54AB9B6BB3E653D5ADDD484779A3CD12061256
preparation-protocol-windows-refine-red-20261023-qa01.tar
04EE75EFD21049F6EA5F42903A482C8FA4957936A9C0D14353E845807BA18DB2
preparation-protocol-windows-refine-red-20261023-qa01.log
A42871ADACE23235CB03AF264D08AA428A229F39F4A3BB25BB4EF6CA29FE751A
preparation-protocol-windows-final-clean-20261023-qa01.tar
F7A04C3589396ECD1EB6B0E5959AE5639252EB6B17A1B237598DE9FBA84CF4DE
preparation-protocol-windows-final-clean-20261023-qa01.log
30248997660C8719E7B7E2D52A100680983CB35252F068E3A591FB68B7F0F3FB
backend-route-claims-preparation-final-clean-20261023-qa01-lf.tar
E0882B3186AF04D669C773E5813D4AC751A8C7F284386F944B3EE328FAA01AC2
pg-route-claims-preparation-final-clean-20261023-qa01.log
5D55061B2C06A985E6526EEB9C329AE1085DE42F9E304A0AC75021A160EECE2D
pg-fixture3151/run_one_pg_test.py
2178A6A1FA62FE5348F7DF3E850F17EC9237DEB3394261A4255063E01911C860
```

Only the previously documented three unchanged dependency-input line endings
were normalized for Linux. Portable PowerShell 7.6.8, Git for Windows
2.56.0.windows.3, GitHub CLI 2.103.0, Gitleaks 8.30.1 and uv 0.13.5 were rechecked
against official latest-stable release endpoints. No new tool/dependency install
or system/daemon update occurred. This is not whole-application dependency
currency; the paused automatic version check remains paused.

## Remaining activation and release gates

This phase is **not routed**. Public execution must still move *all* blocking
authentication, Flask-Limiter storage/key-function work, context, reserve, SDK,
settlement, claim-bound publication and final fresh disclosure under one owned
lifetime/absolute budget with phase/cleanup reserves. A Gunicorn post-fork
prewarm/pool lifecycle, bounded admission/backpressure, idle shutdown and safe
replacement policy are not implemented here. Prewarming before fork is unsafe.
Request upload/download additionally require ingress/server limits.

Thread startup, OS scheduling, native process termination and bounded parent
frame decoding/encoding retain platform interruption limits. The `.value` copy
is also outside `prepare`'s return boundary. These tests do not establish a
universal mathematical hard deadline or authorize doing later heavy business
work in the supervisor. Prepared context/cache/consent can become stale; fresh
durable admission and final disclosure/privacy fencing remain mandatory.

The honest pending API/NL+EN UI and erasure-completion journey remain open, as do
the complete backend/PG/frontend/browser, supported migrations, retained-data
restore, SBOM/CVE/license, business-plan, operator and live integration gates.
The full 44-component/13-foundation scope remains in force. No main/inspection
promotion, deployment, paid provider, production data, retained-data deletion,
global/daemon upgrade or paused-heartbeat change is made by this increment.
