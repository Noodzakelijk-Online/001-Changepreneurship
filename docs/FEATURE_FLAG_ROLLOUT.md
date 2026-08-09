# Feature Flag Rollout Controls

This application uses deploy-time environment flags. They are read during
process startup, so changing a flag requires a controlled restart; there is no
remote, per-user, or runtime flag service.

## Production locks

Production startup rejects these unsafe settings:

| Flag | Required production value | Reason |
| --- | --- | --- |
| `ENABLE_TEST_HELPERS` | `false` | Keeps fixture and mock endpoints unavailable. |
| `SANDBOX_EXECUTOR_ENABLED` | `false` | Keeps the internal sandbox endpoint and action executor out of production. |
| `RATELIMIT_ENABLED` | `true` | Retains request-abuse protection. |

Outside production, enabling the sandbox executor or test helpers also requires
a dedicated `SANDBOX_WEBHOOK_SECRET` of at least 32 bytes. The executor signs
the exact callback body and the receiver rejects unsigned or altered requests.

## Controlled optional behavior

| Flag | Default | Rollout boundary |
| --- | --- | --- |
| `EMAIL_EXECUTOR_ENABLED` | `false` | Enable only after the SMTP connection, delivery monitoring, and a non-production send test are approved. Production also requires a deliberate `SMTP_SUPPRESSION_LIST_SHA256` (`none` or approved SHA-256 recipient hashes), `SMTP_RECIPIENT_DAILY_LIMIT` from 1–10, and `SMTP_CONNECTION_DAILY_LIMIT` from 1–500. |
| `OPERATOR_SAFETY_STOP` | empty | Comma-separated capability set: `ai_provider` stops metered AI dispatch, `external_actions` stops SMTP and other live action dispatch, and `stripe_checkout` stops new checkouts while allowing signed reconciliation. `all` activates all three stops and must be used alone. |
| `LLM_CACHE_ENABLED` / `LLM_AUDIT_LOGGING` | `true` | Operational behavior only; changing either requires the same restart and verification. |
| `AUTO_CREATE_SQLITE_SCHEMA` | `true` | Local SQLite convenience only; production requires PostgreSQL migrations. |

The retired `USE_LLM` and `LLM_CONSENSUS` dashboard flags are intentionally
ignored. Dashboard summaries are deterministic and local. Live provider work
exists only at the consented, priced, prepaid, rate-limited insights boundary;
use `OPERATOR_SAFETY_STOP=ai_provider` as its emergency stop.

## Rollout procedure

1. Record the proposed flag value and rollback value in the deployment change.
2. Apply the value through the deployment secret/configuration store; never
   commit it to the repository. When changing `OPERATOR_SAFETY_STOP`, add or
   remove only the approved capability token and preserve every other active
   token. Never replace a multi-token value with a one-token example. `all`
   cannot be combined with another token; replace `all` only with the complete
   intended explicit set.
3. Apply the same intended stop set to the backend, action worker, and
   notification-reminder worker, then restart every affected service. From an
   affected application runtime, run `flask operator-safety-stop-status`
   (or the equivalent Python module invocation) and continue only when it reports a valid
   configuration and exactly the intended capability set on every service.
4. Check `/api/health`, `/api/readiness`, and the healthcheck or heartbeat of
   every affected worker. API readiness alone does not prove that a worker is
   consuming durable work.
5. Verify the affected workflow with a non-sensitive test account and monitor errors, rate-limit responses, and provider-credit behavior.
6. On regression, restore the complete recorded token set, restart and repeat
   the status/health checks. Do not use test helpers or the sandbox as a
   production rollback mechanism.
