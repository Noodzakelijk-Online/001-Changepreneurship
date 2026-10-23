# Shared HTTP policy and fresh insights-app factory

Date: 2026-10-23. Main-app wiring and internal factory prerequisite, not native
HTTP executor activation, deployment or complete production acceptance.

## Implemented seam

`src.utils.api_policy.configure_api_policy` owns the actual Flask CORS,
security/error hooks and anonymous/audit/origin checks previously in `main.py`.
Main now installs that same implementation. Registration order is preserved:
CORS, security headers, error-envelope normalization; anonymous, audit and
origin checks; then the existing limiter. Flask's reverse after-request order
allows limiter Retry-After metadata to be normalized before security/CORS.
The canonical-origin and audit functions retain compatibility imports in main;
there is no second policy implementation or duplicated hook registration.

Origins are copied into a per-app tuple, preventing another factory's origin
list or mutation of the input list from changing that app's policy. Production
still requires explicit HTTPS origins and preserves Cookie/Bearer distinctions,
Origin/Referer checks, credentialed preflight, idempotency headers, HSTS and
stronger existing `no-referrer`. Reconfiguration requires recreating the app so
CORS and origin policy share a startup snapshot. The three existing security
tests now patch that app-owned origin configuration, not main's former global;
their rejection assertions are unchanged. This is not a claim of new canonical
URL-authority hardening beyond the previous production origin validation.

`create_insights_http_app` is the second actual caller. It shares model setup
with preparation, installs the shared policy and actual decorated AI blueprint,
then initializes the existing limiter once with explicit enabled Redis storage.
No memory URI, memory fallback, swallowed storage error or helper-mode toggle is
accepted. Trusted environment is fixed **before** the first route/limiter import;
main/limiter/route contamination is rejected before changing it. Failed startup
poisons that owner instead of reloading global decorators. One startup attempt
per process is enforced. Private configuration extends preparation's fixed nine
fields only with allowed origins and the stable invitation-lookup key; quote
secret/provider/model/prices remain explicit.

The factory imports neither main nor test helpers, queries no database, creates
no schema, runs no migration, calls no SDK and binds no HTTP listener. It must
be used only after the future owned worker's OS guard/private-config handshake,
post-fork and outside request admission. The factory does **not** itself prove
those lifetime properties or replace main's full production configuration gates.
The preparation factory retains its intentionally non-HTTP behavior; its shared
model/environment helpers do not turn it into an active public request path.

## Verification and retained failures

The first three-node selection passed 28 new real-Flask/fresh-subprocess policy
checks, five existing security-header controls and three existing per-user rate
limit checks (36 total). The latter use the established test store, not a real
Redis server or persistent counters across one-shot processes.

The broader first snapshot passed the new policy and existing main error/auth
contracts, but one preparation connect-stall control failed because its observer
did not reach the injected boundary. Its accept timeout started before worker
prewarm, so slow startup could exhaust observation before request admission.
A controlled extra case adds 5.25 seconds only before prewarm, reproducing the
same missing-boundary failure without changing production code or operation
budgets. The repaired test starts its observer after WARM readiness but before
the actual request, records startup separately, and safely handles failure before
the observer thread starts. Server timeout5, actual operation budget2 plus0.5
observation tolerance and all cleanup assertions remain unchanged. The controlled
RED and earlier failing broad run remain retained. The final frozen source passes
**270 focused checks**, no failures, errors or skips:

| Selection | Passed | Seconds |
| --- | ---: | ---: |
| Shared Flask policy / fresh-process factory configuration | 28 | 12.159 |
| Existing main security headers | 5 | 1.811 |
| Existing main per-user rate limits | 3 | 1.666 |
| Error/auth contract, including source checks | 220 | 3.777 |
| Actual preparation / PostgreSQL / injected and socket stalls | 10 | 42.277 |
| Existing audit privacy / compatibility | 4 | 0.460 |

The delayed case records 8.332631 seconds of pre-admission setup (including the
deliberate5.25-second sleep), then1.516298 seconds for the admitted request.
The other four auth/DNS/connect/Redis stall observations are1.524749,1.518690,
1.516561 and1.518693 seconds. This establishes the corrected harness sequence,
not a universal hard-real-time bound or the sole cause of every earlier failure.
It corrects a test setup race, not a proven new production connection defect.

All six nodes ran serially in the same disposable network-disabled, read-only,
non-root512-MiB/one-CPU/96-PID fixture. Python3.15.1, PostgreSQL18.6, Psycopg3.3.6
and cached exact dependencies are unchanged. Only three previously documented
unchanged dependency-input line endings are normalized. Per-node120-second,
RAM716800-KiB, startup10-second and operation/cleanup limits are unchanged.
The final container exited0, OOMfalse, PG gracefully stopped. Schema bootstrap
and stamp are not supported historical migration proof. SQLite/main test
fixtures, policy source checks and actual-PG preparation retain their distinct
scopes. Existing datetime and xunit2 property warnings remain.

All eight changed Python blobs match the final frozen archive and parse; Git
whitespace/incremental redacted secrets checks pass separately. Raw logs/JUnit/
snapshots remain outside Git in `cp-ai-deadline-probes-20261020-qa01`.
SHA-256 identifiers:

```text
backend-route-claims-http-policy-final-20261023-qa01-lf.tar (earlier failed snapshot)
0F18490C6A129E7961112296EF92C3B7CB99CB7D0B89DF9B90EE592322603DCF
pg-route-claims-http-policy-final-20261023-qa01.log
3441D9E9F285A58CBE555253DE1558A3D6922DC50BEE0BBDDFC9384C3268280B
backend-route-claims-http-policy-observer-red-20261023-qa01-lf.tar
F2C04FDDAFBC36EC863DE2BAEDDB3FADE6918ECDDF48F22B875FFA76D7C748C1
pg-route-claims-http-policy-observer-red-20261023-qa01.log
81DA0BCB8B1087270281C757FC507290EEFD41E1C9E2B21066F9C67BBC3EA48E
backend-route-claims-http-policy-verified-20261023-qa01-lf.tar
AF5DF9A86DAEDCE9E4273A8D3C9585FBB19D7CB1E33BF5BBC911FF8E1DE252F2
pg-route-claims-http-policy-verified-20261023-qa01.log
EE1461D95597C7D37E3EEE96108510644A9189F9855E64C12137CB2099530F57
pg-fixture3151/run_one_pg_test.py
7F5FF7EFF64608F279D675B7DF4D50CAED7059E7265D1B2EEF754233256B1CE7
```

Independent read-only review also found a legacy `main.audit_log` test caller;
the compatibility import keeps it on the shared implementation. Review is not
counted as additional executed tests. The codebase-design skill guided the small
shared interface/two real callers; the diagnosis skill is used for the subsequent
observer failure rather than declaring the broad run green.

Primary documentation used:

- Flask [request lifecycle](https://github.com/pallets/flask/blob/main/docs/lifecycle.rst)
  and [application factories](https://github.com/pallets/flask/blob/main/docs/patterns/appfactories.rst).
- Flask-Limiter [configuration and precedence](https://github.com/alisaifee/flask-limiter/blob/master/doc/source/configuration.rst)
  and [fail-closed storage behavior](https://github.com/alisaifee/flask-limiter/blob/master/flask_limiter/_extension.py).

## Precise remaining gates

The isolated factory checks select actual RedisStorage and prove pre-storage
401/403 policy behavior while rejecting any Engine.connect/Redis command. They
do **not** prove persistent quotas, actual Redis failure behavior or full valid
authenticated insights execution through the new factory. The policy-only tests
use a test view and token presence, not stored-session authentication acceptance.
Existing main route tests provide separately scoped authentication/rate evidence.

Actual pre-Flask owned interception, normalized peer/auth-source transport,
response-ready/acceptance acknowledgement under the final privacy fence,
post-fork pool lifecycle, complete phase budgets and exact registered execution
claims through all financial/publication paths still need implementation and
runtime proof. The current HTTP route remains on its existing executor.
Honest pending API/NL+EN UI, erasure completion, full release matrices,
migration/retained-backup restore, SBOM/license/CVE and operator/live integration
acceptance remain open. All 44 components/13 foundations and recovered business
plan/site/software requirements remain in force.

No main/inspection promotion, deployment, paid provider, production/retained-data
mutation, global/daemon update or paused-version-heartbeat change occurred.
Portable tool currency is separate from application dependency currency.
Portable PowerShell7.6.8, Git for Windows2.56.0.windows.3, GitHub CLI2.103.0,
Gitleaks8.30.1 and uv0.13.5 were rechecked against official stable release
endpoints. No new tools or dependencies were installed.
