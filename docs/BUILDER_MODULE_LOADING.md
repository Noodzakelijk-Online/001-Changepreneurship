# Builder module loading and local recovery

The Builder loads feature code on selection, while its page owns analysis
drafts, saved versions, result snapshots and unsaved-work guards. This changes
delivery of existing functionality; it does not complete another venture
component or expand the Brain's knowledge coverage. Current evidence belongs
in [the release plan](PRODUCT_RELEASE_PLAN.md).

## Loading units

Nine discovery kinds have separate editor/copy/review entries: advantage,
economic arrangements, brand, marketing, channels, sales, customer success and
value streams/processes, plus operations/delivery.
Nine earlier kinds still share an explicitly named lazy legacy module: problem,
customer, value, offering, business model, market, competition, environment and
strategy. Splitting that remaining group is still a possible performance task,
not something already achieved by changing its name.

Goals load only when requested. Foundations load on their first tab visit and
then stay mounted across tab switches. The shared source picker no longer imports
the complete goals editor. Merely importing a picker does not fetch source data.

The registry has literal imports and a closed set of kind names. Input and review
share one code resource. No user answers, schemas, API results or account/session
objects are cached in that resource. The selected schema constrains the review
kind; an arbitrary kind from a response cannot construct a module path.

## Failure boundaries

- Pending or failed editor code disables compose both in the button and submit
  handler. Navigation remains available; it is not a save or operation lock.
- Resource changes cannot resolve an old component's code into the new component.
  Drafts and version ownership remain outside the loading boundary.
- Import failures show a local explanation and one explicit recovery attempt.
  No automatic page reload, sensitive browser storage, runtime source evaluation,
  blob import or error-derived import URL is used.
- Render failures are caught locally. Analysis drafts remain in the parent, but
  unsaved component-local state (notably a foundations editor that crashes) is
  not guaranteed to survive an unmount. The render-error copy states this limit.
- If the recovery graph also fails, retry stops and the local error remains.
  Other components remain usable. The UI warns against reloading with unsaved work.

## Why there is a separate recovery graph

The compiled Chromium fault tests demonstrated that reissuing the same native
import after a network failure did not recover either a feature entry or a shared
dependency. Clearing a React/resource promise alone was insufficient.

Each literal primary import therefore has one fixed `?builder-retry=1` alternate.
The Vite plugin propagates that namespace through venture components and their
local helper modules, but preserves React/router, contexts, API clients and
resource-registry singletons. The alternate entry and its lazy dependencies get
distinct built URLs. The extra files are a deployment-size tradeoff; they must
not be downloaded in the healthy primary path.

Shared feature styles load through the stable Builder shell. In particular,
importing the process-review stylesheet from both lazy graphs produced a shared
CSS-only JavaScript shim. The graph checker correctly rejected that initially
lazy dependency; the stylesheet now has a single stable import, without changing
its appearance or exempting CSS shims from graph validation.

This is project-specific behavior verified by tests, not a built-in retry
guarantee from Vite. Vite's documented load-error example reloads the page, which
does not preserve these page-local drafts. See [Vite 6 load-error handling](https://v6.vite.dev/guide/build#load-error-handling)
and the [Rollup resolver/load hooks](https://rollupjs.org/plugin-development/#resolveid).
Resource subscriptions follow [React's external-store contract](https://react.dev/reference/react/useSyncExternalStore).

## Verification and deployment

Use normal frontend tests, ESLint and an external production build. For a
diagnostic build only, set `CP_BUILDER_GRAPH=1` and pass `--manifest`; this emits
`.vite/builder-module-graph.json` beside the manifest. Do not publish that
diagnostic graph, logs or test evidence as product assets.

Run `node scripts/check-builder-modules.mjs <external-build-directory>` to verify
the emitted primary/recovery closures and singleton identities. The checker
fails closed on missing graph metadata, mismatched entry identities, shared
initially-lazy dependencies or eager recovery code. Its adversarial tests are
included in the frontend's normal `node --test` run.

For the existing local test installation, direct `node --test`,
`node node_modules/eslint/bin/eslint.js .` and
`node node_modules/vite/bin/vite.js build --manifest --outDir <external-directory>`
run the installed tools without a package-manager upgrade or dependency purge.
Set the graph environment flag for the last command when checking module
isolation. Do not replace or reinstall a working dependency tree merely because
an unrelated global package-manager version requests automatic reconciliation.

A live API must advertise the new register before browser acceptance starts.
The local QA image preloads the app through its Gunicorn configuration, so a
worker-only HUP does not update that in-memory schema. Refresh the isolated QA
runtime through its reviewed normal startup and verify database migration
readiness first; do not restart production or reset a database for this check.
See [Gunicorn reload signals](https://docs.gunicorn.org/en/stable/signals.html).

The compiled-browser regression must exercise primary-entry failure, shared-lazy
dependency failure, successful alternate recovery, exhausted recovery, local
render failure, a delayed A-to-B switch and ordinary foundations tab persistence.
It also checks unchanged source versions/catalogue data, draft retention,
blocked programmatic submission and absence of new mutation requests. The
authenticated shell's pre-existing one-time venture-state refresh is accounted
for separately, not hidden as part of a no-writes claim.

Deployment still needs atomic release handling and retention of assets used by
open sessions. This fallback cannot repair deletion of both primary and recovery
assets, an unavailable initial app/runtime, all network outages or server/API
failures. Firefox/WebKit, prolonged offline use, network latency and actual
time-to-interactive need their own acceptance evidence. A smaller file does not
by itself prove a faster interaction.
