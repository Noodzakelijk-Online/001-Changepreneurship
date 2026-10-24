# Owned insights HTTP transport prerequisite

Date: 2026-10-23. Internal, unactivated transport. This does not make the legacy
route a registered executor, establish a final disclosure fence, or authorize
deployment/promotion.

## Implemented lifetime and transport

`InsightsHTTPRunner` shares the existing private prewarmed process lifetime with
`InsightsPreparationRunner`: OS parent/Windows Job guard before private startup
configuration, explicit bounded prewarm outside admission, one-shot ownership,
reader/writer/watchdog, half-second cleanup reserve, confirmed process exit,
thread/pipe/Job cleanup and sticky uncertainty. Admission never spawns or reuses
an owner. No pool, listener, public interception, retry or SDK fallback is added.
Preparation retains its existing public interface and fixed operation.

The fixed child executes the actual HTTP factory, shared policy, limiter and
decorated insights route once. The private request grammar accepts only
GET/POST/OPTIONS on the fixed insights path. It copies a bounded exact header
allowlist, preserves Cookie/Bearer source, Origin/Referer, idempotency key and
binary body, and requires a syntactically valid already-normalized trusted peer
IP. Client Content-Length, transfer framing, proxy headers, arbitrary WSGI
environ, URL/path and worker commands cannot be supplied. Body256KiB,
headers32KiB/64 pairs and private frame2MiB limits are enforced. Response headers
remain ordered pairs (including legitimate repeats); DEL/CR/LF, hop-by-hop
headers, duplicate/mismatched Content-Length and noncanonical body encoding fail
closed. Forwarded-proxy trust must be handled by the future outer dispatcher.

Inside a retained Flask request **and app** context, full dispatch includes
before/view/after hooks. A bounded nonstreaming response is offered with a fresh
nonce. Parent acceptance echoes that nonce within the same absolute budget.
Only after response.close callbacks and both context teardowns succeed does the
child emit context-closed. The parent discards the response unless completion,
normal process exit, all owned-resource cleanup and the absolute budget remain
confirmed. Early expiry never executes a view; wrong/extra/expired ACK or failing
close/teardown never confirms completion. There is no public cancellation,
refund, erasure or retry receipt in this private immutable outcome.

This ordering is **not** proof of a healthy PostgreSQL transaction or a final
claim-bound privacy fence. Non-preflight2xx/3xx is denied in child and parent;
preflight success is restricted to200/204 with an empty body. A fixed trusted
startup marker also blocks the actual route after stored authentication,
consent and body validation but **before** legacy preparation, reconciliation,
credit, cache or provider work. Rejecting a response only after dispatch would
be too late to prevent those side effects. There is no input/config/helper-mode
switch around this marker. Its honest503 is specifically pre-work unavailable,
not a fabricated pending-provider result. Main's unmarked legacy path is not
activated or replaced by this increment.

Positive-consent preview/approved/refresh controls use a fixed private test
wrapper with constructor/context/credit traps, a signed synthetic payload and
zero ledger/execution assertions. They prove that the pending transport cannot
enter legacy work; they do **not** prove real signed preview-to-approval or
successful metered execution. Public integration must replace the marker with
genuine registered claim and final-disclosure assurance, not remove it to obtain
a passing success response.

## Retained failures and repairs

The first protocol snapshot produced4 failures/26 passes: wrong/extra/expired
acceptance omitted response.close, and the HTTP outcome subclass exposed the
base constructor's self.__slots__ assumption. Finally-close and stable field
storage repair those errors; assertions were not removed.

The first broader snapshot passed35 protocol cases and12/13 owned HTTP cases.
Only the SQL observer failed to see the required real lock boundary. Its
transaction cached pg_stat_activity before the worker appeared. Refreshing only
the observer snapshot via pg_stat_clear_snapshot preserves the separate held
table lock, unchanged two-second owner budget and all exit/cleanup assertions.
The isolated observer follow-up passed, recording1.522836 seconds. This corrects
measurement, not a proven production SQL-wait defect or an increased timeout.

An earlier frozen six-node selection passed222 tests, but the separately rerun
Linux preparation protocol suite then found one error in the existing deliberate
slow-constructor test. Looking up fields through the class symbol failed when
that test replaced the constructor. A stable private field tuple supports both
subclasses and that unchanged timing test. The twelve Windows protocol controls
then passed in3.415s. The pre-repair222 run is not final-source evidence; its
separate Linux failure is retained rather than hidden behind the broad pass.

## Final frozen-source regression selection

The corrected final source passes **222 focused checks**, with no failures,
errors or skips:

| Selection | Passed | Seconds |
| --- | ---: | ---: |
| Fixed grammar / full Flask exchange / ACK and cleanup controls | 35 | 0.131 |
| Actual owned HTTP / PostgreSQL / Redis / observed stalls | 13 | 48.008 |
| Existing actual PostgreSQL preparation | 10 | 41.006 |
| Existing shared HTTP policy and fresh factory | 40 | 9.346 |
| Existing actual PostgreSQL/Redis factory quotas and auth | 4 | 34.876 |
| Existing main provider-failure / billing / publication routes | 120 | 39.602 |

The unchanged preparation protocol diagnostic separately passes **12 controls
on native Windows** in3.415s and **12 on Linux** in3.729s, both exit0. The Linux
fixture exits0/OOMfalse with graceful PG shutdown. These are repeated platform
executions, not24 unique test definitions or full Windows HTTP/PG acceptance.
All eight changed Python blobs match both final frozen archives and parse;
Git whitespace and redacted incremental Gitleaks checks pass separately.

The final owned SQL, Redis-wire and post-acceptance teardown stalls record
1.517638,1.516528 and1.517164 seconds respectively against the unchanged
two-second total budget with0.5-second cleanup reserve and0.5-second observation
tolerance. Each actual child exits and pipes/owned threads are cleaned before
the unconfirmed response is returned. No held SQL lock is released to make the
timeout pass. Existing datetime/xunit2 property warnings remain. Existing
main/provider tests retain their SQLite/doubles scope; real PG/Redis evidence is
identified separately, not attributed to all222 cases.

All nodes run serially in one existing immutable non-root, read-only,
network-disabled512MiB/one-CPU/96-PID fixture using Python3.15.1, PG18.6, Redis8.10.2
and exact cached dependencies. No host port, paid provider or retained data is
used. The fixture exits0/OOMfalse and PG stops gracefully. Existing716800-KiB
RAM, per-node120-second, startup10-second and operation/cleanup limits remain
unchanged. Schema create_all+stamp is not historical migration proof.

Raw archive/log/JUnit evidence remains outside Git in the clearly marked
deadline-probe folder. SHA-256 identifiers:

```text
initial protocol RED archive: 41FC3C576963DB295132F861744B065A6E48B784CFC4419C8AFCDCE799733EE6
initial protocol RED log: 038CC3F32D29BA57531669E56CED63ED3B67F51100701D08B374D816BEC8C9B4
first broad archive: A0DC6574BDE8E84B27F1E64ECC3A8784BCADDFAC8283439FFDE6B96BBA209704
first broad log: DB470C90B5F1A644BC109F18CEDA596318823C60D9A2A886F5880C566A322978
SQL observer follow-up archive: 62B8DF376C19D144C419430A4986AF9A5B7C8D8757611209CE3E4AB5881EBC45
SQL observer follow-up log: B6788E22F29DB68082C6323B9131DB312510D6810A22D551CCD6BEA6AF2762B5
earlier 222 archive: 799128CC035F144249FACD56FE7BAA8B91496273E2E0908988E6E047865FE694
earlier 222 log: F93F98CFB9A787D9A4B4F21B0D09434414B92495562DED9191DDB32C0579CE28
earlier failing Linux protocol archive: DDD5AACF8DE4799A41A39E63038AC5F3B375E0AE448D85CE520F7C5C548E2F4D
earlier failing Linux protocol log: 0B3BF3CEF205B55E83B9746ADFD64B1565CE820BC1DF2CC5F5D35D201D2F3763
final 222 archive: BDB6FED6507C41F0A9DCFBEE8A72E338AE05833BE797B8BF9B5C4A0119D1A7DF
final 222 log: 45CBEEAD3767E12A990C5C3985FC42990C54F9F6FE6D86247668FDE45BC4D6FF
final Linux 12 protocol archive: B55836DF0820B6A874ABE278A419A068316277D60131F31BAA01E15747B3B74E
final Linux 12 protocol log: 0FB3670248BD35D5818C7A73948DEC244E60039C0865D2244202E13439B87A49
Windows 12 protocol log: C725900ED713B959FB2FDA3E63EFBA14D41452E5693E7DF995AF3AE795A1F1ED
unchanged protocol diagnostic: 88D97810A5827D5477D31C3E99717812F0563E23C32758C4B2663E595C1F2667
PG driver: F8F3DF71AE26028B8D9F6C8BE887C9EF7A110A6C88D412401AC1C7111C4264E0
launcher: 37D25C3C24E13BCDB17C03A1AD81407FE221AFADB94BB1109235F5EA438A8D75
```

## Precise proof scope and remaining work

Synthetic exchange tests prove hook/close/context order, raw transport, bounds
and negative ACK behavior. Actual PostgreSQL/Redis owned-worker tests separately
prove401/403/preflight responses, exact-once quota consumption, and observed
session/limiter SQL, Redis-wire and post-acceptance app-teardown stalls under one
owner. No provider work is sent by those tests. A request context alone is not
substituted for a live final privacy/claim assurance. OS scheduling, Python frame
parsing/copying and cold Popen interruption retain the previously documented
platform limitations; these measurements are not universal hard-real-time proof.

Missing/wrong/late ACK and serialization checks are synthetic exchange controls;
not every native malformed/unsolicited frame, parent death, socket resolver,
response write or cleanup race is covered by the new HTTP selection. Existing
preparation Linux/Windows protocol controls have their own narrower scope.
Body reading before ownership, actual outer WSGI interception, post-fork pool
lifecycle/backpressure, exact preview/approval configuration, registered claims
through all financial/publication paths, live transaction/claim/response-bound
final privacy assurance and backend-loss before ACK remain required. Verify
legacy method parity (including HEAD) separately before intercepting requests;
the new fixed grammar is not evidence that all legacy methods are safe.

Pending API/NL+EN UI, correct erasure completion, full final-candidate matrices,
supported migrations/retained-backup recovery, SBOM/license/CVE, provider/payment,
business plan/site alignment and independent operator acceptance remain open.
The44-component/13-foundation and recovered-instruction scope remains in force.
No main/inspection promotion, deployment, paid provider, production/retained-data
mutation, global/daemon update, permission change or heartbeat activation. The
daily version heartbeat remains **PAUSED**.

The codebase-design skill guided one shared process-lifetime module for two real
callers, rather than copying cleanup machinery. The diagnosis skill guided the
SQL observation feedback loop. Independent read-only review found the premature
post-dispatch success gate and remaining framing/expiry issues; it is not an
additional executed test suite.

Primary sources: the exact pinned Flask3.1.3
[dispatch implementation](https://raw.githubusercontent.com/pallets/flask/3.1.3/src/flask/app.py)
and [context lifecycle](https://raw.githubusercontent.com/pallets/flask/3.1.3/src/flask/ctx.py),
plus PostgreSQL18's [statistics snapshot behavior](https://www.postgresql.org/docs/18/monitoring-stats.html).
Context7's current-main Flask snippet has a newer full_dispatch_request(ctx)
signature; the implementation uses the exact installed3.1.3 no-argument form.
Portable PowerShell7.6.8, Git for Windows2.56.0.windows.3, GitHub CLI2.103.0,
Gitleaks8.30.1 and uv0.13.5 were reconfirmed against official stable release
endpoints. No new dependency/image or global tool was installed this increment.
