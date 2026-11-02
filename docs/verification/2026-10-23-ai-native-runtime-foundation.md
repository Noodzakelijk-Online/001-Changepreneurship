# Native AI runtime foundation — 2026-10-23

Status: **38 focused native checks pass (19 Windows +19 Linux); production path inactive**.
This is real standalone SDK/process code, but is **not activated by the metered
route**. The existing synchronous service and its deadline counterexamples
remain unchanged. Do not interpret this increment as a complete deadline,
privacy, billing, deployment or production-readiness repair.

## Implemented native boundary

`ai_native_runtime.py` owns one native `Popen` child. The standalone
`ai_network_worker.py` imports no Flask, ORM, application service or database.
The interpreter runs with `-I -B -u`, a fixed absolute script and a minimal
environment. Prompt/key material never enters command arguments or environment.
The normal SDK dependencies must be installed in that interpreter; `-I`
[ignores PYTHONPATH and excludes user/script directories](https://docs.python.org/3.15/using/cmdline.html#cmdoption-I).

- Windows arms a private non-inheritable KILL_ON_JOB_CLOSE Job using the retained
  `Popen` process handle before bootstrap. Linux sets parent-death SIGKILL and
  checks the expected parent before READY. Linux protection concerns this direct
  worker and its creating-thread lifetime, not arbitrary descendant containment
  or an independent security sandbox. See [Windows Job objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects)
  and [Linux parent-death semantics](https://man7.org/linux/man-pages/man2/PR_SET_PDEATHSIG.2const.html).
- READY is secret-free. Only after trusted admission returns true, and another
  deadline/stop check succeeds, may the parent attempt the sensitive input
  frame. Input-attempted is set **before** the first write, including partial
  writes. Inputs have strict field/type/size limits and no endpoint override.
- A dedicated watchdog ends the owned child at the absolute SDK-work deadline,
  independently of the SDK or a blocked callback. Bounded writer/reader threads
  and a bounded queue avoid main-thread pipe blocking. Cleanup has one shared
  remaining budget for kill/wait/thread joins, not fresh per-phase allowances;
  buffered pipes are not closed while another thread could own their locks.
- The worker fixes the official Groq origin, disables environment proxies and
  SDK retries, and applies a transient timeout only to its copied request.
  The canonical parent request/quote identity is not mutated. Only bounded
  content/usage or a stable unknown classification returns; arbitrary SDK
  exception text, headers, error bodies and tracebacks are not serialized.
- A complete result is accepted only with expected zero exit and confirmed
  local/I/O cleanup. Partial input, bad/extra stdout, abnormal exit, stop,
  timeout or SDK error stays UNKNOWN after attempted input. A refused admission
  with confirmed cleanup is NOT_DISPATCHED. Launch failure without a returned
  OS handle is UNKNOWN/unconfirmed, not invented local-exit evidence.
- A known SDK response is not a usable venture report, published output, settled
  bill or remote cancellation. Parent schema/guardrail/metering checks and the
  [registered financial guards](2026-10-23-ai-execution-financial-fencing.md)
  remain separate responsibilities. No direct synchronous SDK fallback exists
  in this new runtime.

## Actual regression evidence

The existing seven-case diagnostic was rerun on Python3.15.1/Groq1.7.0/
HTTPX0.28.1: **3 failures,4 positive controls** in6.746s. Per-I/O0.25s allowed a
1.2929s drip and0.6640s resolver delay; timed join left SDK work alive. This is
the still-unrepaired legacy route boundary, not a passing release gate.

The new regression command is:

```text
python -B scripts/diagnostics/probe_ai_native_runtime.py
```

The test-only isolated wrapper validates the exact official origin/path,
method and synthetic key, then rewrites only that request to the probe's real
loopback HTTP socket. It uses actual Groq serialization, HTTPX I/O, response
parsing, native processes and guards. It exposes no production endpoint flag
and never falls back to external networking. Controlled callback/launch/guard
failures remain labeled controls, not real database or OS failure acceptance.

Coverage includes successful response/usage/zero-exit; pre-input denial; live
SDK stop; stalled body; slow drip; an actually entered blocked resolver; one-POST
HTTP500 without retry; sensitive exception redaction; response then nonzero exit;
extra stdout; rejected endpoint override; a900KB blocked pipe write; guard
refusal; credential/proxy/PYTHONPATH non-inheritance; watchdog action while the
admission callback remains held; supervisor hardkill with identity-stable child
observation; failed state lookup during actual SDK I/O; oversize input rejection;
and no false exit proof on a controlled unowned launch exception.

Windows final selection: **19 passed in32.194s**. Linux final selection:
**19 passed in32.936s**, using the frozen archive below. No failures/errors/skips.
All invocations run serially, never concurrently with a second test/service.
Existing4.0s case budgets/4.4s outer assertions and explicit handshake limits
were not relaxed to obtain a pass. No paid provider or production data is used.

Early new-runtime testing correctly rejected a duplicated URL prefix before
any loopback POST. Groq1.7 already supplies `/openai/v1/chat/completions`; fixing
the worker origin to its [upstream SDK default](https://github.com/groq/groq-python/blob/v1.7.0/src/groq/_client.py)
repairs that pre-activation mistake without weakening the wrapper's strict URL
check. A separate controlled launch-exception regression first failed in0.004s
on false NOT_DISPATCHED/exit-confirmed state; the final code retains uncertainty.
Neither is evidence of a production incident.

## Runtime/source binding and version status

[Python3.15.1](https://www.python.org/downloads/release/python-3151/) was verified
as the newer stable patch, released21October. A scoped uv-managed Windows
interpreter and isolated SDK environment were prepared without global PATH,
registry or system-install changes. The first offline SDK preparation lacked
cached wheels; constrained wheel-only preparation succeeded with the repository
pins (Groq1.7.0/HTTPX0.28.1/Pydantic2.14.1). Official GitHub release metadata was
also refreshed for the portable PowerShell/Git/GitHub CLI/Gitleaks/uv tools.
The version heartbeat remains paused; no permanent automatic currency is claimed.

The Linux deadline-only fixture uses official Python3.15.1-alpine amd64 manifest
`sha256:c480059ce7dd8fc98f30e2a56cc3b54e559c3b3b66cc498a92f641237a47f288`,
with the unchanged cached SDK packages copied from the exact preceding fixture.
No application image, PostgreSQL service or full dependency matrix was rebuilt.
An initial raw-image-ID FROM failed at build setup; the successful build verifies
the cached local tag's immutable identity before reuse. Final fixture image:
`sha256:3304b6a600bb0f092cea007994e40129930870b38f855969b49ca3a92102b27b`.

Linux execution is nonroot/network-none/read-only512MiB/no-swap/1CPU/96PIDs,
with `--init`, dropped capabilities, no-new-privileges, no healthcheck and
two128MiB tmpfs mounts. The700MiB host RAM preflight remains unchanged. Source
extraction verifies the archive hash and SDK versions before invoking tests.
Final container inspection confirms exited0/OOMKilled=false/PID0; no owned
fixture remains running. The Windows cases also confirm observed process exit,
closed pipes and completed I/O cleanup on each actual native run.

- Frozen staged tree: `41c393b804f523d0bf8a42ed6f2fe6016aea4552`.
- Backend tree: `e3b0bf08bc4c6ce0b99af97ef6b92e07aa008484`.
- Backend source tree: `bab8c3e871c9f9d4f7e22dd8e27b10f428e006b0`.
- Diagnostic source tree: `4b46bfd9b48397c09a824740e307a9854397dcaa`.
- Frozen archive SHA-256: `cae8e099aa9647062a8aa44e337b39ac2838d133105533fe2f9cf38ec0cc0c7c`.
- Parent source SHA-256: `a5eeb45185fd6c09937534993774d1f1a4b3644570606da645b0b4e75b687fb1`.
- Worker source SHA-256: `b273610ef214fe6236cd044d3ff293cc1bce8e67360bb5f72189eff11fbd5d51`.
- Legacy3.15.1 RED console SHA-256: `07398d119a8217cf1e99699650a82b46ffe380fbd43d62ad9fb1c37c738db374`.
- Controlled launch-state RED console SHA-256: `450cb37cd504c422e1ab541181ab35872e67833ed9c142904acf44d8cb1a2b86`.
- Final Windows console SHA-256: `f95ed6b967588ccfddef925e79e2a19071aea3ef1b857311dd8d3886a0978d71`.
- Final Linux console SHA-256: `40222b8dc1ab386c797d8e0ff5f3f3fb6b076dac680371d42517c121193cadc2`.

## Activation and full-release gates still open

The synchronous route does not invoke this runtime or register its executions.
Trusted callbacks must still be bound to the durable claim/reservation/owner,
current consent/operator-stop state and bounded fresh database transactions.
Watchdog termination cannot make an unbounded callback return on time. Process
creation also has [platform interruption limitations](https://docs.python.org/3.15/library/subprocess.html#subprocess.run).
Do not claim a full request deadline from these native SDK-phase checks.

Still required: whole request/pool/lock/DB/settlement budgets; real PG disconnect/
revocation/erasure with this executor; admission-versus-proven-pre-input disposition
schema semantics; sticky uncertainty through both route refund paths; token-bound
settlement/publication; waiting status/API/UI; operator reconciliation/retention;
SDK body/resource-limit acceptance beyond bounded IPC; and the broader backend,
browser, migration/restore, image/SBOM/license, provider/payment/legal/operator
release matrices. The42 preceding PostgreSQL checks are historical evidence for
their earlier financial source tree, not a fresh full-candidate run here.

Application Docker/Render/compliance version pins still describe3.15.0 and need
a coordinated3.15.1 refresh with regenerated/verified image and compliance
evidence; a portable/native test interpreter update does not satisfy that gate.
No production migration, main or inspection promotion, deployment, existing
volume deletion, provider contact or heartbeat reactivation occurred.
