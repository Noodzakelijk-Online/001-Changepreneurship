# Unreadable API responses are not success receipts — 2026-10-20

Status: bounded client protocol repair; **not full release acceptance**.
Baseline `bc0d27134a658ec6c650f5379d7f746dc3e00bd0` plus this increment.
Robert's light-only restriction remains active.

## Reproduced defect and correction

`ApiService.handleResponse` swallowed JSON/body-read errors and then returned
`success: true` for HTTP2xx. HTML, truncated/empty JSON and aborted/failed body
reads could therefore be acknowledged as successful by service consumers.
The first20-case native loop reported10 failures/10 passes. Expanded25-case
RED: **13 failed /12 passed**,406.7172ms. Seven failures were false successful
acknowledgements; the others exposed unnecessary body reads, including HEAD
method context missing at the AuthProvider boundary. Existing correct controls
were retained rather than dropping valid empty-response behavior.

The common handler now returns `success: false`, `code: INVALID_RESPONSE`,
`outcomeUnconfirmed: true`, the HTTP status and a bounded generic warning when
a successful JSON response cannot be read. It does not disclose parser/body
fragments, claim rollback, refund costs or retry the request. A server may have
already committed an operation even when its receipt is unreadable.

HTTP204/205 and HEAD skip JSON consumption;304 remains a non-success and also
skips its absent body. These paths still pass session ownership and HTTP-error
checks before returning. Both the ordinary request method and AuthProvider's
actual `apiCall` callback now forward method context. Its source-contract
assertion was strengthened to require that third argument; none was removed.
Valid JSON shapes/envelopes and existing401/402/403/429/503 handling remain.
The backend's existing workspace-member DELETE204 remains supported.

The standards checked are [Fetch JSON consumption](https://fetch.spec.whatwg.org/#dom-body-json)
and [HTTP content semantics](https://www.rfc-editor.org/rfc/rfc9110.html#section-6.4.1),
including [HEAD](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.2)
and [205](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.6).

## Actual final verification

Native Node26.12.0,64MiB JS heap, single process/concurrency1,10s test timeout,
TAP output. Total RSS was not measured. No package installation.

- Six-file focused auth/transport/storage selection: **69 passed**,440.0463ms.
- Preselected25 context/hook/service/utility files: **142 passed**,824.9794ms.
- Preselected66 component/page source/helper files: **228 passed**,2407.1689ms.
- All final runs:0 failures/cancelled/skipped/todo, exit0. Selections overlap;
  do not sum them into a distinct full-suite count.

The new27-case module uses the actual service with native `Response` JSON
parsing and controlled transport/storage. Separate controlled body exceptions
cover `SyntaxError`, `AbortError` and `TypeError` without leaking diagnostics.
Actual AuthProvider callback bodies test HEAD/default behavior. The actual
action-rejection callback is also executed against the real service: unreadable
HTTP200 does not call its success completion; valid JSON retains the existing
completion behavior. No rejection algorithm is copied or substituted.
This is **not JSX/React rendering, browser interaction or actual server action
execution**. Source-only page contracts are not independent UI acceptance.

The service performs one request per tested call. Source inspection found the
assessment coordinator's explicit retry path and the AI-insights requirement
for an explicit action; this is not proof that every caller/retry/reconciliation
path has been audited. Per-flow idempotency and result reconciliation remain
necessary. Readable JSON alone is not proof of a valid domain receipt, successful
persistence, delivered external action or correct billing.

Raw reports remain outside Git. SHA-256:

| Artifact | SHA-256 |
| --- | --- |
| Expanded RED | `169091a84ba01e86654bfeb4a978c9ac7f8da8fa50ae742cbd34ab23cf52618e` |
| Final focused GREEN | `36e4f1f9ddb0c19cf345707363988e7b4daf54976608ba21227defec4dd77686` |
| State report | `5b06be09ffa734331093fb493d555a5957ac1c5b434f582493aba4c5a5a1b059` |
| Component/page report | `9b4a834adca200dd79f034e08326492366a442479566ed0a2ab633192bc745ce` |

## Toolchain and remaining release boundary

Subsequent update: Robert explicitly approved the two exact temporary portable
tools. Their completed hash/size/version checks are recorded in the
[portable-tool checkpoint](2026-10-20-approved-portable-tools.md). The following
paragraph retains the earlier checkpoint's pending-answer history.

The same turn's read-only official release audit found Gitleaks8.30.1 current,
but actual PowerShell7.6.5 behind stable7.6.7 and GitHub CLI2.96.0 behind2.102.0.
Known local tool paths did not supply verified newer copies. An explicit human
question requests only portable copies, approximately122MB download plus unpack
space, with publisher-digest checks and no system/global PATH change. No reply,
download, install or tool currency is inferred from that question or goal wakeups.
Sources: [PowerShell release](https://github.com/PowerShell/PowerShell/releases/tag/v7.6.7),
[CLI release](https://github.com/cli/cli/releases/tag/v2.102.0),
[Gitleaks release](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1).

No browser, app/server, container, real database, provider/payment, heavy build,
full dependency restore or real user state was used. Original Linux6475/6 and
PostgreSQL144/2 results, hard AI deadline, normal dependency/Vite/lint/build,
compiled browser/cookie/storage, current-image/security and complete product/
operator acceptance remain open. Main/inspection are not promoted; version
heartbeat stays paused. This increment does not establish production readiness.
