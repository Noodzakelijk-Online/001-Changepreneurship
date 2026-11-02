# Real Redis HTTP quotas and selected credential source

Date: 2026-10-23. Inspection-only prerequisite and shared-policy repair, not
activation of the registered/native HTTP executor or production acceptance.

## Actual defect and repair

The read-only specialist review identified an existing mismatch between token
selection and origin enforcement. `get_session_token()` strips an empty Bearer
payload and then selects the session cookie. The old origin check instead
treated any nonempty Authorization header as non-cookie authentication. A valid
cookie plus `Authorization: Bearer ` could therefore avoid the missing-origin
cookie check. This is a backend policy inconsistency, not evidence that an
ordinary cross-site browser form can supply arbitrary Authorization headers.

The regression drives the actual decorated insights route in a fresh process,
with an actual PostgreSQL session and production HTTP policy. Its frozen RED
run fails because the empty-Bearer/cookie request does not receive the expected
`Forbidden` origin denial. This test also asserts that rejected origin requests
and automatic preflight consume no Redis quota; it does not merely compare the
403 status, which both origin and revoked-consent checks can return.

`auth.get_session_credential()` now selects both token and actual source;
`get_session_token()` delegates to it, and the shared origin hook uses that same
source. Existing header precedence and legacy raw-header token behavior remain
unchanged. Empty/whitespace Bearer fallback remains cookie authentication and
requires Origin/Referer. A nonempty invalid header still fails authentication
instead of falling back to a valid cookie. A valid Bearer remains authoritative
over an expired cookie. Main and the internal HTTP factory share the repair.

## Real storage and full Flask dispatch

Four new integration cases use actual PostgreSQL18.6 and Redis8.10.2. Separate
isolated interpreters construct the real factory and execute full Flask client
dispatch, not only a manually pushed request context. No UserSession query,
consent reader, limiter key function or route view is replaced. The worker
rejects any provider-preparation constructor attempt; all tested requests are
denied before provider work. Zero credit-ledger/execution rows are checked for
the synthetic owners. This is denial evidence, not successful AI generation.

- Five Bearer requests in one process, then five mixed allowed-Origin Cookie,
  allowed-Referer Cookie and second-session Bearer requests in another process,
  reach the actual revoked-consent response. Different peers do not reset the
  same user's quota. The eleventh request in a third process receives429 with
  matching positive bounded Retry-After. Another real user still reaches the
  route. This catches reset-on-restart, auth-source/IP splitting and double
  quota consumption. Redis keys omit raw session tokens and have bounded TTLs.
- Missing/disallowed origin, disallowed-origin Bearer and empty-Bearer cookie
  requests fail before Redis. Credentialed preflight remains allowed without
  consuming quota; allowed Cookie Origin/Referer and Bearer requests reach the
  committed revoked-consent check.
- Expired and missing stored sessions receive401. Actual mixed-header/cookie
  cases preserve credential precedence without accepting stale authentication.
- After a healthy request creates real Redis counters, the temporary server is
  stopped and its process exit confirmed. A new factory returns the shared500
  error envelope without invoking provider preparation, disclosing credentials
  or switching to in-memory storage. This is fail-closed behavior, not a new
  production request-duration guarantee.

## Verification

First GREEN: four integration cases pass in36.96s. The final frozen selection
adds the mixed-header stored-session controls and existing regression suites:

| Selection | Passed | Seconds |
| --- | ---: | ---: |
| Actual PostgreSQL / Redis / fresh HTTP processes | 4 | 40.607 |
| Shared HTTP policy, credential selection and factory controls | 40 | 9.924 |
| Existing main security headers / cookie-origin controls | 7 | 2.542 |
| Existing main per-user rate controls | 3 | 1.137 |
| Existing audit privacy | 4 | 0.265 |
| Existing authentication / session lifecycle | 16 | 7.251 |

**74 focused checks pass**, no failures/errors/skips. These are one selection,
not an aggregate with earlier overlapping checkpoints. Existing datetime
deprecation warnings remain. The main-app regression fixtures use their
established isolated SQLite stores; only the four new integration cases prove
actual PostgreSQL/Redis behavior. Fresh-factory configuration-only cases still
have their narrower zero-I/O scope.

All nodes run serially in one non-root, read-only, network-disabled512MiB,
one-CPU,96-PID container; Redis binds only loopback with persistence disabled
and24MiB maximum memory. No host port or production/retained data is used.
Redis is stopped after each integration test; PostgreSQL stops gracefully at
fixture completion. Final container exit0/OOMfalse. Existing RAM716800-KiB,
per-node120-second and subprocess20-second limits are unchanged. These harness
timeouts are not production absolute-deadline proof. Schema create_all+stamp is
not supported historical migration proof.

The existing exact Redis Compose pin remains unchanged. CLI `manifest inspect`
reported a verification error, while an exact-digest pull, fixture build and
actual Redis8.10.2 startup succeeded. No invalid-pin conclusion or tag-only
replacement follows from that client discrepancy. Only Redis's binary was
copied into the disposable local fixture; no image was pushed or deployed.

To reproduce in an isolated environment with the repository's locked Python
dependencies, the existing disposable PostgreSQL runtime schema, and the pinned
Redis8.10.2 binary available on PATH, set the existing
`POSTGRES_RUNTIME_DATABASE_URL` and
`POSTGRES_RUNTIME_DATABASE_CONFIRMED_DISPOSABLE=true`, plus
`CP_INSIGHTS_HTTP_REDIS_PROBE=disposable-loopback-only`, then run:

```text
python -B -m pytest tests/test_postgres_insights_http_runtime.py -vv
```

Never point this at a retained database. Missing opt-in is a skip, not runtime
proof; opted-in missing Redis is a failure. The local frozen launcher and its
raw logs/JUnit remain in the clearly marked deadline-probe folder outside Git.
Six changed Python blobs match the final frozen archive and parse. Git
whitespace and redacted incremental Gitleaks checks pass separately.

SHA-256 evidence:

```text
RED archive: B6F87BC4D97B46F32BADF033150D772BA71A8A0088B51C7B8E5AF275C2CB8BF6
RED log: 16396D12F3E40B80B4E07D78EC6FC14AFE25A7D0F31772DC7474747E1A4D384F
first GREEN archive: 321B020A9CA4A1F3D65925DE618AFD49C1E796830AA2888EB66E981DA6806659
first GREEN log: B0B8617EB4C5B831B2066C3F07E7C6D86D6F5E13CBBB05FF9525DB87B0364DFF
final archive: A4795C85A272409B7F2262DECE83999308A855D04C60ABAAF29FDBF7C0797CE2
final log: A84C043FCBD42CF828C28E79B155B8481A033F75DDA7C02085603949AAFAE7F5
fixture image: 619C003C5341B5B523F511DE059A7F64BE47AFB9BE40E4BFA6754AE976B3CF71
fixture Dockerfile: D0E70632651F403DD0E59895AEB807F33DF00973627631E97325715992785DA4
PG driver: 14267DB188AB5640887DA0AC0441FC83EB5EF3D1F8173D2A342780AF3FCF0774
launcher: 7C61BA4FD951480BF9266CA6B4D66B8A46D6453BAF2CD7EC5E036AB2113F66D0
```

The diagnosis skill guided a real failing test before repair. The design skill
guided one credential-selection implementation shared by authentication and
policy. Independent read-only review identified the defect and test blindspots;
review is not additional executed runtime evidence.

Primary documentation: Flask-Limiter's [configuration](https://github.com/alisaifee/flask-limiter/blob/master/doc/source/configuration.rst)
and [fail-closed error implementation](https://github.com/alisaifee/flask-limiter/blob/master/flask_limiter/_extension.py),
plus Redis's [official8.10.2 release](https://github.com/redis/redis/releases/tag/8.10.2).
Official stable release endpoints reconfirmed portable PowerShell7.6.8,
Git for Windows2.56.0.windows.3, GitHub CLI2.103.0, Gitleaks8.30.1 and uv0.13.5.
No global tool/daemon update or new application dependency was made.

## Remaining activation and release gates

The factory still has no owned HTTP listener/transport or whole-request
absolute deadline. Actual pre-Flask interception, normalized trusted-peer and
auth-source transport, final privacy-fenced response-ready/acceptance ACK,
post-fork owner lifecycle/backpressure and exact registered claims through all
financial/publication paths remain open. The route still uses its legacy
executor. No new native execution or cancellation guarantee is activated.

Honest pending API/NL+EN UI and erasure completion, full final-candidate matrices,
historical migrations/retained-backup restore, SBOM/license/CVE and live/operator
acceptance remain required. The approved44-component/13-foundation and recovered
business-plan/site/software scope is unchanged. No main/inspection promotion,
paid provider, deployment, retained-data cleanup, permissions change or version
heartbeat activation occurred. The heartbeat remains **PAUSED**.
