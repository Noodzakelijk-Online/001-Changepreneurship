# Current-stable audit — 2026-10-20

The latest-stable requirement is **not complete**. An upstream audit found
material version gaps beyond the previously refreshed build tools. A passing
vulnerability scan does not prove that every dependency is current.

The later [native CLI checkpoint](2026-10-20-native-context-and-current-cli.md)
refreshes and tests isolated official Git2.56.0.windows.2 and Compose5.6.0.
It does not update system installations, Docker Desktop or the older native
Python/backend environment. The paused recurring version check remains paused;
this is a point-in-time verified increment, not automatic freshness coverage.

## Application dependencies

The frontend direct-dependency refresh is implemented locally: React/React DOM
19.3.1, Router 8.5.0, Lucide 1.60.0, Zod 4.6.7, panels 4.14.7, hook-form
7.90.0/resolvers 6.0.0, current checked Radix packages and supporting tools.
The panels wrapper now uses v4 primitives/orientation/size semantics. Seven
questionnaire regressions preserve nested validation and import/export behavior.
An actual export audit checked 788 Lucide references in 103 source files.
Unused `framer-motion` was removed after searching runtime/build/test consumers.
PostCSS/Rollup patch overrides were refreshed; incompatible transitive majors
were not forced into consumers requiring a different major.

The approved source snapshot passed a frozen-lockfile install, all **728**
Node 26.12 tests, ESLint, a Windows-native Vite 8 build, the emitted Builder
graph audit (31 primary/recovery pairs), and production/full-high npm advisory
checks through pnpm 12.14. Input hashes before and after verification matched.
This is not canonical Alpine shipping, final Linux SBOM/license evidence,
backend or full browser acceptance. Later changes require corresponding reruns.

Robert explicitly approved only reviewed **exact-version** release-age
exceptions: `lucide-react@1.60.0`, `react-resizable-panels@4.14.7` and
`react-router@8.5.0`. These are recorded in `pnpm-workspace.yaml` and guarded
by a regression test. The default waiting period and native-build allowlist
remain unchanged; no package-wide, wildcard or future-version waiver was added.
An installation attempted without those exclusions correctly rejected the
fresh releases; only the approved exact-policy frozen install is acceptable.

Official npm publication metadata reviewed for those exclusions:

| Exact version | Publication time (UTC) | Primary metadata |
| --- | --- | --- |
| lucide-react 1.60.0 | 2026-10-20 06:15:28.230 | [npm](https://registry.npmjs.org/lucide-react/1.60.0) |
| react-resizable-panels 4.14.7 | 2026-10-20 01:09:34.616 | [npm](https://registry.npmjs.org/react-resizable-panels/4.14.7) |
| react-router 8.5.0 | 2026-10-19 13:49:03.724 | [npm](https://registry.npmjs.org/react-router/8.5.0) |

The SHA-512 integrities are retained in the lockfile and private verification
record; frozen installation checked them. Metadata and integrity checks are not
an independent security audit of upstream source or a guarantee against a
compromised publisher.

The former 198-component compliance result predates this dependency refresh
and cannot be reused as the new release's SBOM/license verdict. New upstream
MIT license files are actually present in input-otp 1.5.0 and panels 4.14.7;
their older notice overrides are historical, not proof of a new policy failure
or a new approval. Run the complete canonical inventory/notice gate again.

The following backend versions were rechecked against official PyPI metadata
and the candidate pins/locks refreshed. The migration is verified incrementally
in the [backend stable checkpoint](2026-10-20-backend-stable-migration.md);
this is not a complete passing final-candidate release gate.

| Package | Previous pin | Refreshed candidate pin |
| --- | --- | --- |
| openai | 1.58.1 | 3.35.1 |
| anthropic | 0.40.0 | 1.15.0 |
| gunicorn | 22.0.0 | 26.2.0 |
| SQLAlchemy | 2.0.41 | 2.1.5 |
| redis | 5.0.8 | 8.1.0 |
| stripe | 14.4.0 | 16.0.0 |
| httpx | 0.27.2 | 0.28.1 |
| flask-cors | 6.0.0 | 6.0.5 |
| Flask-Migrate | 4.0.4 | 4.1.0 |
| click | 8.3.3 | 8.5.0 |
| idna | 3.18 | 3.20 |
| pypdf | 6.20.1 | 6.21.1 |
| python-dotenv | 1.2.2 | 1.2.4 |
| requests | 2.33.0 | 2.34.2 |
| rich | 13.9.4 | 15.0.0 |

The new [OpenAI package](https://pypi.org/pypi/openai/json) and
[Anthropic package](https://pypi.org/pypi/anthropic/json) depend on `httpx2`,
not merely a newer `httpx`. Preserve transport deadlines, consent, price
approval, credit/refund handling and provider-failure behavior during migration.
SQLAlchemy needs migration/concurrency/history verification; redis-py needs
real queue/Lua/claim checks; Stripe needs Checkout, signed-webhook and
reconciliation regression checks. Keeping an old compatibility pin is not
completion of the newest-stable requirement.

### Provider migration boundaries

The non-mock dispatch in `LLMClient.generate()` is deliberately blocked to
prevent unmetered spending; its OpenAI/Azure/Anthropic helpers are not the
supported metered path. Preserve that guard. The actual metered provider is
Groq 1.7 through `InsightsReportService`, and it still uses original HTTPX.
HTTPX and HTTPX2 must coexist; never alias HTTPX2 over HTTPX globally.

Anthropic 1.15 removes the explicit `temperature` argument from
`messages.create`. The dormant helper now omits unsupported sampling options
and rejects explicit settings rather than silently ignoring them. Its new
optional OpenTelemetry integration is explicitly disabled with
`open_telemetry=False`, with offline tracing-spy regressions. See the versioned
[migration guide](https://github.com/anthropics/anthropic-sdk-python/blob/v1.15.0/MIGRATION.md)
and [SDK documentation](https://github.com/anthropics/anthropic-sdk-python/blob/v1.15.0/README.md).
OpenAI's existing Chat Completions call remains supported; an unrelated
Responses API migration is not required for this refresh.

The three dormant SDK helpers now set explicit timeouts, disable retries and
close clients on both success and failure. Azure requires an explicit API
version. All **80** focused SDK/guard tests passed on Python 3.15, including
**48** real-SDK offline transport cases; the old helper failed **43** of those
48 cases in the same environment. No configured models or spending guards were
changed. A read inactivity timeout is still not an absolute operation deadline.
Actual HTTPX2 sync/async TLS verification now passed against public PyPI on
native Windows and Alpine Python 3.15, with untrusted-certificate rejection
and client-scoped CA controls. Native Windows' wrong-host request failed at
chain validation, so its isolated hostname reason remains unproven; the
separate strict OpenSSL hostname check passed. Details and limits are in the
backend checkpoint. No TLS verification or global trust-store setting was weakened.

The active Groq call separately inherited the SDK's default retries while
quoting one generation. Real Groq 1.7.0/HTTPX 0.28.1 offline transports
reproduced three requests for one failed generation. The repair explicitly
disables retries and closes the SDK client on success and failure. Real-rate
tests also exposed non-serializable exact quotes, fractional balance arithmetic
and subcent prices rounded to zero before cap checks. Signed/public monetary
values now use the existing exact-amount serializer; internal calculations
retain exact amounts, and per-action checks receive unrounded prices.

The final seven-module native run passed **194 tests**, zero failures, errors
or skips, using Python **3.12.14** and an isolated current Groq/HTTPX
environment. It covers signed approval, changed-price/tamper rejection,
transport counts/closure, fractional settlement/refresh, cache reuse, refunds,
consent and non-mock spending guards. This is not a backend dependency-pin
migration or the target Python 3.15/locked-runtime gate.

Independent review then reproduced a further comparison defect: converting an
exact amount just above `0.1` back to float treated it as within a `0.1` cap;
positive tiny amounts could also underflow past a zero cap. The check now uses
bounded exact amounts for both the caller's price and the retained decimal cap,
preserving approval/block rules, JSON-safe responses and invalid-cap fail-closed
behavior. The expanded ten-module run passed **290 tests**, zero failures,
errors or skips, on the same Python 3.12.14/Groq 1.7.0/HTTPX 0.28.1 environment.
Cap creation/storage remains float-based and unchanged: this repair cannot
recover precision already lost when a historical cap was stored.
Full monotonic deadline, lease-loss/cancellation and target-runtime verification
remain required; do not describe the existing 90-second HTTP timeout as
whole-operation proof.

## Runtime and image distinctions

Node 26.12.0, Python 3.15.0, npm 12.2.0, pnpm 12.14.0, Playwright 1.64.1,
Vite 8.3.4, its React plugin 6.1.2, ESLint 10.13.0, pip 26.2.1, pytest
9.1.1 and pip-audit 2.10.1 matched their checked stable upstream versions.
These are explicitly selected project tools, not a claim that Windows defaults
or every local environment was upgraded.

The exact Playwright image still uses Node 24 in its
[upstream Noble Dockerfile](https://raw.githubusercontent.com/microsoft/playwright/v1.64.1/utils/docker/Dockerfile.noble).
Its browser/package version being current does not satisfy the runner's Node
requirement. The candidate Dockerfile now imports a digest-pinned Node 26.12.0
glibc binary and its license from the official Bookworm image, removes the
inherited Node 24 package, and checks the exact Node/npm versions and retained
browser libraries. The subsequent canonical checkpoint records the actual
image build and three-engine bootstrap on Node 26.12.0; full application
acceptance in every engine remains open. Copying Alpine's musl binary into
Ubuntu is not a valid repair.

The compliance inventory now retains both Node source images under distinct
roles and resolves the canonical application Node base from its own Dockerfile,
not an arbitrary global Node match. All **17** required image targets (five
built and twelve source) remain mandatory. Deployment, supply-chain,
compliance-generator and runner configuration checks passed **60 tests** on
Python 3.12.14. That is source/configuration proof, not fresh image/SBOM scans.

The [container-pin follow-up](2026-10-20-stable-container-pins.md) corrects
the nginx channel selection: upstream designates 1.31.7 mainline and 1.30.6
stable. The candidate now pins exact nginx 1.30.6/Alpine 3.24 and ClamAV 1.5.4
indexes, rather than only refreshing the old-series digests. The nginx base
binary/version probe passed; both changed source assertions passed, but the
broader native selection had one reminder-worker import timeout and is not
green. Full application-image rebuilding/scanning, actual upload-scanner
behavior and current official signatures remain required.

## Maintenance is not yet operational

The local heartbeat `keep-changepreneurship-current` is **PAUSED**, verified
from its automation file. Robert explicitly chose to **keep it paused** on
2026-10-20 when asked about reactivation. This pauses recurring maintenance,
not the current development goal. Do not reactivate it or claim ongoing
maintenance is active. The daily inspection-targeted Dependabot
configuration is in this candidate; the live `main` and `inspection` files
still have the older weekly configuration. GitHub reads Dependabot's schedule
from the default branch. Hosted Actions are also unavailable while account
billing/spending prevents job startup.

The advertised daily configuration must be promoted under the agreed gate and
its actual execution verified. New releases still require tested migrations,
refreshed lockfiles/SBOM/license evidence and a new exact-candidate gate, not
unreviewed automatic merging or a promise of perpetual production readiness.
