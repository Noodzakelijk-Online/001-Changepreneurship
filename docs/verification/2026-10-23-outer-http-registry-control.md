# Bounded outer-registry control prerequisite — 2026-10-23

Status: native-owner/control prerequisite; actual HTTP/auth/SDK integration open.
Parent checkpoint: `9cd010d2359ac777ad9dae00f385cf9678149fea`.
Inspection-only draft PR #136; no public ingress, main promotion or deployment.

## Implemented control path

The [durable outer registry](2026-10-23-outer-http-operation-registry.md) alone
cannot make a blocked database call bounded or observe an OS process. This
increment adds `OwnerHTTPRegistry`, two fixed prewarmed registry processes and
separate role grammars. Construction is outside request admission. One primary
prepares/binds; the independent sealer can only mark UNKNOWN or record exit of
the exact pre-generated authority. It cannot prepare/recreate/rebind a record.

Both control processes install their parent-death guard before private DB or
capability configuration. They import fixed models, not `src.main` or an SDK.
They receive no request body, assessment, prompt, provider key or response.
Credential/configuration/exception text is never emitted. Frames are bounded at
16KiB, commands/sequence/roles are fixed and checked on both ends, PostgreSQL
connect/lock/statement waits are bounded, and parent-side IPC has an absolute
deadline. Mutations use the actual production registry helpers; ACK follows
commit. No reconnect, mutation retry, cold spawn or in-process SQL fallback is
performed by an admitted operation.

The controller captures the native owner's original object, Popen and Windows
Job identities before preparation. `finish(deadline=...)` accepts no exit bool,
PID or child JSON. It closes the primary and retained owner, observes the
original handle and owned cleanup, then uses the already-prewarmed sealer.
Confirmation additionally requires the exact durable exit ACK, sealer cleanup
and an unexpired absolute deadline. Native-close busy/false, pointer replacement,
missing row, database loss or lost final ACK stays unconfirmed. Unknown cannot
be relabelled completed merely because a later cleanup succeeds.

The standalone binding call expects an already authenticated scalar ID. It is
**not** stored-session authentication and cannot establish the real HTTP
binding/acknowledgement-before-founder-read invariant. Only the binding claim,
never the parent exit secret, may eventually cross into the HTTP owner.

Constructor failure preserves the control cleanup owner. Its `close()` reaps
control channels only; the supplied original native owner remains the caller's
cleanup responsibility. `finish()` performs both and does not infer SDK-child,
provider, credit reconciliation or remote-cancellation completion.

The shared prewarmed lifetime now permits a smaller class-specific input-frame
bound. Existing preparation/HTTP defaults are unchanged; the registry sets16KiB.

## Verification, including failed attempts

Final frozen-source focused pytest selection: **135 passed**, zero failures/
errors/skips. The small20-case precursor independently passes in96.89s and is
not counted again. Native/platform and original-erasure controls are recorded
separately below; this is not full-candidate acceptance.

An initial full-chain launch was refused before starting a fixture because the
host had1226220KiB free RAM, below its existing1.5GiB floor. The floor was not
reduced. Standalone control/idle-owner tests instead use the previously approved
small512MiB profile with716800KiB host-RAM floor; full HTTP/SDK selections retain
768MiB and1.5GiB. One serial workload/service fixture at a time, one CPU,
networknone, read-only/nonroot,96PIDs; no host listener, retained/prod data or
paid provider. Existing startup10s and module120s budgets are not increased.

First small fixture:14 passed,1 setup error (missing redis_server fixture import),
72.77s, exit1/OOMfalse, peak484794368 bytes, graceful PostgreSQL shutdown.
It is a test-setup error, not a reproduced production privacy defect or a pass.
The missing fixture registration was corrected explicitly.

The expanded intermediate run had19 passed and1 failure in103.73s: the newly
added test omitted the existing required deletion_operation_id argument. That
test-call error was corrected by using one UUID throughout pending deletion and
the final purge; no production deletion contract was weakened. It is not the
original HTTP-erasure race. Fixture exit1/OOMfalse, peak491024384 bytes, graceful
PostgreSQL shutdown. Both intermediate archives remain separate evidence:
`2a0f6a55364e3e0d0da640ef7a40007c64491cb386347b18d8af02ddcc9b466b`, and
`27213df5ddc39d89f3a790f20a7fd2e5a953a97decd7124af04c74d3987eddac`.

Final20-case small archive SHA256:
`2036537012c01e65790ca666e698ec0dbae5169198a4fe66c29d71cdb3c752fb`.
Fixture exit0/OOMfalse, peak485720064 bytes, no cgroup OOM events and graceful
PostgreSQL shutdown. No earlier cases are added again to a later selection.

| Final serial pytest node | Passed | Seconds |
| --- | ---: | ---: |
| Native outer-registry control | 20 | 100.855 |
| Durable outer-registry policy/migration | 39 | 4.547 |
| Actual owned preparation | 10 | 43.753 |
| Actual owned HTTP policy/limiter/cleanup | 13 | 50.780 |
| Actual registered approved HTTP/SDK/PG/Redis | 9 | 77.663 |
| HTTP protocol | 44 | 0.148 |

Regression archive SHA256:
`8a59cd833be52e7bbf69e66fa09f4d4d12aef5cd8b20d23a03d160dac6f526ec`.
Fixture exit0/OOMfalse, peak563068928 bytes, no cgroup OOM events, graceful
PostgreSQL shutdown; original768MiB and1.5GiB host-RAM floors. All nodes remain
within the unchanged120s limit; no request/startup deadline is increased.

Final cases include actual pending deletion versus a guarded live native idle
owner, independent original-handle exit before completed purge, unbound sealing,
lost prepare/bind/final commit acknowledgements, oversized frames, no-recreate
after a missing record, busy/false cleanup, substituted real Popen handles,
client and actual-server role refusal, no cold spawn, stopped-owner admission
refusal, and a real pg_blocking_pids-proven User-lock wait bounded by server and
parent control limits. The native owner fixture is deliberately idle: it is not
an actual HTTP/SDK request and must not be described as repaired HTTP erasure.

### Additional Linux/Windows shared-lifetime controls

On the final source, the unchanged native SDK diagnostic passes20 Linux cases
in36.551s; shared prewarmed preparation protocol passes12 Linux cases in3.780s
and12 Windows cases in3.705s. Zero failures/errors/skips; Windows exit0. These
44 controls plus135 focused pytest cases give179 scoped passing checks, not a
full release matrix. Windows protocol checks exercise the shared prewarmed
lifetime, not the new PostgreSQL registry/controller or full HTTP integration.

Linux native/protocol archive SHA256:
`7be4b7860e06db84741d11e70deea1f3f2723a747cb09846e60b7a97044e250d`.
Fixture exit0/OOMfalse, peak283656192 bytes, no cgroup OOM events, graceful PG
shutdown;512MiB/716800KiB profile. The serial driver's native diagnostic branches
now reject negative signal exits just like its pytest branch; both raw native
subprocess exits are explicitly recorded0, alongside complete unittest output.
No missing JUnit or signal death is inferred as success.

### Separate unchanged actual HTTP-erasure diagnostic: 2 FAIL / 1 PASS

The current-source rerun still reaches `Completed erasure while original HTTP
owner was still alive` in preparation-before-reservation and resolution-before-
teardown. SDK-exited/raw-charge stays pending. Every original HTTP process is
then released and observed exited/cleaned up. No synthetic outer row or trusted
bookkeeping completion was inserted to make this diagnostic pass. These are
known open defects in the still-unwired actual HTTP path, not passing acceptance.

Diagnostic archive SHA256:
`63f59a2fda4b760a3a20f071e3608ef3f7df48ebf1464a77176461030b0490f3`.
Three cases in26.23s, fixture exit1/OOMfalse, peak543825920 bytes, no cgroup OOM
events, graceful PG shutdown, original768MiB/1.5GiB memory guards and timing
limits. This result is separate from135 passing focused regressions.

## Tool currency and limits

Fresh official checks match the explicit portable paths used here:
[PowerShell7.6.8](https://github.com/PowerShell/PowerShell/releases/tag/v7.6.8),
[Git2.56.0.windows.3](https://github.com/git-for-windows/git/releases/tag/v2.56.0.windows.3),
[GitHubCLI2.103.0](https://github.com/cli/cli/releases/tag/v2.103.0),
[Python3.15.1](https://www.python.org/downloads/),
[DockerCLI29.9.2](https://download.docker.com/win/static/stable/x86_64/) and
[Gitleaks8.30.1](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1).
The earlier extracted Gitleaks directory was missing; its existing archive was
restored to a fresh portable directory only after matching the official asset
SHA256 `d29144deff3a68aa93ced33dddf84b7fdc26070add4aa0f4513094c8332afc4e`.
Executable version8.30.1 and SHA256
`17157e2ee8b76fc8b1d8bee607a250e34b8a8023c8bc81822d4b5ee4d78fcb7c`
were then verified. No global PATH, system installation or daemon was changed.

This is not complete dependency/runtime currency: the immutable test image still
uses SQLAlchemy2.1.5 while [PyPI publishes2.1.6](https://pypi.org/project/SQLAlchemy/).
Coordinated application Python patch/SQLAlchemy pins, image/SBOM/license evidence
and full final-head verification remain required. The maintenance heartbeat is
still paused; no automatic future-currency guarantee follows from a dated check.

## Next actual integration and unchanged release gates

1. Prewarm control/HTTP ownership post-fork; prepare before forwarding request
   input. Resolve uncertainty and clean all supplied lifetimes conservatively.
2. Add scalar session authentication/recheck and owner binding in one explicit
   transaction before full User/consent objects, limiter/view or founder payload
   reads. The current fresh-transaction bind helper cannot simply be called
   after a query has silently autobegun a different transaction.
3. Commit immutable binding and require a bounded operation-bound parent ACK
   before preparation. Preserve shared origin/CSRF and exact-once limiter/hooks.
4. Carry the private binding through charge, registered context, SDK registry
   prepare/admit and final disclosure, without changing quote/cache identity.
5. Reserve separate HTTP shutdown, sealer commit/ACK and control-cleanup tails
   within the original absolute budget. Prove the unchanged actual-erasure
   diagnostic's two RED phases turn green through this real integration, not
   synthetic row insertion or test-only completion.

The original HTTP-erasure REDs, durable approval/idempotency, outer interception/
body ownership, post-fork pool/backpressure, whole-phase budget, preview/cache-
only authority, all finance/recovery paths, bilingual waiting UI, full final-head
release matrices and external provider/payment/privacy/legal/operator acceptance
remain open. The full recovered product scope in PRODUCT_RELEASE_PLAN remains
active. Scoped prerequisites neither replace it nor authorize deployment.
