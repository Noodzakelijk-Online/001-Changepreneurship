# PostgreSQL concurrency diagnostics — 2026-10-20

Status: **test-harness improvement; both original PostgreSQL failures remain red**.
Base: `ffb417d16f5df51ff7b44bbb49e7c8e101e4a052` plus this increment.
Robert's light-only restriction remains in force. No PostgreSQL instance,
container, build, database operation or provider call ran. No production
application code, SQL lock order or privacy behavior changed.

## Evidence correction and confirmed diagnostic gaps

The original frozen PostgreSQL log was reread and its SHA256 still matches
`68ecee6970f08dafd74ef0d6e2da43f54c76128b8ecc1e8e6532d918aeb8bafa`.
It records HTTP503 instead of401 and the route's `error_type=AssertionError`.
It **does not include the exception traceback**. The injected ten-second
test hold can raise that type, but its expiry is not a proven cause of the
old failure. The [matrix record](2026-10-20-final-backend-matrix-98104d2.md)
has been corrected; its red counts and retained raw artifacts are unchanged.

The phase4 handshake failure did not inspect the first worker's result or
exception. Its cleanup released the holder only after leaving the executor
context; that context waits for workers. An assertion before release could
therefore delay cleanup until the injected hold itself expired. This is a
source-confirmed ordering defect, not proof of the old PostgreSQL root cause.
See Python's [executor shutdown behavior](https://docs.python.org/3.15/library/concurrent.futures.html#concurrent.futures.Executor.shutdown).

## Diagnostic-only changes

- Test boundary waits keep their **10-second** limit. On failure, inspect an
  already-completed Future using `result(timeout=0)`; never add another wait.
  A pending, cancelled, raised or returned worker remains a failed handshake.
  Even HTTP200 without the required lock signal must fail.
- Report only worker state, HTTP status or result/exception type. Do not
  render exception messages, private response bodies or arbitrary result reprs.
  The phase driver also reports its existing controlled lock-event labels.
- Use `ConcurrencyBoundaryHoldExpired` for the injected AI hold. Capture a
  separate Event before re-raising; after worker completion assert it never
  expired. The route's sanitized error-type log can now distinguish that
  test timeout from an unrelated application assertion.
- Release both affected workers in `finally` **inside** the executor context,
  including handshake/deletion/assertion failures. Dispose the deletion
  session even when deletion raises. SQL listener removal still follows
  worker shutdown, so it cannot race a live holder.
- Keep all **20-second** result waits, actual PostgreSQL lock-wait checks,
  waiter-not-done check, exact owner/venture/dedup ordering, two-venture and
  source-version assertions. Keep complete deletion, HTTP401,
  ACCOUNT_UNAVAILABLE, no charge, no provider, deleted password and zero
  ledger-row requirements. No retries, skipped cases or larger budgets.

The old AI pre-boundary diagnostic included a response error code. The new
shared helper deliberately reports status/type only, sacrificing some detail
to avoid inspecting arbitrary body content. This is not an acceptance change.

## Lightweight verification

Four new diagnostic expectations failed against an assert-only baseline
extracted from the existing handshake behavior, then all four passed with
the helper. **These reproduce missing diagnostics, not either PostgreSQL
application failure.** The final pure-stdlib suite passed **11 tests** on
actual Windows **Python3.15.0**, in **0.025s**. It covers successful/released
handshakes, pending/cancelled/raised/returned workers, a strict zero extra
wait, response/exception privacy and the unchanged wait budget. One AST
source guard checks both actual drivers' release placement; that guard is
structural evidence, not real concurrency or database execution.

The separate Python3.15 stdlib `trace` run passed the same11 cases in0.021s
and reports **27 executable helper lines, 100% line coverage**. Branch
coverage was not measured; neither percentage proves PostgreSQL scheduling,
locks or application behavior. Four changed Python files also passed AST
parsing, syntax only. No new environment or dependency installation was needed.

Reproduce the pure checks from `changepreneurship-backend`:

```powershell
python -B -m unittest tests.test_concurrency_probe -v
```

An independent read-only review found no blocker and confirmed the preserved
assertions/deadlines and the diagnostic tradeoff. It ran no tests or services.

| Retained artifact | SHA256 |
| --- | --- |
| Four-expectation RED log | `4e8593cb8ea47287e44edb0b0665193f80ca7c4474ace31ef7aeecc9622a70c5` |
| Final11-case log | `60de6a28b2224900842d02ea1674f26327fc222709b1f0e7cd981e03e963db93` |
| Separate trace log | `2fc8fc8972c9c1b0b894dbf8d022314d59935e1e8e76ed157e174e8f07e3edc7` |
| Helper annotated coverage | `23529717172a9c4e31789295675ea24f85643792506cd51dd219b8cd59a0a803` |

Raw logs/coverage remain outside Git. These cases do not replace the original
**144 passed / 2 failed** PostgreSQL gate or the **6475 passed / 6 failed**
broad gate. Reproduce both original failures with this diagnostic harness on
the locked Linux candidate when heavy verification is permitted; then fix the
demonstrated production or harness cause without weakening requirements.
Full product/browser/image/license/restore/operator acceptance remains open.
No main promotion, deployment or recurring-automation change follows.
