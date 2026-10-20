# Backend stable migration — 2026-10-20

Status: verified increments, **not production acceptance**. Base source is
`fc9428d6c1994aeba038b1b8a36db0ce30747779` plus the backend changes described
here. The final complete-candidate gate is still required. Main is unchanged;
the daily version-monitor heartbeat remains **PAUSED** by Robert's decision.

The later [exact matrix](2026-10-20-final-backend-matrix-98104d2.md) records
the finished 98104d2 PostgreSQL result: **144 passed, 2 failed**, all 35
supported migration transitions completed, and the independent logical
restore passed. Final source/image inputs remained unchanged. The red result
requires diagnosis and does not authorize promotion. The separate broad suite
also finished red: **6475 passed, 6 failed**, plus 42 passed subtests. Its
terminal failure classes and source-integrity evidence are in that checkpoint.

## Locked dependencies and actual environment

Official PyPI metadata was checked again before changing pins: OpenAI 3.35.1,
Anthropic 1.15.0, Gunicorn 26.2.0, SQLAlchemy 2.1.5, redis-py 8.1.0, Stripe
16.0.0, HTTPX 0.28.1, Flask-Cors 6.0.5, Flask-Migrate 4.1.0, Click 8.5.0,
IDNA 3.20, pypdf 6.21.1, python-dotenv 1.2.4 and Requests 2.34.2.
The universal Python 3.15 and historical Python 3.12 constraints were regenerated
with project-isolated **uv 0.13.3**, not the older globally installed uv.
The resolver selected 117 packages, including Rich 15.0.0, HTTPX2/HTTPCore2
2.15.1, truststore 0.10.5 and OpenTelemetry API 1.45.1. No global Python/uv
installation was replaced. The Python 3.12 constraints are not a fresh
Python 3.12 runtime acceptance result.

Actual test image:
`sha256:2df6463d6201974b572eeb8f89a3d141435dc13dd0d67864d87b64335aea6ea0`.
It runs Python **3.15.0**, pytest **9.1.1**, pip **26.2.1** and the new resolved
dependencies; `pip check` passed. It is a verification image derived from the
previous toolchain, not a clean production-runtime inventory. A separate
canonical Dockerfile runtime build is required and recorded separately below.
The locked-version regression passed **24 tests**, zero failures/errors/skips.

## Provider compatibility without enabling spending

The public non-mock `LLMClient.generate()` guard remains blocked. OpenAI/Azure
and Anthropic helpers remain dormant compatibility code, not newly enabled
metered product integrations. Groq remains the active metered provider and
continues using original HTTPX; HTTPX2 is a separate namespace, never an alias.

The dormant helpers now use explicit SDK I/O timeouts, zero retries and context
manager closure, including failure paths. Azure requires an explicit API version
without choosing or changing a deployment version. Anthropic's removed sampling
options are not sent; explicit unsupported settings fail clearly.
`open_telemetry=False` preserves the no-new-egress boundary and is tested even
with content tracing environment variables set. Reasoning/tool blocks are not
returned as founder-facing text. No configured models were changed.

Real SDKs with offline MockTransport reproduced **43 failures / 5 passes** on
48 new cases against the old helper. Repaired code plus existing provider,
unmetered-spending, status and consensus regressions passed **80 tests**,
zero failures/errors/skips, on Python 3.15. Compileall also passed there.
SDK green XML SHA-256:
`BB69DE66DFEDC9D08FE41BDC30F87E6B013B854D3EADBAE26B0248585BBE6604`.

Primary references: [OpenAI metadata](https://pypi.org/pypi/openai/3.35.1/json),
[Anthropic migration](https://github.com/anthropics/anthropic-sdk-python/blob/v1.15.0/MIGRATION.md),
[Anthropic SDK](https://github.com/anthropics/anthropic-sdk-python/blob/v1.15.0/README.md).
Offline transports do not prove real provider permissions, OS certificate trust
or whole-operation monotonic deadlines. Separate actual TLS proof follows below;
provider permissions and whole-operation deadlines remain open.

## Redis wire contract and uncertain replies

The shared client explicitly preserves RESP2/legacy decoded response shapes and
sets `Retry(NoBackoff(), 0)`. Existing three-second connection and six-second
socket bounds remain. Lost mutation replies must reach application recovery,
not silently consume another queue job or replay a script.

Important distinction: redis-py 8.1's direct Redis constructor retry default is
not the default used by this helper's `Redis.from_url` connection pool. The
demonstrated old-helper replay required a configured URL retry option; the
default protocol drift to RESP3 was separately reproduced. Do not describe
every previous default connection as retrying ten times.

Real SDK command/retry machinery with only wire I/O replaced reproduced three
failures against the old helper. The fixed new policy, existing timeout/cache
tests and complete queue-worker suite passed **70 tests**, zero failures/skips.
A positive control proved that the simulated lost reply exposes a real SDK
replay. This does not prove a live Redis server or Lua execution.
Reference: [redis-py 8.1 source](https://github.com/redis/redis-py/tree/v8.1.0/redis).

Independent review reproduced a second boundary: URL query values override
redis-py's keyword arguments, including protocol/response settings and network
timeouts. The final follow-up validates the **effective** pool/client policy
before PING, rejects conflicting options without logging credentials, closes
rejected clients and publishes the shared client only after validation/PING.
Matching settings and TLS/authentication/database routing remain supported.
Against the previous helper, 17 new cases produced **11 failures / 6 passes**.
The final combined policy/timeout/queue run passed **87 tests**, zero failures,
errors or skips. Green XML SHA-256:
`AB4CC8D03A31D96115DEEEDB46B3D2840E0E1DAF3512C894B90014F456D75F13`.

## Stripe 16 without an implicit payment API migration

Both clients explicitly retain **2026-02-25.clover**, the SDK 14.4 contract.
They do not silently adopt SDK 16's **2026-09-30.endive** default. Account and
webhook endpoint settings were not changed. The SDK's new resource objects no
longer implement dictionary methods. Public recursive `to_dict()` conversion
is therefore applied at checkout/retrieval boundaries and **after** cryptographic
webhook verification; strict domain/amount/identity validators remain intact.

The real SDK offline suite reproduced **6 failures / 4 passes** before repair.
After repair, **126 tests passed**, zero failures/skips: 10 actual SDK cases,
111 checkout tests and five legacy-backfill tests. These include exact headers
and payloads, ambiguous retry/idempotency, expanded identities and a real HMAC
signed route receiving a duplicate event without double crediting. No real
payment or provider call occurred. Client lifecycle was not refactored; no new
StripeClient context-manager/close support is claimed.
References: [SDK 16 resources](https://github.com/stripe/stripe-python/blob/v16.0.0/stripe/_stripe_object.py),
[SDK 14.4 API version](https://github.com/stripe/stripe-python/blob/v14.4.0/stripe/_api_version.py),
[SDK 16 API version](https://github.com/stripe/stripe-python/blob/v16.0.0/stripe/_api_version.py).

## Actual HTTPX2 TLS — Alpine and native Windows

Separate real handshakes used exact Python **3.15.0**, HTTPX2/HTTPCore2
**2.15.1**, truststore **0.10.5** and OpenSSL **3.5.9** on Alpine and native
Windows. Default-verification synchronous and asynchronous public PyPI requests
returned **200 / TLS 1.3**. No provider endpoint or credential was used.
Self-signed and unknown-CA fixtures were rejected; a client-scoped CA allowed
matching localhost, without adding anything to the OS trust store.

Alpine rejected a trusted fixture's wrong IP explicitly for hostname mismatch.
Native Windows truststore rejected the wrong-IP request at chain validation:
its isolated hostname reason is **not proved**. A separate strict Windows
OpenSSL context with the same client-local CA accepted localhost and rejected
the IP explicitly for hostname mismatch; that is not a substitute for the
native truststore result. All owned probe processes/containers stopped.

The actual installed 2.15.1 source uses OpenSSL's OS CA paths once on Linux,
and native truststore on Windows/Darwin. An initial universal truststore-class
harness assertion was corrected against that source, not by relaxing TLS.
Public probes had ordinary bridge network access, not a firewall egress
allowlist; their frozen code targeted only the public PyPI metadata URL.
Native Python/venv/cache installation was isolated to this task, with no PATH,
registry, default interpreter or system trust change. Evidence manifest SHA-256:
`0F0FAED5548AB2B547D5F8A97108038CF55F96BBEA0DB8337AF7CD33118B5741`.
References: [HTTPX2 SSL](https://pydantic.dev/docs/httpx2/advanced/ssl/),
[2.15.1 metadata](https://pypi.org/project/httpx2/2.15.1/),
[truststore](https://truststore.readthedocs.io/en/latest/).

## Cross-cutting gates still in progress

The first frozen backend snapshot contains 662 tracked/new files; its complete
file manifest and image dependency inputs passed before/after verification.
**230 financial, privacy, migration, PDF, consent, lock and sparse-draft tests
passed**, zero failures/errors/skips, with 3,391 deprecation warnings. This
snapshot predates the final Redis URL-policy and SQLSTATE assertion follow-ups.
Focused XML SHA-256:
`A62F802B90826F2907FB3C5D482D674C7D23316C2E233EDF0C0908BE47A486EE`.

The first focused invocation incorrectly inherited an operator-wide safety
stop: one quote-preview test received 500 from its deliberately no-dispatch
test double, while 229 passed. Its failed XML is retained. A corrected
**network-isolated**, synthetic-key invocation left each test in control of the
stop setting and passed all 230. No application guard was disabled or weakened
to obtain that result. Earlier harness setup failures (BusyBox checksum CLI
syntax) happened before pytest and are not application failures.

An actual Gunicorn **26.2.0** sync worker, rather than Flask's development
server, passed SQLite migration bootstrap, configuration check, health 200,
anonymous protected-route 401 and graceful SIGTERM exit 0. It used read-only
source/non-root execution and a synthetic non-production configuration with
all outbound capability stops active. Readiness correctly reported degraded
with those stops; this is not production dependency/proxy/load acceptance.
Result JSON SHA-256:
`F72E483C6BD5BB26453133767E4DCF84E89A2D80384A36D4BF0C6FF7087092CD`.

The canonical backend Dockerfile also built its **runtime** target from this
frozen snapshot, using wheel-only locked installation except the existing
isolated Brotli build. Result image:
`sha256:8fd62b05c2aa6e990b01d648d221079432bcb5a0c99c3da1d4feaef6ed96bf36`,
configured as non-root `appuser`. This image predates the final Redis URL
follow-up and needs a final-source rebuild; it is not the final promotion image.
Its first direct runtime probe timed out at the unchanged 60-second Gunicorn
configuration-check limit. A diagnostic app import subsequently completed in
7.7 seconds; a fresh probe then passed configuration, real worker health/auth
and graceful shutdown under that same limit. Both attempts are retained;
the initial cold-start timeout is not claimed to have a confirmed root cause.
Cold-start/load/proxy acceptance remains required. The SQLite bootstrap command
is explicitly a non-production no-op here, not proof of PostgreSQL migrations.

SQLAlchemy 2.1 intentionally selects **psycopg 3** for bare `postgresql://`
URLs. Both drivers remain installed, but previous psycopg2 acceptance does not
transfer. The full isolated PostgreSQL suite, all 35 supported migration
revisions and logical backup/restore are being rerun with the actual selected
driver. No existing cluster or real volume is modified. See the official
[2.1 migration guide](https://docs.sqlalchemy.org/en/21/changelog/migration_21.html).

Two legacy-action cases in the frozen PostgreSQL run failed while the long
migration loop continued. That already-red, Windows-bind run was intentionally
stopped after evidence capture to repeat the complete gate from a byte-checked
Linux copy; no completed 141-case or 35-revision verdict is claimed for it.
Four test assertions used psycopg2-only `.pgcode`;
the test-only follow-up reads psycopg 3 `.sqlstate` with `.pgcode` fallback,
preserving the exact required 55000/23502 server codes. Five extraction cases
also cover absent/conflicting attributes. The original full-run result and
focused repair validation must remain separate until terminal results exist.
The five extraction cases passed separately (three PostgreSQL cases deliberately
deselected), preserving strict codes without requiring an active database.
No production trigger or authorization check was weakened.

The final-source production image rebuild, full new-candidate backend/browser gate,
PG18/retained backup/ACL acceptance, real Redis/Lua queue tests, exact SBOM,
license/notice and vulnerability checks, remaining native TLS/deployment limits, whole-operation AI
deadline/cancellation and operator/provider/legal acceptance remain separate.
Hosted Actions remain unavailable because the account billing/spending state
prevents job startup; no payment or plan change was made. No main merge or
deployment is authorized by these focused results alone.
