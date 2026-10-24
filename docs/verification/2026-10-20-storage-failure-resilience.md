# Storage-failure resilience — 2026-10-20

Status: source/service/effect repair with bounded native evidence;
**not rendered-browser, durable logout or production acceptance**.
Baseline: `5680771292248ff928c993227b5a83045569789e` plus this increment.
Robert's light-only restriction remains active.

## Reproduced failures and repair

Despite an existing memory-fallback comment, the API service could throw while
evaluating the `sessionStorage` getter, reading its initial token, or replacing/
clearing it. The original10-case service loop reported **9 failed /1 passed**,
950.6093ms. It also exposed `setSession(null, user)` retaining user metadata in
memory-only mode. The tests execute the actual service, not a copied algorithm.

Storage acquisition/read/write/removal now have guarded boundaries. On a storage
operation failure, the singleton stays in memory mode for its module lifetime;
it never later synchronizes a failed replacement/removal back into the session.
Best-effort cleanup removes only the configured token key, not other preference
keys. No token/user-data fallback to `localStorage` is introduced. Clearing a
session clears its user metadata even without storage. Existing generation,
stale-response and401 invalidation behavior remains covered in memory mode.

The HTML standard permits storage getters to throw `SecurityError` under policy
restrictions and `setItem` to throw `QuotaExceededError` when it cannot store a
value. The additional injected method-level failures are defensive tests, not
a claim that every browser generates every tested exception. See
[Web storage](https://html.spec.whatwg.org/multipage/webstorage.html#dom-sessionstorage)
and [setItem](https://html.spec.whatwg.org/multipage/webstorage.html#dom-storage-setitem).

Optional storage in NavigationProvider, assessment phase selection/reset and
the dashboard reentry marker also threw from effect/event callbacks. A second
unchanged-source loop reported **9 failures**,549.7291ms. Those accesses now
remain optional: default path normalization and in-memory navigation continue;
a marker failure does not suppress the reentry request. The invitation comment
now accurately notes that an unpersisted code may need entering after reload.
No assessment answer, backend persistence, phase-access rule or auth policy changed.

## Terminal verification

Native Node26.12.0, single process/concurrency1,10s test timeout, TAP output.
The six-file focused selection used a32MiB JS-heap ceiling; the larger two
selections used64MiB. Total RSS was not measured. No package installation.

- Expanded focused auth/storage/effect selection: **51 passed**,398.0514ms.
- Preselected24 state/context/hook/service/utility files: **115 passed**,
  2269.7003ms.
- Preselected66 component/page source/helper files: **228 passed**,2684.5809ms.
- All three final runs:0 failures/cancelled/skipped/todo, exit0.

The new service cases cover getter/initial/runtime reads, failed replacement/
cleanup, current/stale401, same-token generations, memory-only metadata cleanup
and controlled login/request headers. Other preference keys remain untouched.
Effect tests execute bodies read from the actual NavigationProvider, App and
StaleDataBanner with controlled hooks/state/path functions. They **do not render
React/JSX or exercise a browser**. Existing page/source tests are also not
independent accessibility, browser or API acceptance. The focused selection
overlaps the larger runs; do not sum their counts or call this a full suite.

Raw reports remain outside Git. SHA-256:

| Artifact | SHA-256 |
| --- | --- |
| Service RED | `0eacac1d76a6e61670f7a6f22deeb9e34f96126865498e827abff41593e2bc96` |
| Navigation/effect RED | `774da299a6b83e9ec9c43b7b1995620d9cc55ae5bbadaa8c942a2429c9d90857` |
| Focused GREEN | `c53b764a12482ee8b11c0898f0959c11d1b98176980796f4f7d056845aa34c4c` |
| State report | `26334791573f3b24c4ddb5238c733e50d824ca6153bec71084b14a1fa1750017` |
| Component/page report | `1ff914ad19fc3b3ffd0b514cbd5988fae54843bf222a5f69690bdc9cf1d14114` |

## Important recovery and release limits

If removal is denied too, best-effort cleanup **cannot guarantee erasure of an
old persisted token**. One case explicitly retains it in controlled storage and
proves only that the existing module does not reattach it after recovery. A new
document/module after reload is a different lifetime. Storage cleanup failure
combined with failed server revocation remains a real recovery/privacy boundary;
do not promise durable logout or that reload cannot restore persisted credentials.
No browser storage setting or origin-policy restriction is bypassed. Memory-only
authentication/preferences are not guaranteed to persist across full-document navigation/reload.

Real browser policy/quota/reload/cookie behavior, server revocation and the full
compiled path still require acceptance. No browser, app/server, container,
database, provider/payment, heavy build, dependency restore or real user storage
was touched. Normal Vite/lint/build, original Linux6475/6/PostgreSQL144/2 results,
hard AI deadline, complete image/security/product/operator gates remain open.
Main and inspection are not promoted; the version heartbeat remains paused.
