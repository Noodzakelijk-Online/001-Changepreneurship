# AI deadline candidate: uncertainty-classification counterexample — 2026-10-20

Status: **RED design probe, no production deadline repair**.
Source baseline `edc383ac302bf707528ab36eb96170d1e6e1b44b`.

Read-only source tracing found an important boundary for a future cancellable
provider implementation. `InsightsReportService._call_groq` catches every
ordinary `Exception` and returns the ordinary `_fallback` marker. The insights
route refunds fallback/unverifiable results, and its outer exception handler
also refunds an outstanding reservation after dispatch failure. Therefore a
new "dispatched outcome uncertain" signal must not enter either generic path.
Otherwise a deadline wrapper could refund/release the durable attempt fence
while execution or the provider outcome remains uncertain, permitting duplicate
paid dispatch. Confirmed local child exit alone is not provider cancellation.

This is a counterexample to a proposed exception-based executor integration,
**not evidence that the current service already raises such an exception or
that a duplicate paid request occurred**. No live incident is asserted.

## Actual bounded probe

An outside-repository standard-library harness on native Python3.15.0 compiled
the unchanged production `_call_groq`, `_provider_request` and `_fallback_report`
AST methods. Configuration guards, time and the Groq context-manager constructor
were controlled. The controlled `create` recorded dispatch, then raised a
synthetic `DispatchOutcomeUncertain` sentinel. The actual production handler
closed the controlled transport and returned `{'_fallback': True}`, failing
the required distinct-disposition assertion. Its type-only log did not expose
the synthetic diagnostic message.

A separate AST/source check confirmed both actual route refund branches:
fallback/unverifiable results call `_refund_reserved_charge`; outstanding-charge
exception cleanup calls `_refund_after_dispatch_failure`. This check does not
execute a route, ledger transaction or refund.

Actual command: `python -B cp-ai-uncertainty-probe-20261020.py` against the
outside-repository harness, using the explicitly selected Python3.15.0 binary.
Result: **2 tests,1 failure/1 pass**,0.203s, exit1. The failing harness is not
added to the repository test suite or reclassified as a passing regression.
Raw report and probe remain outside Git. Report SHA-256:
`bffa37059825a724191ab2c7a34cf48d86a313c3385c48d828398a39ae837075`.

No app/SDK import, real network, provider, DB, Redis, thread, subprocess worker,
container, package install, build, real data or runtime configuration change
was used. This proves the candidate exception is swallowed at the selected
seam; it does not prove hard timing, cancellation or billing correctness.
A bounded read-only specialist independently identified the same two refund
paths and did not execute tests.

## Required next implementation/verification boundary

Subsequent update: Robert explicitly approved those bounded probes. The first
real Windows/Groq-SDK results and the still-open PostgreSQL fixture boundary
are recorded in the [real-probe checkpoint](2026-10-20-ai-deadline-real-windows-probes.md).
The pending-answer paragraph below preserves the earlier checkpoint's history.

1. Use one absolute monotonic operation budget separately from the static
   provider-request/cache/quote/attempt fingerprint; remaining time must not
   change identity or introduce hidden retries.
2. Isolate only bounded plain-data network work; never send Flask, service,
   database or Redis objects to a child. Preserve the real SDK's no-retry,
   serialization, transport-close, validated-output and metering behavior.
3. Distinguish undispatched, completed and dispatched-but-uncertain outcomes.
   An uncertain disposition must survive both generic fallback/refund paths
   and block duplicate paid dispatch until durable reconciliation.
4. Prove real Windows spawn/termination and offline SDK behavior, then targeted
   PostgreSQL reservation, owner-lock, refund and reconciliation interactions.
   Include Linux equivalents before release. No paid provider is needed.
5. Preserve existing successful-dispatch semantics when Redis renewal is lost:
   first result settles once; a duplicate is fenced with503. Do not discard a
   usable dispatched result solely because its Redis lease was lost.

Robert's light-only restriction does not authorize those heavier real-process/
database checks. An explicit question requests only bounded deadline probes,
at most one test/service at a time, without paid providers, production data or
deployment. Approval is pending at this checkpoint; no broader authorization
is inferred from a goal continuation. No timeout lowering, thread-only wrapper
or disconnected production executor was introduced to manufacture progress.

The current90s SDK I/O/180s generation wait/120s webworker mismatch and all other
release gates remain open. Main/inspection remain unpromoted, no deployment
occurred, and the version heartbeat stays paused.
